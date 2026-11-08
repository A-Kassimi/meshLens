"""
prepare_dataset.py
==================
Process a **single** dental scan through the full pipeline:

    1. Load raw .obj mesh + .json vertex labels
    2. Repair mesh (non-manifold, degenerate faces, disconnected parts)
    3. Remove outlier vertices (DBSCAN)
    4. Simplify to a fixed face count (quadric decimation)
    5. Transfer labels via K-NN weighted majority voting
    6. Quality check on final mesh
    7. Save the result
"""

import argparse
import os

from dental_prep.config import (
    TARGET_FACES, KNN_K, EPS_RATIO, DBSCAN_MIN_SAMPLES,
    LABELS_JSON_KEY, OUTPUT_LABELS_KEY,
)
from dental_prep.mesh_utils import (
    load_mesh_and_labels, repair_mesh, check_mesh_quality,
    remove_outliers, simplify_mesh,
    transfer_labels_knn, save_mesh_and_labels,
)


def prepare_single(obj_path, json_path, out_dir,
                    target_faces=TARGET_FACES, knn_k=KNN_K):
    """Run the full preparation pipeline on one scan."""

    sample_name = os.path.splitext(os.path.basename(obj_path))[0]
    print(f"\n{'='*60}")
    print(f"  Processing: {sample_name}")
    print(f"{'='*60}")

    # 1. Load
    mesh, labels = load_mesh_and_labels(obj_path, json_path, LABELS_JSON_KEY)
    print(f"  Raw mesh: {len(mesh.vertices):,} vertices, "
          f"{len(mesh.faces):,} faces")

    # 2. Repair mesh
    print(f"\n  Step 2: Mesh repair")
    check_mesh_quality(mesh, label="BEFORE repair")
    repaired_mesh, repaired_labels = repair_mesh(mesh, labels)

    # 3. Outlier removal
    print(f"\n  Step 3: Outlier removal")
    clean_mesh, clean_labels = remove_outliers(
        repaired_mesh, repaired_labels,
        eps_ratio=EPS_RATIO, min_samples=DBSCAN_MIN_SAMPLES
    )

    # 4. Simplification
    print(f"\n  Step 4: Decimation")
    simp_mesh = simplify_mesh(clean_mesh, target_faces)

    # 5. Label transfer (before post-repair so we use the clean mesh as reference)
    print(f"\n  Step 5: Label transfer (K={knn_k})")
    simp_labels = transfer_labels_knn(clean_mesh, simp_mesh, clean_labels, k=knn_k)
    assert len(simp_labels) == len(simp_mesh.vertices)

    # 6. Post-decimation repair (decimation can re-introduce defects)
    print(f"\n  Step 6: Post-decimation repair")
    simp_mesh, simp_labels = repair_mesh(simp_mesh, simp_labels)

    # 7. Final quality check
    print(f"\n  Step 7: Final quality check")
    quality = check_mesh_quality(simp_mesh, label="AFTER full pipeline")

    if not quality["passed"]:
        print("  [WARN] Final mesh still has quality issues — review above.")

    # 8. Save
    out_obj = os.path.join(out_dir, f"{sample_name}.obj")
    out_json = os.path.join(out_dir, f"{sample_name}.json")
    save_mesh_and_labels(simp_mesh, simp_labels, out_obj, out_json,
                         labels_key=OUTPUT_LABELS_KEY)

    print(f"  Final: {len(simp_mesh.vertices):,} vertices, "
          f"{len(simp_mesh.faces):,} faces\n")

    return simp_mesh, simp_labels


def main():
    parser = argparse.ArgumentParser(
        description="Prepare a single dental arc scan for training."
    )
    parser.add_argument("--obj", required=True, help="Path to raw .obj mesh")
    parser.add_argument("--json", required=True, help="Path to labels .json")
    parser.add_argument("--out-dir", required=True, help="Output directory")
    parser.add_argument("--target-faces", type=int, default=TARGET_FACES)
    parser.add_argument("--knn-k", type=int, default=KNN_K)
    args = parser.parse_args()

    prepare_single(args.obj, args.json, args.out_dir,
                   args.target_faces, args.knn_k)


if __name__ == "__main__":
    main()
