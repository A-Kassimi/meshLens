# Evaluation scripts

These scripts evaluate the preparation pipeline of this repository (`dental_prep/`) on the 3DTeethSeg'22 dataset. They measure:

- label agreement;
- topological quality;
- the sensitivity of the label-transfer rule;
- the failure cases;
- processing time.

The per-scan records of the evaluation (one row per scan) are in [`per_scan_records/`](per_scan_records/README.md). Each script writes its output to the `results/` folder next to it. These folders are empty in the repository, and their contents are not tracked.

## 1. Requirements

Python 3.10 or later, from the repository root:

```bash
pip install -r requirements.txt
pip install pandas matplotlib
```

All scripts import the pipeline from the repository root, so run them from inside this repository.

## 2. Data

Download 3DTeethSeg'22 (https://github.com/abenhamadou/3DTeethSeg_MICCAI_Challenges, licence CC BY-NC-ND 4.0). Place it in a data folder with this layout:

```
<DENTAL_DATA_ROOT>/
└── all_parts_data_from_web/data_part_{1..6}/{upper,lower}/<ID>/<ID>_<jaw>.obj  (+ .json labels)
```

Point the scripts to it with an environment variable:

```bash
export DENTAL_DATA_ROOT=/path/to/data
export PAIRED_DATASET_ROOT=/path/to/paired_dataset   # written by build_dataset_folder.py (step 6)
```

## 3. Run

**Step 1. Prepare all scans with the pipeline.** This writes the output meshes and `batch_report.csv`:

```bash
python -m dental_prep.scripts.batch_prepare_all_parts --raw-dir $DENTAL_DATA_ROOT/all_parts_data_from_web --out-dir $DENTAL_DATA_ROOT/output_all_parts
```

**Optional: reproducibility check.** This runs a random sample again and compares the files with the saved ones:

```bash
python analysis/experiments/reproducibility_check.py /tmp/repro 4
```

**Step 2. Agreement with the original scans and labels:**

```bash
python analysis/experiments/raw_reference/raw_vs_output.py analysis/experiments/raw_reference/results/raw_vs_output.csv 8
python analysis/experiments/raw_reference/summarise.py analysis/experiments/raw_reference/results/raw_vs_output.csv
```

**Step 3. Sensitivity of the label-transfer rule and of K** (300 stratified scans):

```bash
python analysis/experiments/k_sweep.py --n 300 --workers 8 --out k_sweep_300.csv
python analysis/experiments/analyze_k_sweep.py analysis/experiments/results/k_sweep_300.csv
```

**Step 4. Analysis of the scans whose output collapsed:**

```bash
python analysis/experiments/failure_analysis/failure_features.py analysis/experiments/failure_analysis/results/failure_features.csv 3
python analysis/experiments/failure_analysis/triangulation_quality.py analysis/experiments/failure_analysis/results/failure_features.csv analysis/experiments/failure_analysis/results/triangulation_quality.csv
python analysis/experiments/failure_analysis/collapse_check.py analysis/experiments/failure_analysis/results/failure_features.csv analysis/experiments/failure_analysis/results/collapse_check.csv
python analysis/experiments/failure_analysis/threshold_validation.py
```

To compare decimation settings on given scans, run `remedy_probe.py <scan> [<scan> ...]`.

**Step 5. Scans whose input mesh was cleaned manually.** This step needs the cleaned input meshes, placed in `<DENTAL_DATA_ROOT>/output_all_parts/dentalARCS_data/new_data_to_refine/`. They are not distributed, because the dataset licence does not allow derived meshes to be shared. The list of these scans is `experiments/raw_reference/results/blender_edited_scans.csv`.

```bash
python analysis/experiments/blender_treated/realign_icp.py 4
python analysis/experiments/blender_treated/blender_edit_effect.py analysis/experiments/blender_treated/results/blender_edit_effect.csv 4
python analysis/experiments/blender_treated/time_sequential.py
```

**Step 6. Final dataset and summary statistics:**

```bash
python analysis/experiments/build_final_dataset.py
python analysis/experiments/quality_failure_types.py
python analysis/experiments/compare_auto_vs_blender.py
python analysis/experiments/final_stats.py          # writes results/final_stats.md
python analysis/experiments/build_dataset_folder.py # writes the paired dataset to $PAIRED_DATASET_ROOT
python analysis/experiments/boundary_distance/boundary_distance.py analysis/experiments/boundary_distance/results/boundary_distance.csv 8
python analysis/experiments/final_stats.py          # again, to add the boundary distances
python analysis/experiments/make_checksums.py
```

**Step 7. Figures:**

```bash
python analysis/figure_scripts/make_figures.py
```

The last numeric argument of a command is the number of worker processes.
