"""
compare_before_after.py
=======================
Polyscope side-by-side comparison of a dental scan before and after
the preparation pipeline (outlier removal + decimation + label transfer).

Both meshes are displayed in the same window, shifted apart on X,
using the same colourmap so labels are visually comparable.
"""

import argparse
import json

import numpy as np
import trimesh
import matplotlib.cm as cm
import polyscope as ps

from dental_prep.config import LABELS_JSON_KEY, OUTPUT_LABELS_KEY


def labels_to_colors(labels, label_to_idx, cmap):
    colors = np.zeros((len(labels), 3))
    for lbl in np.unique(labels):
        colors[labels == lbl] = cmap(label_to_idx[lbl])[:3]
    return colors


def compare(orig_obj, orig_json, simp_obj, simp_json,
            orig_key=LABELS_JSON_KEY, simp_key=OUTPUT_LABELS_KEY):

    orig_mesh = trimesh.load(orig_obj, process=False)
    with open(orig_json) as f:
        orig_labels = np.array(json.load(f)[orig_key], dtype=int)

    simp_mesh = trimesh.load(simp_obj, process=False)
    with open(simp_json) as f:
        simp_labels = np.array(json.load(f)[simp_key], dtype=int)

    all_unique = sorted(set(orig_labels.tolist()) | set(simp_labels.tolist()))
    n_classes = len(all_unique)
    cmap = cm.get_cmap("tab20", n_classes)
    label_to_idx = {lbl: i for i, lbl in enumerate(all_unique)}

    orig_colors = labels_to_colors(orig_labels, label_to_idx, cmap)
    simp_colors = labels_to_colors(simp_labels, label_to_idx, cmap)

    orig_verts = np.asarray(orig_mesh.vertices).copy()
    simp_verts = np.asarray(simp_mesh.vertices).copy()

    x_span = orig_verts[:, 0].max() - orig_verts[:, 0].min()
    simp_verts[:, 0] += x_span * 1.3

    ps.init()
    ps.set_ground_plane_mode("shadow_only")
    ps.set_up_dir("z_up")

    ps_orig = ps.register_surface_mesh(
        f"BEFORE  ({len(orig_mesh.vertices):,} v, {len(orig_mesh.faces):,} f)",
        orig_verts, orig_mesh.faces, smooth_shade=True,
    )
    ps_orig.add_color_quantity("tooth_labels", orig_colors,
                               defined_on="vertices", enabled=True)

    ps_simp = ps.register_surface_mesh(
        f"AFTER  ({len(simp_mesh.vertices):,} v, {len(simp_mesh.faces):,} f)",
        simp_verts, simp_mesh.faces, smooth_shade=True,
    )
    ps_simp.add_color_quantity("tooth_labels", simp_colors,
                               defined_on="vertices", enabled=True)

    ps.show()


def main():
    parser = argparse.ArgumentParser(
        description="Polyscope before/after comparison of dental arc preparation."
    )
    parser.add_argument("--orig-obj", required=True)
    parser.add_argument("--orig-json", required=True)
    parser.add_argument("--simp-obj", required=True)
    parser.add_argument("--simp-json", required=True)
    parser.add_argument("--orig-key", default=LABELS_JSON_KEY)
    parser.add_argument("--simp-key", default=OUTPUT_LABELS_KEY)
    args = parser.parse_args()

    compare(args.orig_obj, args.orig_json, args.simp_obj, args.simp_json,
            args.orig_key, args.simp_key)


if __name__ == "__main__":
    main()
