"""
Re-run only the samples that failed in the initial batch.
Reads batch_report.csv, finds ERROR rows, re-processes them,
and writes an updated CSV.
"""

import csv
import os
import time
from collections import Counter

import numpy as np

from dental_prep.config import (
    TARGET_FACES, KNN_K,
    EPS_RATIO, DBSCAN_MIN_SAMPLES, LABELS_JSON_KEY, OUTPUT_LABELS_KEY,
    ALL_PARTS_RAW_DIR, ALL_PARTS_OUTPUT_DIR,
)
from dental_prep.mesh_utils import (
    load_mesh_and_labels, repair_mesh, check_mesh_quality,
    remove_outliers, simplify_mesh,
    transfer_labels_knn, save_mesh_and_labels,
)
from dental_prep.evaluate_labels import evaluate


def find_obj_json(raw_dir, part, jaw, sample):
    """Locate the .obj and .json for a given sample."""
    base_dir = os.path.join(raw_dir, part, jaw)
    stem = sample.replace(f"_{jaw}", "")
    candidate_dir = os.path.join(base_dir, stem)
    obj_path = os.path.join(candidate_dir, f"{sample}.obj")
    json_path = os.path.join(candidate_dir, f"{sample}.json")
    if os.path.isfile(obj_path) and os.path.isfile(json_path):
        return obj_path, json_path
    return None, None


def process_one(obj_path, json_path, out_dir, target_faces, knn_k):
    name = os.path.splitext(os.path.basename(obj_path))[0]
    mesh, labels = load_mesh_and_labels(obj_path, json_path, LABELS_JSON_KEY)
    n_verts_raw, n_faces_raw = len(mesh.vertices), len(mesh.faces)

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

    return simp_mesh, simp_labels, clean_mesh, clean_labels, quality, n_verts_raw, n_faces_raw


def main():
    csv_path = os.path.join(ALL_PARTS_OUTPUT_DIR, "batch_report.csv")
    with open(csv_path, "r") as f:
        reader = csv.DictReader(f)
        all_rows = list(reader)

    failed = [r for r in all_rows if r["status"].startswith("ERROR")]
    ok_rows = [r for r in all_rows if not r["status"].startswith("ERROR")]

    print(f"Found {len(failed)} failed samples to re-process.\n")

    fixed_rows = []
    still_failed = []

    for i, row in enumerate(failed, 1):
        part, jaw, sample = row["part"], row["jaw"], row["sample"]
        obj_path, json_path = find_obj_json(ALL_PARTS_RAW_DIR, part, jaw, sample)

        if obj_path is None:
            print(f"  [{i}/{len(failed)}] {part}/{jaw}/{sample} — source files not found, skipping")
            still_failed.append(row)
            continue

        out_dir = os.path.join(ALL_PARTS_OUTPUT_DIR, part, jaw)
        os.makedirs(out_dir, exist_ok=True)

        print(f"  [{i}/{len(failed)}] {part}/{jaw}/{sample}")
        t0 = time.time()

        try:
            simp_mesh, simp_labels, clean_mesh, clean_labels, quality, n_v_raw, n_f_raw = \
                process_one(obj_path, json_path, out_dir, TARGET_FACES, KNN_K)

            res = evaluate(
                np.asarray(clean_mesh.vertices), clean_labels,
                np.asarray(simp_mesh.vertices), simp_labels,
            )
            elapsed = time.time() - t0

            fixed_rows.append({
                "part": part, "jaw": jaw, "sample": sample,
                "status": "OK",
                "raw_verts": n_v_raw, "raw_faces": n_f_raw,
                "final_verts": len(simp_mesh.vertices),
                "final_faces": len(simp_mesh.faces),
                "quality_passed": quality["passed"],
                "roundtrip_acc": f"{res['roundtrip_accuracy']:.4f}",
                "interior_acc": f"{res['interior_accuracy']:.4f}",
                "boundary_acc": f"{res['boundary_accuracy']:.4f}",
                "time_s": f"{elapsed:.2f}",
            })
        except Exception as e:
            elapsed = time.time() - t0
            print(f"    [STILL FAILED] {e}")
            row_copy = dict(row)
            row_copy["status"] = f"ERROR: {e}"
            still_failed.append(row_copy)

    merged = ok_rows + fixed_rows + still_failed
    fieldnames = [
        "part", "jaw", "sample", "status",
        "raw_verts", "raw_faces", "final_verts", "final_faces",
        "quality_passed", "roundtrip_acc", "interior_acc", "boundary_acc",
        "time_s",
    ]
    with open(csv_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for r in merged:
            writer.writerow(r)

    print(f"\n{'='*60}")
    print(f"  Re-run complete:")
    print(f"    Previously failed:  {len(failed)}")
    print(f"    Now fixed:          {len(fixed_rows)}")
    print(f"    Still failing:      {len(still_failed)}")
    print(f"  Updated CSV → {csv_path}")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    main()
