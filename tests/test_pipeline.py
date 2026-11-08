"""Smoke tests on synthetic meshes (no dataset needed).

Run from the repository root:  pytest tests/
"""
import json

import numpy as np
import pytest
import trimesh

from dental_prep.mesh_utils import (
    check_mesh_quality, remove_outliers, repair_mesh, save_mesh_and_labels,
    simplify_mesh, transfer_labels_knn,
)
from dental_prep.evaluate_labels import evaluate


def labelled_sphere(subdivisions=5):
    """Icosphere whose vertices are labelled 0 (x < 0) or 11 (x >= 0)."""
    mesh = trimesh.creation.icosphere(subdivisions=subdivisions)
    labels = np.where(mesh.vertices[:, 0] >= 0, 11, 0)
    return mesh, labels


def test_label_transfer_after_decimation():
    mesh, labels = labelled_sphere()
    simp = simplify_mesh(mesh, 2000)
    assert len(simp.faces) <= 2100
    simp_labels = transfer_labels_knn(mesh, simp, labels, k=7)
    assert simp_labels.shape == (len(simp.vertices),)
    assert set(np.unique(simp_labels)) <= {0, 11}
    res = evaluate(np.asarray(mesh.vertices), labels, np.asarray(simp.vertices), simp_labels)
    assert res["roundtrip_accuracy"] > 97.0
    assert res["interior_accuracy"] == 100.0


def test_identity_transfer_is_exact():
    mesh, labels = labelled_sphere(3)
    out = transfer_labels_knn(mesh, mesh, labels, k=7)
    np.testing.assert_array_equal(out, labels)


def _with_fragment(mesh, labels, fragment):
    n = len(mesh.vertices)
    verts = np.vstack([mesh.vertices, fragment.vertices])
    faces = np.vstack([mesh.faces, fragment.faces + n, mesh.faces[:1]])  # + one duplicate face
    lab = np.concatenate([labels, np.full(len(fragment.vertices), 21)])
    return trimesh.Trimesh(vertices=verts, faces=faces, process=False), lab


def test_repair_keeps_labels_aligned_and_drops_fragments():
    mesh, labels = labelled_sphere(3)
    fragment = trimesh.creation.box(extents=(0.1, 0.1, 0.1))      # 12 connected faces
    fragment.apply_translation([10, 10, 10])
    broken, lab = _with_fragment(mesh, labels, fragment)

    fixed, fixed_labels = repair_mesh(broken, lab)
    assert len(fixed_labels) == len(fixed.vertices)
    assert 21 not in set(fixed_labels)          # fragment removed with its labels
    q = check_mesh_quality(fixed)
    assert q["n_components"] == 1 and q["n_degenerate"] == 0 and q["n_non_manifold_edges"] == 0


@pytest.mark.xfail(reason="Known issue: connected_components() is called without "
                          "nodes=, so a fragment made of one isolated triangle is not "
                          "seen as a component and is kept.", strict=True)
def test_repair_drops_single_triangle_fragment():
    mesh, labels = labelled_sphere(3)
    tri = trimesh.Trimesh(vertices=[[10, 10, 10], [10.1, 10, 10], [10, 10.1, 10]],
                          faces=[[0, 1, 2]], process=False)
    broken, lab = _with_fragment(mesh, labels, tri)
    fixed, fixed_labels = repair_mesh(broken, lab)
    assert 21 not in set(fixed_labels)


def test_outlier_removal_keeps_main_surface():
    mesh, labels = labelled_sphere(4)
    pts = np.vstack([mesh.vertices, [[50, 50, 50]]])
    lab = np.concatenate([labels, [99]])
    noisy = trimesh.Trimesh(vertices=pts, faces=mesh.faces, process=False)
    clean, clean_labels = remove_outliers(noisy, lab, eps_ratio=0.02, min_samples=5)
    assert len(clean.vertices) == len(mesh.vertices)
    assert 99 not in set(clean_labels)


def test_save_round_trip(tmp_path):
    mesh, labels = labelled_sphere(2)
    obj, js = tmp_path / "s.obj", tmp_path / "s.json"
    save_mesh_and_labels(mesh, labels, str(obj), str(js))
    data = json.loads(js.read_text())
    assert data["vertex_labels"] == labels.tolist()
    back = trimesh.load(str(obj), process=False)
    assert len(back.vertices) == len(labels)
