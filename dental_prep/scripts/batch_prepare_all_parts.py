"""
batch_prepare_all_parts.py
==========================
Process **all** dental scans across every data part (data_part_1 … data_part_6)
and both jaws (upper + lower) through the preparation pipeline.
"""

import argparse
import csv
import glob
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


def discover_samples(raw_dir):
    """
    Walk the raw data directory and yield (mesh_path, json_path, obj_path)
    triples.  Prefers .stl meshes; falls back to .obj when no .stl exists.
    *obj_path* is the companion labelled .obj used for label transfer when
    the mesh is an .stl (may be None).
    """
    seen_dirs = set()

    for stl_path in sorted(glob.glob(os.path.join(raw_dir, "**", "*.stl"),
                                     recursive=True)):
        sample_dir = os.path.dirname(stl_path)
        seen_dirs.add(sample_dir)

        json_candidates = sorted(
            f for f in os.listdir(sample_dir) if f.endswith(".json")
        )
        obj_candidates = sorted(
            f for f in os.listdir(sample_dir)
            if f.endswith(".obj") and "_m." not in f
        )
        if not json_candidates:
            print(f"  [WARN] No .json next to {stl_path}; skipping")
            continue

        json_path = os.path.join(sample_dir, json_candidates[0])
        obj_path = (
            os.path.join(sample_dir, obj_candidates[0])
            if obj_candidates else None
        )
        yield stl_path, json_path, obj_path

    # Fallback: .obj/.json pairs in folders that have no .stl
    for obj_path in sorted(glob.glob(os.path.join(raw_dir, "**", "*.obj"),
                                     recursive=True)):
        if "_m." in os.path.basename(obj_path):
            continue
        sample_dir = os.path.dirname(obj_path)
        if sample_dir in seen_dirs:
            continue
        base = os.path.splitext(obj_path)[0]
        json_path = base + ".json"
        if os.path.isfile(json_path):
            yield obj_path, json_path, None


def process_one(mesh_path, json_path, out_dir, target_faces, knn_k,
                label_source_mesh_path=None):
    """
    Full pipeline for a single scan.  Returns (simplified_mesh,
    simplified_labels, clean_mesh, clean_labels, quality_result).
    """
    name = os.path.splitext(os.path.basename(mesh_path))[0]
    # Prefer labelled basename (e.g. ID_upper) when mesh is plain ID.stl
    if label_source_mesh_path:
        name = os.path.splitext(os.path.basename(label_source_mesh_path))[0]
    elif json_path:
        jname = os.path.splitext(os.path.basename(json_path))[0]
        if jname:
            name = jname

    mesh, labels = load_mesh_and_labels(
        mesh_path, json_path, LABELS_JSON_KEY,
        label_source_mesh_path=label_source_mesh_path,
        knn_k=knn_k,
    )
    n_verts_raw = len(mesh.vertices)
    n_faces_raw = len(mesh.faces)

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


def process_jaw_dir(jaw_dir, out_dir, target_faces, knn_k, part_name, jaw_name):
    """
    Process all scans in one jaw directory (e.g. data_part_1/upper/).
    Returns a list of per-sample result dicts.
    """
    samples = list(discover_samples(jaw_dir))
    if not samples:
        print(f"  [WARN] No .stl/.obj + .json pairs found in {jaw_dir}")
        return []

    print(f"\n  Found {len(samples)} sample(s) in {part_name}/{jaw_name}")
    os.makedirs(out_dir, exist_ok=True)
    results = []

    for i, (mesh_p, json_p, obj_p) in enumerate(samples, 1):
        sample_name = os.path.splitext(os.path.basename(mesh_p))[0]
        if obj_p:
            sample_name = os.path.splitext(os.path.basename(obj_p))[0]
        print(f"\n  [{i}/{len(samples)}] {sample_name}  "
              f"(mesh={os.path.basename(mesh_p)})")
        t_start = time.time()

        try:
            simp_mesh, simp_labels, clean_mesh, clean_labels, quality, n_v_raw, n_f_raw = \
                process_one(
                    mesh_p, json_p, out_dir, target_faces, knn_k,
                    label_source_mesh_path=obj_p,
                )

            res = evaluate(
                np.asarray(clean_mesh.vertices), clean_labels,
                np.asarray(simp_mesh.vertices), simp_labels,
            )

            elapsed = time.time() - t_start
            results.append({
                "part": part_name,
                "jaw": jaw_name,
                "sample": sample_name,
                "status": "OK",
                "raw_verts": n_v_raw,
                "raw_faces": n_f_raw,
                "final_verts": len(simp_mesh.vertices),
                "final_faces": len(simp_mesh.faces),
                "quality_passed": quality["passed"],
                "roundtrip_acc": res["roundtrip_accuracy"],
                "interior_acc": res["interior_accuracy"],
                "boundary_acc": res["boundary_accuracy"],
                "time_s": elapsed,
                "label_counts": Counter(simp_labels.tolist()),
            })

        except Exception as e:
            elapsed = time.time() - t_start
            print(f"  [SKIP] Error: {e}")
            results.append({
                "part": part_name,
                "jaw": jaw_name,
                "sample": sample_name,
                "status": f"ERROR: {e}",
                "raw_verts": 0, "raw_faces": 0,
                "final_verts": 0, "final_faces": 0,
                "quality_passed": False,
                "roundtrip_acc": 0, "interior_acc": 0, "boundary_acc": 0,
                "time_s": elapsed,
                "label_counts": Counter(),
            })

    return results


def save_csv_report(all_results, csv_path):
    """Write a per-sample CSV for analysis."""
    fieldnames = [
        "part", "jaw", "sample", "status",
        "raw_verts", "raw_faces", "final_verts", "final_faces",
        "quality_passed", "roundtrip_acc", "interior_acc", "boundary_acc",
        "time_s",
    ]
    os.makedirs(os.path.dirname(csv_path), exist_ok=True)
    with open(csv_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for r in all_results:
            writer.writerow(r)
    print(f"\n  [INFO] CSV report saved → {csv_path}")


def print_aggregate_report(all_results, elapsed_total):
    """Print the full aggregate report."""
    ok_results = [r for r in all_results if r["status"] == "OK"]
    n_total = len(all_results)
    n_ok = len(ok_results)
    n_fail = n_total - n_ok

    print("\n" + "=" * 70)
    print("       FULL DATASET PREPARATION REPORT  (ALL PARTS)")
    print("=" * 70)

    print(f"\n  Samples attempted:   {n_total}")
    print(f"  Samples succeeded:   {n_ok}")
    if n_fail:
        print(f"  Samples FAILED:      {n_fail}")
        for r in all_results:
            if r["status"] != "OK":
                print(f"    - {r['part']}/{r['jaw']}/{r['sample']}: {r['status']}")

    print(f"\n  Total time:          {elapsed_total:.1f}s  "
          f"({elapsed_total / max(n_ok, 1):.1f}s per sample)")

    if not ok_results:
        print("  No successful samples to report on.")
        print("=" * 70)
        return

    total_verts = sum(r["final_verts"] for r in ok_results)
    total_faces = sum(r["final_faces"] for r in ok_results)
    quality_passed = sum(1 for r in ok_results if r["quality_passed"])

    print(f"  Total output vertices: {total_verts:,}")
    print(f"  Total output faces:    {total_faces:,}")

    print(f"\n  Mesh quality:")
    print(f"    Passed:  {quality_passed} / {n_ok}")
    if quality_passed < n_ok:
        failed_names = [
            f"{r['part']}/{r['jaw']}/{r['sample']}"
            for r in ok_results if not r["quality_passed"]
        ]
        for fn in failed_names[:20]:
            print(f"    FAIL: {fn}")
        if len(failed_names) > 20:
            print(f"    ... and {len(failed_names) - 20} more")

    roundtrips = [r["roundtrip_acc"] for r in ok_results]
    interiors = [r["interior_acc"] for r in ok_results]
    boundaries = [r["boundary_acc"] for r in ok_results]

    print(f"\n  Label transfer quality (mean +/- std over {n_ok} samples):")
    print(f"    Round-trip accuracy:  "
          f"{np.mean(roundtrips):.2f}% +/- {np.std(roundtrips):.2f}%")
    print(f"    Interior accuracy:    "
          f"{np.mean(interiors):.2f}% +/- {np.std(interiors):.2f}%")
    print(f"    Boundary accuracy:    "
          f"{np.mean(boundaries):.2f}% +/- {np.std(boundaries):.2f}%")

    # Per-part breakdown
    parts = sorted(set(r["part"] for r in ok_results))
    if len(parts) > 1:
        print(f"\n  {'─' * 66}")
        print(f"  Per-part breakdown:")
        print(f"  {'Part':<14} {'Jaw':<7} {'N':>5} {'RT%':>8} {'Int%':>8} {'Bnd%':>8} {'QPass':>6}")
        print(f"  {'─' * 14} {'─' * 7} {'─' * 5} {'─' * 8} {'─' * 8} {'─' * 8} {'─' * 6}")

        for part in parts:
            for jaw in ["upper", "lower"]:
                subset = [r for r in ok_results if r["part"] == part and r["jaw"] == jaw]
                if not subset:
                    continue
                n = len(subset)
                rt = np.mean([r["roundtrip_acc"] for r in subset])
                it = np.mean([r["interior_acc"] for r in subset])
                bd = np.mean([r["boundary_acc"] for r in subset])
                qp = sum(1 for r in subset if r["quality_passed"])
                print(f"  {part:<14} {jaw:<7} {n:>5} {rt:>7.2f}% {it:>7.2f}% {bd:>7.2f}% {qp:>4}/{n}")

    # Global class distribution
    global_label_counts = Counter()
    for r in ok_results:
        global_label_counts.update(r["label_counts"])

    if global_label_counts:
        total_lbl = sum(global_label_counts.values())
        print(f"\n  Global class distribution ({total_lbl:,} labelled vertices):")
        print(f"    {'Class':>8}  {'Count':>10}  {'%':>8}")
        print(f"    {'─' * 8}  {'─' * 10}  {'─' * 8}")
        for cls in sorted(global_label_counts):
            cnt = global_label_counts[cls]
            pct = 100.0 * cnt / total_lbl
            print(f"    {cls:>8}  {cnt:>10,}  {pct:>7.2f}%")

    print("\n" + "=" * 70)


def main():
    parser = argparse.ArgumentParser(
        description="Batch-process all dental scans across all data parts."
    )
    parser.add_argument("--raw-dir", default=ALL_PARTS_RAW_DIR,
                        help="Root directory containing data_part_* folders")
    parser.add_argument("--out-dir", default=ALL_PARTS_OUTPUT_DIR,
                        help="Output root directory")
    parser.add_argument("--target-faces", type=int, default=TARGET_FACES)
    parser.add_argument("--knn-k", type=int, default=KNN_K)
    parser.add_argument("--parts", nargs="+", type=int, default=None,
                        help="Which parts to process (e.g. 1 2 3). Default: all found.")
    parser.add_argument("--jaws", nargs="+", default=["upper", "lower"],
                        choices=["upper", "lower"],
                        help="Which jaws to process. Default: both.")
    args = parser.parse_args()

    part_dirs = sorted(glob.glob(os.path.join(args.raw_dir, "data_part_*")))
    if not part_dirs:
        print(f"[ERROR] No data_part_* directories found in {args.raw_dir}")
        return

    if args.parts is not None:
        requested = {f"data_part_{p}" for p in args.parts}
        part_dirs = [d for d in part_dirs if os.path.basename(d) in requested]

    print("=" * 70)
    print("  DENTAL ARCS DATASET PREPARATION — ALL PARTS")
    print("=" * 70)
    print(f"\n  Raw data root:  {args.raw_dir}")
    print(f"  Output root:    {args.out_dir}")
    print(f"  Target faces:   {args.target_faces}")
    print(f"  KNN K:          {args.knn_k}")
    print(f"  Parts found:    {[os.path.basename(d) for d in part_dirs]}")
    print(f"  Jaws:           {args.jaws}")

    all_results = []
    t0 = time.time()

    for part_dir in part_dirs:
        part_name = os.path.basename(part_dir)
        print(f"\n{'─' * 70}")
        print(f"  PART: {part_name}")
        print(f"{'─' * 70}")

        for jaw in args.jaws:
            jaw_dir = os.path.join(part_dir, jaw)
            if not os.path.isdir(jaw_dir):
                print(f"  [WARN] Directory not found: {jaw_dir}")
                continue

            jaw_out = os.path.join(args.out_dir, part_name, jaw)
            results = process_jaw_dir(
                jaw_dir, jaw_out, args.target_faces, args.knn_k,
                part_name, jaw,
            )
            all_results.extend(results)

    elapsed_total = time.time() - t0

    csv_path = os.path.join(args.out_dir, "batch_report.csv")
    save_csv_report(all_results, csv_path)
    print_aggregate_report(all_results, elapsed_total)
    print(f"\n  Output saved to: {args.out_dir}\n")


if __name__ == "__main__":
    main()
