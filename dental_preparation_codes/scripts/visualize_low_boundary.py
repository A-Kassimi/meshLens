"""
visualize_low_boundary.py
=========================
Load all processed samples whose boundary accuracy is below a threshold
(default 40%) and display them side by side in Polyscope, along with
their original (pre-pipeline) counterparts for comparison.

Each pair (original + simplified) is laid out on a grid so you can
visually inspect where boundary labels went wrong.
"""

import argparse
import csv
import json
import glob
import os

import numpy as np
import trimesh
import matplotlib.cm as cm
import polyscope as ps

from dental_prep.config import (
    OUTPUT_LABELS_KEY, LABELS_JSON_KEY,
    ALL_PARTS_RAW_DIR, ALL_PARTS_OUTPUT_DIR,
)


def find_raw_files(raw_root, part, jaw, sample):
    """Locate the original .obj/.json for a sample."""
    stem = sample.replace(f"_{jaw}", "")
    obj_path = os.path.join(raw_root, part, jaw, stem, f"{sample}.obj")
    json_path = os.path.join(raw_root, part, jaw, stem, f"{sample}.json")
    if os.path.isfile(obj_path) and os.path.isfile(json_path):
        return obj_path, json_path
    return None, None


def load_mesh_labels(obj_path, json_path, key):
    mesh = trimesh.load(obj_path, process=False)
    if not isinstance(mesh, trimesh.Trimesh):
        mesh = trimesh.util.concatenate(mesh.dump())
    with open(json_path) as f:
        labels = np.array(json.load(f)[key], dtype=int)
    return mesh, labels


def labels_to_colors(labels, label_to_idx, cmap):
    colors = np.zeros((len(labels), 3))
    for lbl in np.unique(labels):
        if lbl in label_to_idx:
            colors[labels == lbl] = cmap(label_to_idx[lbl])[:3]
    return colors


def get_low_boundary_samples(csv_path, threshold):
    """Read batch_report.csv and return rows with boundary_acc < threshold."""
    samples = []
    with open(csv_path) as f:
        for row in csv.DictReader(f):
            if row["status"] != "OK":
                continue
            ba = float(row["boundary_acc"])
            if ba < threshold:
                samples.append(row)
    samples.sort(key=lambda r: float(r["boundary_acc"]))
    return samples


def main():
    parser = argparse.ArgumentParser(
        description="Visualize samples with low boundary accuracy."
    )
    parser.add_argument("--threshold", type=float, default=40.0,
                        help="Show samples with boundary_acc < this value (default 40%%)")
    parser.add_argument("--csv", default=os.path.join(ALL_PARTS_OUTPUT_DIR, "batch_report.csv"))
    parser.add_argument("--raw-dir", default=ALL_PARTS_RAW_DIR)
    parser.add_argument("--out-dir", default=ALL_PARTS_OUTPUT_DIR)
    args = parser.parse_args()

    samples = get_low_boundary_samples(args.csv, args.threshold)
    if not samples:
        print(f"No samples found with boundary accuracy < {args.threshold}%")
        return

    print(f"Found {len(samples)} sample(s) with boundary accuracy < {args.threshold}%:\n")
    for r in samples:
        print(f"  {r['part']}/{r['jaw']}/{r['sample']}  "
              f"bnd={float(r['boundary_acc']):.1f}%  rt={float(r['roundtrip_acc']):.1f}%")

    # Collect all unique labels across every mesh for a shared colourmap
    all_labels_set = set()
    loaded = []

    for row in samples:
        part, jaw, sample = row["part"], row["jaw"], row["sample"]

        simp_obj = os.path.join(args.out_dir, part, jaw, f"{sample}.obj")
        simp_json = os.path.join(args.out_dir, part, jaw, f"{sample}.json")
        orig_obj, orig_json = find_raw_files(args.raw_dir, part, jaw, sample)

        simp_mesh, simp_labels = load_mesh_labels(simp_obj, simp_json, OUTPUT_LABELS_KEY)
        all_labels_set.update(simp_labels.tolist())

        orig_mesh, orig_labels = None, None
        if orig_obj:
            orig_mesh, orig_labels = load_mesh_labels(orig_obj, orig_json, LABELS_JSON_KEY)
            all_labels_set.update(orig_labels.tolist())

        loaded.append((row, simp_mesh, simp_labels, orig_mesh, orig_labels))

    all_unique = sorted(all_labels_set)
    cmap = cm.get_cmap("tab20", len(all_unique))
    label_to_idx = {lbl: i for i, lbl in enumerate(all_unique)}

    # Layout: one row per sample, two columns (original | simplified)
    ps.init()
    ps.set_ground_plane_mode("shadow_only")
    ps.set_up_dir("z_up")

    row_spacing = 0.0
    col_spacing = 0.0

    for idx, (row, simp_mesh, simp_labels, orig_mesh, orig_labels) in enumerate(loaded):
        sample = row["sample"]
        ba = float(row["boundary_acc"])
        rt = float(row["roundtrip_acc"])

        simp_verts = np.asarray(simp_mesh.vertices).copy()
        x_span = simp_verts[:, 0].max() - simp_verts[:, 0].min()
        if x_span > col_spacing:
            col_spacing = x_span
        y_span = simp_verts[:, 1].max() - simp_verts[:, 1].min()
        if y_span > row_spacing:
            row_spacing = y_span

    col_spacing *= 1.5
    row_spacing *= 1.5

    for idx, (row, simp_mesh, simp_labels, orig_mesh, orig_labels) in enumerate(loaded):
        sample = row["sample"]
        ba = float(row["boundary_acc"])
        rt = float(row["roundtrip_acc"])
        y_offset = -idx * row_spacing

        # Simplified mesh (right column)
        simp_verts = np.asarray(simp_mesh.vertices).copy()
        simp_verts[:, 0] += col_spacing
        simp_verts[:, 1] += y_offset
        simp_colors = labels_to_colors(simp_labels, label_to_idx, cmap)

        tag = f"[bnd={ba:.0f}% rt={rt:.0f}%]"
        ps_simp = ps.register_surface_mesh(
            f"SIMPLIFIED {sample} {tag}",
            simp_verts, simp_mesh.faces, smooth_shade=True,
        )
        ps_simp.add_color_quantity("tooth_labels", simp_colors,
                                   defined_on="vertices", enabled=True)

        # Original mesh (left column)
        if orig_mesh is not None and orig_labels is not None:
            orig_verts = np.asarray(orig_mesh.vertices).copy()
            orig_verts[:, 1] += y_offset
            orig_colors = labels_to_colors(orig_labels, label_to_idx, cmap)

            ps_orig = ps.register_surface_mesh(
                f"ORIGINAL {sample}",
                orig_verts, orig_mesh.faces, smooth_shade=True,
            )
            ps_orig.add_color_quantity("tooth_labels", orig_colors,
                                       defined_on="vertices", enabled=True)

    print(f"\nOpening Polyscope with {len(loaded)} sample(s)...")
    ps.show()


if __name__ == "__main__":
    main()
