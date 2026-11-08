"""
batch_prepare.py
================
Process **all** dental scans in a directory tree through the preparation
pipeline and collect dataset-level statistics at the end.
"""

import argparse
import glob
import os
import time
from collections import Counter

import numpy as np

from dental_prep.config import (
    RAW_DATA_DIR, OUTPUT_DIR, TARGET_FACES, KNN_K,
    EPS_RATIO, DBSCAN_MIN_SAMPLES, LABELS_JSON_KEY, OUTPUT_LABELS_KEY,
)
from dental_prep.mesh_utils import (
    load_mesh_and_labels, repair_mesh, check_mesh_quality,
    remove_outliers, simplify_mesh,
    transfer_labels_knn, save_mesh_and_labels,
)
from dental_prep.evaluate_labels import evaluate, print_report


def discover_samples(raw_dir):
    """
    Walk the raw data directory and yield (obj_path, json_path) pairs.
    Supports both flat and nested layouts.
    """
    for obj_path in sorted(glob.glob(os.path.join(raw_dir, "**", "*.obj"),
                                     recursive=True)):
        base = os.path.splitext(obj_path)[0]
        json_path = base + ".json"
        if os.path.isfile(json_path):
            yield obj_path, json_path


def process_one(obj_path, json_path, out_dir, target_faces, knn_k):
    """
    Full pipeline for a single scan.  Returns (simplified_mesh,
    simplified_labels, clean_mesh, clean_labels, quality_result).
    """
    name = os.path.splitext(os.path.basename(obj_path))[0]

    mesh, labels = load_mesh_and_labels(obj_path, json_path, LABELS_JSON_KEY)

    repaired_mesh, repaired_labels = repair_mesh(mesh, labels)

    clean_mesh, clean_labels = remove_outliers(
        repaired_mesh, repaired_labels, EPS_RATIO, DBSCAN_MIN_SAMPLES
    )
    simp_mesh = simplify_mesh(clean_mesh, target_faces)
    simp_labels = transfer_labels_knn(clean_mesh, simp_mesh, clean_labels, k=knn_k)

    simp_mesh, simp_labels = repair_mesh(simp_mesh, simp_labels)

    quality = check_mesh_quality(simp_mesh, label=name)

    out_obj = os.path.join(out_dir, f"{name}.obj")
    out_json = os.path.join(out_dir, f"{name}.json")
    save_mesh_and_labels(simp_mesh, simp_labels, out_obj, out_json, OUTPUT_LABELS_KEY)

    return simp_mesh, simp_labels, clean_mesh, clean_labels, quality


def main():
    parser = argparse.ArgumentParser(
        description="Batch-process all dental scans."
    )
    parser.add_argument("--raw-dir", default=RAW_DATA_DIR)
    parser.add_argument("--out-dir", default=OUTPUT_DIR)
    parser.add_argument("--target-faces", type=int, default=TARGET_FACES)
    parser.add_argument("--knn-k", type=int, default=KNN_K)
    args = parser.parse_args()

    samples = list(discover_samples(args.raw_dir))
    if not samples:
        print(f"[ERROR] No .obj/.json pairs found in {args.raw_dir}")
        return

    print(f"\nFound {len(samples)} sample(s) in {args.raw_dir}\n")

    all_roundtrip = []
    all_interior = []
    all_boundary = []
    global_label_counts = Counter()
    total_verts = 0
    total_faces = 0
    quality_passed = 0
    quality_failed_names = []

    t0 = time.time()

    for i, (obj_p, json_p) in enumerate(samples, 1):
        print(f"\n[{i}/{len(samples)}] {os.path.basename(obj_p)}")
        try:
            simp_mesh, simp_labels, clean_mesh, clean_labels, quality = \
                process_one(
                    obj_p, json_p, args.out_dir, args.target_faces, args.knn_k
                )

            if quality["passed"]:
                quality_passed += 1
            else:
                quality_failed_names.append(os.path.basename(obj_p))

            res = evaluate(
                np.asarray(clean_mesh.vertices), clean_labels,
                np.asarray(simp_mesh.vertices), simp_labels,
            )
            all_roundtrip.append(res["roundtrip_accuracy"])
            all_interior.append(res["interior_accuracy"])
            all_boundary.append(res["boundary_accuracy"])

            global_label_counts.update(simp_labels.tolist())
            total_verts += len(simp_mesh.vertices)
            total_faces += len(simp_mesh.faces)

        except Exception as e:
            print(f"  [SKIP] Error: {e}")

    elapsed = time.time() - t0

    # ---- Aggregate report ----
    n = len(all_roundtrip)
    print("\n" + "=" * 65)
    print("       BATCH DATASET PREPARATION REPORT")
    print("=" * 65)
    print(f"\n  Samples processed:   {n} / {len(samples)}")
    print(f"  Total time:          {elapsed:.1f}s  "
          f"({elapsed/max(n,1):.1f}s per sample)")
    print(f"  Total vertices:      {total_verts:,}")
    print(f"  Total faces:         {total_faces:,}")

    print(f"\n  Mesh quality:")
    print(f"    Passed:  {quality_passed} / {n}")
    if quality_failed_names:
        print(f"    Failed:  {', '.join(quality_failed_names)}")

    if n > 0:
        print(f"\n  Label transfer quality (mean ± std over {n} samples):")
        print(f"    Round-trip accuracy:  "
              f"{np.mean(all_roundtrip):.2f}% ± {np.std(all_roundtrip):.2f}%")
        print(f"    Interior accuracy:   "
              f"{np.mean(all_interior):.2f}% ± {np.std(all_interior):.2f}%")
        print(f"    Boundary accuracy:   "
              f"{np.mean(all_boundary):.2f}% ± {np.std(all_boundary):.2f}%")

        print(f"\n  Global class distribution (all samples combined):")
        total_lbl = sum(global_label_counts.values())
        print(f"    {'Class':>8}  {'Count':>10}  {'%':>8}")
        print(f"    {'-'*8}  {'-'*10}  {'-'*8}")
        for cls in sorted(global_label_counts):
            cnt = global_label_counts[cls]
            pct = 100.0 * cnt / total_lbl
            print(f"    {cls:>8}  {cnt:>10,}  {pct:>7.2f}%")

    print("=" * 65)
    print(f"\n  Output saved to: {args.out_dir}\n")


if __name__ == "__main__":
    main()
