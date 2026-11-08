"""
evaluate_labels.py
==================
Quantitative evaluation of label-transfer quality.

Metrics reported (suitable for a paper table):
  - Round-trip accuracy: project simplified labels back onto the original
    mesh via nearest-neighbour and measure agreement with ground truth.
  - Interior / boundary vertex accuracy: separately evaluated so you can
    show that interior labels are near-perfect and boundary labels are
    still high.
  - Class distribution shift: per-class proportion change after
    decimation (should be ≈ 0).
"""

import argparse
import json
from collections import Counter

import numpy as np
from scipy.spatial import cKDTree

from dental_prep.config import LABELS_JSON_KEY, OUTPUT_LABELS_KEY


def evaluate(orig_verts, orig_labels, simp_verts, simp_labels, k_boundary=5):
    """
    Run all quality metrics and return a results dict.

    Parameters
    ----------
    k_boundary : int
        Number of neighbours used to decide whether a simplified vertex
        sits on a tooth boundary.
    """
    orig_labels = np.asarray(orig_labels)
    simp_labels = np.asarray(simp_labels)

    # ---- Round-trip accuracy ----
    tree_simp = cKDTree(simp_verts)
    _, nn_idx = tree_simp.query(orig_verts, k=1)
    back_proj = simp_labels[nn_idx]
    roundtrip_acc = np.mean(back_proj == orig_labels) * 100

    # ---- Boundary vs interior ----
    tree_orig = cKDTree(orig_verts)
    _, nbr_idx = tree_orig.query(simp_verts, k=k_boundary)
    nbr_labels = orig_labels[nbr_idx]

    is_boundary = np.array([
        len(set(nbr_labels[i])) > 1 for i in range(len(simp_verts))
    ])

    n_bnd = is_boundary.sum()
    n_int = (~is_boundary).sum()

    bnd_acc = (np.mean(
        simp_labels[is_boundary] == orig_labels[nbr_idx[is_boundary, 0]]
    ) * 100) if n_bnd else 100.0

    int_acc = (np.mean(
        simp_labels[~is_boundary] == orig_labels[nbr_idx[~is_boundary, 0]]
    ) * 100) if n_int else 100.0

    # ---- Class distribution ----
    orig_dist = Counter(orig_labels.tolist())
    simp_dist = Counter(simp_labels.tolist())
    all_cls = sorted(set(orig_dist) | set(simp_dist))
    ot = len(orig_labels)
    st = len(simp_labels)

    dist_table = []
    for c in all_cls:
        op = 100.0 * orig_dist.get(c, 0) / ot
        sp = 100.0 * simp_dist.get(c, 0) / st
        dist_table.append((c, op, sp, sp - op))

    return {
        "roundtrip_accuracy": roundtrip_acc,
        "interior_accuracy": int_acc,
        "boundary_accuracy": bnd_acc,
        "n_interior": n_int,
        "n_boundary": n_bnd,
        "class_distribution": dist_table,
    }


def print_report(res):
    """Pretty-print the evaluation report."""
    print("\n" + "=" * 65)
    print("       LABEL TRANSFER QUALITY REPORT")
    print("=" * 65)
    print(f"\n  Round-trip accuracy:       {res['roundtrip_accuracy']:.2f}%")
    print(f"  Interior vertex accuracy:  {res['interior_accuracy']:.2f}%"
          f"  ({res['n_interior']:,} vertices)")
    print(f"  Boundary vertex accuracy:  {res['boundary_accuracy']:.2f}%"
          f"  ({res['n_boundary']:,} vertices)")

    print(f"\n  {'Class':>8}  {'Orig %':>8}  {'Simp %':>8}  {'Δ':>8}")
    print(f"  {'-'*8}  {'-'*8}  {'-'*8}  {'-'*8}")
    for cls, op, sp, delta in res["class_distribution"]:
        print(f"  {cls:>8}  {op:>7.2f}%  {sp:>7.2f}%  {delta:>+7.2f}%")

    print("=" * 65 + "\n")


def main():
    parser = argparse.ArgumentParser(
        description="Evaluate label-transfer quality."
    )
    parser.add_argument("--orig-obj", required=True)
    parser.add_argument("--orig-json", required=True)
    parser.add_argument("--simp-obj", required=True)
    parser.add_argument("--simp-json", required=True)
    args = parser.parse_args()

    import trimesh

    orig_mesh = trimesh.load(args.orig_obj, process=False)
    with open(args.orig_json) as f:
        orig_labels = np.array(json.load(f).get(
            OUTPUT_LABELS_KEY, json.load(open(args.orig_json))[LABELS_JSON_KEY]
        ), dtype=int)

    simp_mesh = trimesh.load(args.simp_obj, process=False)
    with open(args.simp_json) as f:
        simp_labels = np.array(json.load(f)[OUTPUT_LABELS_KEY], dtype=int)

    print(f"Original: {len(orig_mesh.vertices):,} verts, "
          f"{len(orig_mesh.faces):,} faces")
    print(f"Simplified: {len(simp_mesh.vertices):,} verts, "
          f"{len(simp_mesh.faces):,} faces")

    res = evaluate(
        np.asarray(orig_mesh.vertices), orig_labels,
        np.asarray(simp_mesh.vertices), simp_labels,
    )
    print_report(res)


if __name__ == "__main__":
    main()
