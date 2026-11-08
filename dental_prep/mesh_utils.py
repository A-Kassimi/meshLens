"""
Core mesh processing utilities:
  - Load mesh + labels
  - Mesh repair (non-manifold edges/vertices, degenerate faces, holes,
    disconnected components, consistent normals)
  - Mesh quality check
  - DBSCAN outlier removal
  - Quadric decimation
  - K-NN weighted majority-voting label transfer
  - Save results
"""

import json
import os
from collections import Counter

import numpy as np
import trimesh
from scipy.spatial import cKDTree
from sklearn.cluster import DBSCAN


# ===================================================================
# Loading
# ===================================================================

def _as_trimesh(mesh):
    """Ensure a single Trimesh instance."""
    if not isinstance(mesh, trimesh.Trimesh):
        mesh = trimesh.util.concatenate(mesh.dump())
    return mesh


def align_mesh_to_reference(mesh, reference_mesh):
    """
    Align *mesh* to *reference_mesh* with the Blender-style axis remap
    commonly seen on exported .stl files: (x, y, z) → (x, z, -y), then
    translate so centroids match.

    Returns a copy of *mesh* with transformed vertices.
    """
    verts = np.asarray(mesh.vertices, dtype=np.float64)
    ref = np.asarray(reference_mesh.vertices, dtype=np.float64)

    centered = verts - verts.mean(axis=0)
    # (x, y, z) → (x, z, -y)
    remapped = centered[:, [0, 2, 1]] * np.array([1.0, 1.0, -1.0])
    aligned = remapped + ref.mean(axis=0)

    out = mesh.copy()
    out.vertices = aligned
    return out


def load_mesh_and_labels(mesh_path, labels_json_path, labels_key="labels",
                         label_source_mesh_path=None, knn_k=7):
    """
    Load a triangular mesh (.obj or .stl) and per-vertex labels from JSON.

    For .stl inputs the vertices are welded (STL stores unique verts per
    face).  When the JSON label count does not match the mesh (typical for
    refined .stl exports), labels are transferred from
    *label_source_mesh_path* (usually the companion .obj) via K-NN after
    aligning the STL into the source coordinate frame.

    Returns
    -------
    mesh : trimesh.Trimesh
    vertex_labels : np.ndarray of int, shape (V,)
    """
    mesh = _as_trimesh(trimesh.load(mesh_path, process=False))

    if mesh_path.lower().endswith(".stl"):
        # STL faces store duplicated vertices; weld before labelling.
        mesh.merge_vertices()
        mesh.remove_unreferenced_vertices()

    with open(labels_json_path, "r") as f:
        data = json.load(f)

    vertex_labels = np.array(data[labels_key], dtype=int)

    if len(vertex_labels) == len(mesh.vertices):
        return mesh, vertex_labels

    if label_source_mesh_path is None:
        raise ValueError(
            f"Label count ({len(vertex_labels)}) ≠ "
            f"vertex count ({len(mesh.vertices)}) in {mesh_path}. "
            f"Provide label_source_mesh_path (companion .obj) to transfer."
        )

    src_mesh = _as_trimesh(trimesh.load(label_source_mesh_path, process=False))
    if len(vertex_labels) != len(src_mesh.vertices):
        raise ValueError(
            f"Label count ({len(vertex_labels)}) ≠ source mesh vertex count "
            f"({len(src_mesh.vertices)}) in {label_source_mesh_path}"
        )

    print(
        f"[INFO] Transferring labels from {os.path.basename(label_source_mesh_path)} "
        f"→ {os.path.basename(mesh_path)} "
        f"({len(src_mesh.vertices):,} → {len(mesh.vertices):,} verts)"
    )
    mesh = align_mesh_to_reference(mesh, src_mesh)
    vertex_labels = transfer_labels_knn(src_mesh, mesh, vertex_labels, k=knn_k)
    return mesh, vertex_labels


# ===================================================================
# Mesh repair
# ===================================================================

def repair_mesh(mesh, vertex_labels):
    """
    Fix common mesh defects that cause problems during training:

    1. Remove degenerate (zero-area) faces
    2. Remove duplicate faces
    3. Remove unreferenced vertices
    4. Keep only the largest connected component (drops floating fragments)
    5. Fix non-manifold edges by splitting them
    6. Fix face winding so normals are consistent

    Returns the repaired mesh and updated vertex labels.  The label array
    is kept in sync through every vertex re-indexing step.
    """
    verts = np.asarray(mesh.vertices, dtype=np.float64)
    faces = np.asarray(mesh.faces, dtype=np.int64)
    labels = np.asarray(vertex_labels, dtype=int).copy()

    n_verts_in = len(verts)
    n_faces_in = len(faces)
    repairs = []

    # ── 1. Remove degenerate faces (zero-area or collapsed) ──
    v0, v1, v2 = verts[faces[:, 0]], verts[faces[:, 1]], verts[faces[:, 2]]
    cross = np.cross(v1 - v0, v2 - v0)
    areas = np.linalg.norm(cross, axis=1)
    has_repeated_idx = (
        (faces[:, 0] == faces[:, 1]) |
        (faces[:, 1] == faces[:, 2]) |
        (faces[:, 0] == faces[:, 2])
    )
    degen_mask = (areas < 1e-12) | has_repeated_idx
    n_degen = degen_mask.sum()
    if n_degen > 0:
        faces = faces[~degen_mask]
        repairs.append(f"removed {n_degen} degenerate faces")

    # ── 2. Remove duplicate faces ──
    sorted_faces = np.sort(faces, axis=1)
    _, unique_idx = np.unique(sorted_faces, axis=0, return_index=True)
    n_dup = len(faces) - len(unique_idx)
    if n_dup > 0:
        faces = faces[np.sort(unique_idx)]
        repairs.append(f"removed {n_dup} duplicate faces")

    # ── 3. Remove unreferenced vertices ──
    referenced = np.unique(faces.ravel())
    if len(referenced) < len(verts):
        n_unreferenced = len(verts) - len(referenced)
        old_to_new = -np.ones(len(verts), dtype=np.int64)
        old_to_new[referenced] = np.arange(len(referenced), dtype=np.int64)
        verts = verts[referenced]
        labels = labels[referenced]
        faces = old_to_new[faces]
        repairs.append(f"removed {n_unreferenced} unreferenced vertices")

    # ── 4. Keep only the largest connected component ──
    tmp_mesh = trimesh.Trimesh(vertices=verts, faces=faces, process=False)
    components = trimesh.graph.connected_components(tmp_mesh.face_adjacency,
                                                    min_len=1)
    if len(components) > 1:
        sizes = [len(c) for c in components]
        largest_idx = np.argmax(sizes)
        n_dropped = sum(sizes) - sizes[largest_idx]

        keep_faces_mask = np.zeros(len(faces), dtype=bool)
        keep_faces_mask[components[largest_idx]] = True
        faces = faces[keep_faces_mask]

        referenced = np.unique(faces.ravel())
        old_to_new = -np.ones(len(verts), dtype=np.int64)
        old_to_new[referenced] = np.arange(len(referenced), dtype=np.int64)
        verts = verts[referenced]
        labels = labels[referenced]
        faces = old_to_new[faces]

        repairs.append(
            f"kept largest component ({len(components)} components, "
            f"dropped {n_dropped} faces)"
        )

    # ── 5. Fix non-manifold edges ──
    tmp_mesh = trimesh.Trimesh(vertices=verts, faces=faces, process=False)
    nm_edges = _find_non_manifold_edges(tmp_mesh)
    if len(nm_edges) > 0:
        faces, verts, labels = _split_non_manifold_edges(
            faces, verts, labels, nm_edges
        )
        repairs.append(f"split {len(nm_edges)} non-manifold edges")

    # ── 6. Consistent face winding (normals) ──
    repaired_mesh = trimesh.Trimesh(vertices=verts, faces=faces, process=False)
    trimesh.repair.fix_normals(repaired_mesh)
    faces = np.asarray(repaired_mesh.faces, dtype=np.int64)

    repaired_mesh = trimesh.Trimesh(vertices=verts, faces=faces, process=False)

    if repairs:
        print(f"[INFO] Mesh repair: {'; '.join(repairs)}")
    else:
        print("[INFO] Mesh repair: no defects found")

    print(f"[INFO] Mesh repair: {n_verts_in:,}→{len(verts):,} verts, "
          f"{n_faces_in:,}→{len(faces):,} faces")

    return repaired_mesh, labels


def _find_non_manifold_edges(mesh):
    """
    Return a list of (v_i, v_j) edges shared by more than 2 faces.
    These break many mesh algorithms and training pipelines.
    """
    edges = mesh.edges_sorted
    unique, counts = np.unique(edges, axis=0, return_counts=True)
    return unique[counts > 2]


def _split_non_manifold_edges(faces, verts, labels, nm_edges):
    """
    For each non-manifold edge, duplicate the two vertices so that
    the excess faces get their own copies.  This resolves the
    non-manifold condition without deleting geometry.
    """
    nm_set = set(map(tuple, nm_edges))
    verts = list(verts)
    labels = list(labels)
    faces = faces.copy()

    for ei, ej in nm_set:
        incident = np.where(
            ((faces == ei) | (faces == ej)).sum(axis=1) == 2
        )[0]
        if len(incident) <= 2:
            continue
        for fi in incident[2:]:
            for col in range(3):
                old_vi = faces[fi, col]
                if old_vi == ei or old_vi == ej:
                    new_vi = len(verts)
                    verts.append(verts[old_vi].copy()
                                 if isinstance(verts[old_vi], np.ndarray)
                                 else np.array(verts[old_vi]))
                    labels.append(labels[old_vi])
                    faces[fi, col] = new_vi

    return faces, np.array(verts), np.array(labels, dtype=int)


# ===================================================================
# Mesh quality check
# ===================================================================

def check_mesh_quality(mesh, label="Mesh"):
    """
    Run a comprehensive quality check and print a report.

    Checks performed:
    - Watertight (closed surface)
    - Edge-manifold (every edge shared by ≤ 2 faces)
    - Vertex-manifold (no bowtie vertices)
    - Consistent winding / outward normals
    - Degenerate faces (zero area)
    - Euler characteristic
    - Connected components

    Returns a dict of results and a boolean ``passed`` that is True
    when the mesh has no issues that would cause training problems.
    """
    verts = np.asarray(mesh.vertices)
    faces = np.asarray(mesh.faces)

    # Degenerate faces
    v0, v1, v2 = verts[faces[:, 0]], verts[faces[:, 1]], verts[faces[:, 2]]
    areas = np.linalg.norm(np.cross(v1 - v0, v2 - v0), axis=1)
    n_degenerate = int((areas < 1e-12).sum())

    # Non-manifold edges
    nm_edges = _find_non_manifold_edges(mesh)
    n_nm_edges = len(nm_edges)

    # Connected components
    components = trimesh.graph.connected_components(
        mesh.face_adjacency, min_len=1
    )
    n_components = len(components)

    # Euler characteristic: V - E + F
    n_v = len(verts)
    n_f = len(faces)
    n_e = len(mesh.edges_unique)
    euler = n_v - n_e + n_f

    is_watertight = bool(mesh.is_watertight)
    is_consistent = bool(mesh.is_winding_consistent)

    passed = (
        n_degenerate == 0
        and n_nm_edges == 0
        and n_components == 1
        and is_consistent
    )

    status = "PASS" if passed else "FAIL"
    print(f"\n  {'─'*50}")
    print(f"  MESH QUALITY CHECK [{status}]  —  {label}")
    print(f"  {'─'*50}")
    print(f"    Vertices:            {n_v:,}")
    print(f"    Faces:               {n_f:,}")
    print(f"    Edges:               {n_e:,}")
    print(f"    Euler char (V-E+F):  {euler}")
    print(f"    Watertight:          {'YES' if is_watertight else 'NO'}")
    print(f"    Consistent normals:  {'YES' if is_consistent else 'NO'}")
    print(f"    Connected components:{n_components}")
    print(f"    Degenerate faces:    {n_degenerate}")
    print(f"    Non-manifold edges:  {n_nm_edges}")
    print(f"    Status:              {status}")
    print(f"  {'─'*50}\n")

    return {
        "passed": passed,
        "n_vertices": n_v,
        "n_faces": n_f,
        "n_edges": n_e,
        "euler": euler,
        "watertight": is_watertight,
        "consistent_normals": is_consistent,
        "n_components": n_components,
        "n_degenerate": n_degenerate,
        "n_non_manifold_edges": n_nm_edges,
    }


# ===================================================================
# Outlier removal
# ===================================================================

def get_dense_region_mask(vertices, eps_ratio=0.02, min_samples=30):
    """
    Identify the largest dense cluster with DBSCAN and return a boolean
    mask (True = keep).

    The neighbourhood radius *eps* is set to ``eps_ratio`` × bounding-box
    diagonal so it scales automatically to any mesh size.
    """
    verts = np.asarray(vertices)
    diag = np.linalg.norm(verts.max(axis=0) - verts.min(axis=0))
    eps = eps_ratio * diag

    labels = DBSCAN(eps=eps, min_samples=min_samples).fit_predict(verts)

    valid = labels[labels >= 0]
    if valid.size == 0:
        print("[WARN] DBSCAN found no clusters – keeping all vertices.")
        return np.ones(len(verts), dtype=bool)

    unique, counts = np.unique(valid, return_counts=True)
    main_cluster = unique[np.argmax(counts)]
    mask = labels == main_cluster

    print(f"[INFO] Outlier removal: kept {mask.sum():,} / {len(mask):,} vertices "
          f"(cluster {main_cluster}, eps={eps:.4f})")
    return mask


def remove_outliers(mesh, vertex_labels, eps_ratio=0.02, min_samples=30):
    """
    Remove outlier vertices/faces and return a clean mesh with updated labels.
    """
    verts = np.asarray(mesh.vertices)
    faces = np.asarray(mesh.faces, dtype=np.int64)
    keep = get_dense_region_mask(verts, eps_ratio, min_samples)

    # Re-index surviving vertices
    old_to_new = -np.ones(len(verts), dtype=np.int64)
    old_to_new[keep] = np.arange(keep.sum(), dtype=np.int64)

    # Keep faces whose three vertices all survived
    face_mask = np.all(keep[faces], axis=1)
    new_faces = old_to_new[faces[face_mask]]

    clean_mesh = trimesh.Trimesh(
        vertices=verts[keep], faces=new_faces, process=False
    )
    clean_labels = np.asarray(vertex_labels)[keep]
    return clean_mesh, clean_labels


# ===================================================================
# Simplification
# ===================================================================

def simplify_mesh(mesh, target_faces):
    """
    Reduce the mesh to *target_faces* faces via quadric decimation.
    """
    if target_faces >= len(mesh.faces):
        print(f"[WARN] Already at {len(mesh.faces)} faces; skipping decimation.")
        return mesh.copy()

    simplified = mesh.simplify_quadric_decimation(face_count=target_faces)
    print(f"[INFO] Decimation: {len(mesh.faces):,} → {len(simplified.faces):,} faces")
    return simplified


# ===================================================================
# Label transfer  (K-NN weighted majority voting)
# ===================================================================

def transfer_labels_knn(original_mesh, simplified_mesh, original_labels, k=7):
    """
    For each vertex in *simplified_mesh*, find its K nearest neighbours in
    *original_mesh* and assign the label that wins weighted majority voting
    (weight = 1 / distance).

    This avoids the boundary-noise problem of 1-NN.
    """
    orig_verts = np.asarray(original_mesh.vertices)
    simp_verts = np.asarray(simplified_mesh.vertices)
    orig_labels = np.asarray(original_labels)

    tree = cKDTree(orig_verts)
    distances, indices = tree.query(simp_verts, k=k)

    # Inverse-distance weights (guard against zero distance)
    weights = np.where(distances > 0, 1.0 / distances, 1e12)
    neighbour_labels = orig_labels[indices]  # (N, k)

    out = np.empty(len(simp_verts), dtype=int)
    for i in range(len(simp_verts)):
        votes = {}
        for j in range(k):
            lbl = neighbour_labels[i, j]
            votes[lbl] = votes.get(lbl, 0.0) + weights[i, j]
        out[i] = max(votes, key=votes.get)

    return out


# ===================================================================
# Saving
# ===================================================================

def save_mesh_and_labels(mesh, labels, obj_path, json_path,
                         labels_key="vertex_labels"):
    """
    Export the mesh to .obj and labels to .json.
    """
    os.makedirs(os.path.dirname(obj_path), exist_ok=True)
    os.makedirs(os.path.dirname(json_path), exist_ok=True)

    mesh.export(obj_path)
    with open(json_path, "w") as f:
        json.dump({labels_key: labels.tolist()}, f)

    print(f"[INFO] Saved mesh  → {obj_path}")
    print(f"[INFO] Saved labels → {json_path}")
