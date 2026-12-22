"""Group comparison: the 59 scans corrected in Blender (after correction) vs the 1,741
scans prepared automatically (final dataset). Mann-Whitney U tests; Fisher's exact test
for the quality gate. Writes results/compare_auto_vs_blender.md."""
import os
import pandas as pd
from scipy import stats

ROOT = "/home/amine-kassimi/Documents/amine/DOC/ultrasound_models_Newch/dental_arcs_preparation"
HERE = os.path.dirname(os.path.abspath(__file__))
new = pd.read_csv(os.path.join(HERE, "results", "final_batch_report.csv"))
raw = pd.read_csv(os.path.join(HERE, "results", "raw_vs_output_final.csv"))
T = set(pd.read_csv(os.path.join(HERE, "raw_reference", "results", "blender_edited_scans.csv"))["sample"])
d = new.merge(raw[["sample", "rt_raw", "rt_raw_teeth", "rt_raw_boundary", "miou_raw", "dist_mean", "removed_share"]], on="sample")
d["blender"] = d["sample"].isin(T)
b, a = d[d.blender], d[~d.blender]
rows = [("Round-trip (ref. C, %)", "roundtrip_acc"), ("Boundary agreement (ref. C, %)", "boundary_acc"),
        ("Output faces", "final_faces"), ("Processing time (s)", "time_s"),
        ("Round-trip vs original (%)", "rt_raw"), ("Round-trip vs original, teeth (%)", "rt_raw_teeth"),
        ("Round-trip vs original, GT boundary (%)", "rt_raw_boundary"), ("mIoU vs original (%)", "miou_raw"),
        ("Distance original -> output (mm)", "dist_mean"), ("Original vertices > 1 mm (%)", "removed_share")]
L = [f"# Corrected in Blender (n={len(b)}) vs automatic (n={len(a)})\n",
     "| Measure | Blender | Automatic | Difference | Mann-Whitney p |", "|---|---|---|---|---|"]
for lab, c in rows:
    L.append(f"| {lab} | {b[c].mean():.2f} ± {b[c].std():.2f} | {a[c].mean():.2f} ± {a[c].std():.2f} | "
             f"{b[c].mean() - a[c].mean():+.2f} | {stats.mannwhitneyu(b[c], a[c]).pvalue:.1e} |")
q = pd.crosstab(d.blender, d.quality_passed.astype(bool))
L.append(f"\nQuality gate: Blender {q.loc[True, True]}/{len(b)}, automatic {q.loc[False, True]}/{len(a)}, Fisher p = {stats.fisher_exact(q)[1]:.2f}")
L.append(f"Jaws: Blender {b.jaw.value_counts().to_dict()}, automatic {a.jaw.value_counts().to_dict()}")
L.append("\nManual editing time (authors' estimate): 7-20 min per scan; automatic: "
         f"{a.time_s.mean():.2f} s per scan -> {420 / a.time_s.mean():.0f}-{1200 / a.time_s.mean():.0f} times faster; "
         f"59 scans manually: {59 * 7 / 60:.2f}-{59 * 20 / 60:.2f} h; 1,741 automatic: {a.time_s.sum() / 3600:.2f} h; "
         f"1,800 manually: {1800 * 7 / 60:.0f}-{1800 * 20 / 60:.0f} h")
open(os.path.join(HERE, "results", "compare_auto_vs_blender.md"), "w").write("\n".join(L) + "\n")
print("\n".join(L))
