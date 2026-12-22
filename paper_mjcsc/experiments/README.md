# Analysis scripts of the MJCSC manuscript

Inputs: raw 3DTeethSeg'22 scans (`all_parts_data_from_web/`), the output meshes and per-scan report of
the automatic run (`output_all_parts/`), and the Blender-edited meshes of 59 scans
(`output_all_parts/dentalARCS_data/new_data_to_refine/`).

| Step | Script | Result |
|---|---|---|
| K sweep (300 scans) | `k_sweep.py`, `analyze_k_sweep.py` | `results/k_sweep_summary.md`, Fig. 8 |
| Failure analysis of the 38 failing scans | `failure_analysis/*.py` | `failure_analysis/results/`, Fig. 9 |
| Effect of the Blender edits on the geometry | `blender_treated/blender_edit_effect.py` | `blender_treated/results/blender_edit_effect.csv` |
| **Re-run of the 59 edited scans with ICP registration** | `blender_treated/realign_icp.py` | `blender_treated/realigned/`, `results/realigned_report.csv` |
| Sequential timing of the corrected scans | `blender_treated/time_sequential.py` | `blender_treated/results/time_sequential.csv` |
| Metrics against the original scans | `raw_reference/raw_vs_output.py` | `raw_reference/results/raw_vs_output.csv` (automatic run) |
| Final dataset (1,741 automatic + 59 ICP-aligned) | `build_final_dataset.py` | `results/final_batch_report.csv`, `results/raw_vs_output_final.csv` |
| All numbers of the paper | `final_stats.py`, `compare_auto_vs_blender.py`, `quality_failure_types.py` | `results/final_stats.md`, `results/compare_auto_vs_blender.md` |
| Figures | `../figure_scripts/make_figures.py` | `../figures_updated/` |

ICP registration (`realign_icp.py`): the pipeline returns an edited mesh to the frame of the original scan by an
axis change and centroid matching; deleting gingiva moves the centroid and leaves an offset of 1.58 +/- 0.81 mm.
The script adds a rigid ICP refinement before the labels are transferred; all other steps are the unchanged
released pipeline. The centroid-only results of the first version are kept in
`raw_reference/results/raw_vs_output.csv`.
