# Per-scan records

These are the results of the evaluation on the 1,800 scans of 3DTeethSeg'22. There is one row per scan; in the label-transfer sweep, there is one row per scan and variant. The scripts in `../experiments/` produce these files; run them as described in `../README.md`. Meshes are not included, because the dataset licence (CC BY-NC-ND 4.0) does not allow derived meshes to be redistributed.

| File | Rows | Content | Script |
|---|---|---|---|
| `per_scan_manifest.csv` | 1,800 | One row per scan, with everything about it: preparation route (automatic, or input mesh cleaned manually), mesh sizes before and after, quality-gate result, round-trip, boundary and interior agreement, agreement with the original labels (all, tooth and boundary vertices; mIoU), mean distance to the original surface, processing time, and flag. Paths are relative to the paired dataset built by `build_dataset_folder.py`. | `build_dataset_folder.py` |
| `final_batch_report.csv` | 1,800 | Pipeline report of the final dataset: sizes, quality gate, round-trip, boundary and interior agreement, time | `build_final_dataset.py` |
| `raw_vs_output_final.csv` | 1,800 | Agreement of each output with the original scan and its labels; distance to the output surface; geometry removed | `raw_reference/raw_vs_output.py`, `build_final_dataset.py` |
| `boundary_distance.csv` | 1,800 | Vertices whose transferred label differs from the original: share, and distance to the original tooth boundary (mm). Boundary ASSD and HD95 (mm). Median edge lengths. | `boundary_distance/boundary_distance.py` |
| `quality_failure_types.csv` | 121 | Which topological check each failing output fails | `quality_failure_types.py` |
| `k_sweep_300_full.csv` | 2,700 | 300 scans × 9 label-transfer variants (nearest vertex; unweighted and weighted voting with K = 3, 5, 7, 9), scored against the original labels | `k_sweep.py` |
| `failure_features.csv` | 114 | Mesh features of the 38 scans whose automatic output collapsed, and of 76 control scans | `failure_analysis/failure_features.py` |
| `triangulation_quality.csv` | 114 | Triangulation statistics of the same scans (sliver triangles, face-area spread) | `failure_analysis/triangulation_quality.py` |
| `collapse_check.csv` | 114 | Surface deviation and face-area ratio after decimation for the same scans | `failure_analysis/collapse_check.py` |
| `blender_edit_effect.csv` | 61 | Size of the input meshes before and after manual cleaning | `blender_treated/blender_edit_effect.py` |
| `realigned_report.csv` | 59 | Pipeline report of the scans whose input mesh was cleaned manually, after rigid registration to the original scan | `blender_treated/realign_icp.py` |
| `reproducibility_check.csv` | 52 | Second run of 48 random automatic scans (4 per partition and jaw) and 4 failing scans: new and saved measures, and whether the mesh and label files are identical | `reproducibility_check.py` |
| `time_sequential.csv` | 9 | Sequential processing time of nine of these scans | `blender_treated/time_sequential.py` |

The list of scans whose input mesh was cleaned manually is in `../experiments/raw_reference/results/blender_edited_scans.csv`. It has 59 scans. `blender_edit_effect.csv` has 61 rows because it also covers two scans that were edited but are counted as automatic.
