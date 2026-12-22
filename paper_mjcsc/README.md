# Analysis scripts and per-scan records of the MJCSC article

*An Automated and Auditable Pipeline for Preparing Intraoral Scans for Deep-Learning Tooth Segmentation*

This folder holds everything behind the numbers, tables and figures of the article, apart from the meshes themselves. The pipeline code is in the repository root (`dental_prep/`, `run.py`).

The 3DTeethSeg'22 licence (CC BY-NC-ND 4.0) does not allow derived meshes to be redistributed. The simplified meshes and the 59 meshes edited in Blender are therefore not included. The simplified meshes of the 1,741 automatic scans can be regenerated from the original scans with the released pipeline. The edited meshes can be made available to the editorial office for verification on request.

## Per-scan records

| File | Content |
|---|---|
| `per_scan_manifest.csv` | One row per scan (1,800): preparation route (automatic or manual correction), mesh sizes, quality-gate result, round-trip, boundary and interior agreement, agreement with the original labels, distance to the original surface, processing time, flag |
| `experiments/results/final_batch_report.csv` | Pipeline report of the final dataset (Eqs. 4–5, quality gate, time) |
| `experiments/results/raw_vs_output_final.csv` | Agreement of every output with the original scan and its ground-truth labels (Table 6) |
| `experiments/results/quality_failure_types.csv` | Which topological check each failing mesh fails |
| `experiments/raw_reference/results/blender_edited_scans.csv` | The 59 manually corrected scans and why each was selected |
| `experiments/boundary_distance/results/boundary_distance.csv` | Distance of the changed labels to the ground-truth tooth boundary, and boundary ASSD/HD95 (mm) |
| `experiments/results/k_sweep_300_full.csv` | Sensitivity analysis of the transfer rule and of K on 300 scans (Fig. 8) |
| `experiments/failure_analysis/results/` | Features, triangulation quality, decimation collapse and threshold validation of the failing scans (Fig. 9) |
| `experiments/blender_treated/results/` | ICP registration, edit effect and sequential timing of the corrected scans |

## From script to result

| Result in the article | Script |
|---|---|
| Table 2 (outcome by preparation route), Table 4, Table 5, quality gate, processing time | `experiments/final_stats.py` → `experiments/results/final_stats.md` |
| Table 6 (agreement with the original labels) | `experiments/raw_reference/raw_vs_output.py` |
| Boundary errors in millimetres | `experiments/boundary_distance/boundary_distance.py` |
| Fig. 8 (rule and K) | `experiments/k_sweep.py`, `experiments/analyze_k_sweep.py` |
| Failure analysis, Fig. 9 | `experiments/failure_analysis/*.py` |
| Manual correction, ICP registration, Table 7 | `experiments/blender_treated/*.py`, `experiments/compare_auto_vs_blender.py` |
| Final dataset assembly | `experiments/build_final_dataset.py` |
| Figures 3–11 | `figure_scripts/make_figures.py` |

## Running the scripts

The scripts were run with Python 3.12, trimesh 4.12, fast-simplification, NumPy, SciPy, pandas and scikit-learn (versions in the repository's `requirements.txt`). The paths to the original dataset and to the pipeline outputs are set as constants (`ROOT`, `RAW`, `OUT`, `DATA`) at the top of each script; set them to your local copy of 3DTeethSeg'22 before running.
