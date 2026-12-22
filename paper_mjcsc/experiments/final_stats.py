"""All numbers of the MJCSC manuscript for the final dataset: 1,739 scans prepared
automatically + 61 scans whose automatic output failed and that were corrected in
Blender and prepared again with the same pipeline (dentalARCS_data/batch_report.csv).
Writes results/final_stats.md."""
import os
import numpy as np
import pandas as pd
from scipy import stats

ROOT = "/home/amine-kassimi/Documents/amine/DOC/ultrasound_models_Newch/dental_arcs_preparation"
HERE = os.path.dirname(os.path.abspath(__file__))
new = pd.read_csv(os.path.join(HERE, "results", "final_batch_report.csv"))   # 1,741 automatic + 59 ICP-aligned
auto = pd.read_csv(os.path.join(ROOT, "output_all_parts", "batch_report.csv"))
T = set(pd.read_csv(os.path.join(HERE, "raw_reference", "results", "blender_edited_scans.csv"))["sample"])
raw = pd.read_csv(os.path.join(HERE, "results", "raw_vs_output_final.csv"))
raw_old = pd.read_csv(os.path.join(HERE, "raw_reference", "results", "raw_vs_output.csv"))   # centroid-aligned version of the 59
d = new.copy()
d["orig_v"] = d["sample"].map(auto.set_index("sample").raw_verts)
d["orig_f"] = d["sample"].map(auto.set_index("sample").raw_faces)
d["blender"] = d["sample"].isin(T)
d["part_no"] = d.part.str.replace("data_part_", "").astype(int)
L = []
w = L.append
ms = lambda s: f"{s.mean():.2f} ± {s.std():.2f}"

w(f"# Final dataset: {len(d)} scans ({(~d.blender).sum()} automatic, {d.blender.sum()} corrected in Blender)\n")
w("## Table 2 (sizes; raw = original scans)")
for c in ["orig_v", "orig_f", "final_verts", "final_faces"]:
    w(f"- {c}: mean {d[c].mean():,.0f} ± {d[c].std():,.0f}; min {d[c].min():,}; max {d[c].max():,}")
w(f"- size reduction (mean raw faces / mean output faces): {d.orig_f.mean() / d.final_faces.mean():.1f}x")
w(f"- outputs > 12,500 faces: {(d.final_faces > 12500).sum()}; within ±250 of 12,000: {(abs(d.final_faces - 12000) <= 250).sum()}")

w("\n## Table 2 (outcome by preparation route)")
ok_lab = (d.roundtrip_acc >= 90) & (d.final_faces <= 12500)
qg_ = d.quality_passed.astype(bool)
for lab, m in (("processed", np.ones(len(d), bool)), ("suitable (labels, size, all checks)", ok_lab & qg_),
               ("labels and size preserved, topological check failed", ok_lab & ~qg_), ("flagged (round-trip < 90 % or > 12,500 faces)", ~ok_lab)):
    w(f"- {lab}: automatic {(m & ~d.blender).sum()}, manual {(m & d.blender).sum()}, all {m.sum()} ({m.mean() * 100:.1f}%)")
w(f"- flagged scans that pass the quality gate: {(~ok_lab & qg_).sum()}")
w("\n## Quality gate")
q = d.quality_passed.astype(bool)
w(f"- pass: {q.sum()} ({q.mean() * 100:.1f}%); upper {q[d.jaw == 'upper'].mean() * 100:.1f}%, lower {q[d.jaw == 'lower'].mean() * 100:.1f}%")
g = d.groupby(["part_no", "jaw"]).quality_passed.mean() * 100
w(f"- partition-jaw min {g.min():.1f}% ({g.idxmin()}), max {g.max():.1f}%")

w("\n## Table 3 (label agreement, reference C)")
for c in ["roundtrip_acc", "boundary_acc", "interior_acc"]:
    w(f"- {c}: upper {ms(d[d.jaw == 'upper'][c])}, lower {ms(d[d.jaw == 'lower'][c])}, all {ms(d[c])}; median all {d[c].median():.2f}, "
      f"upper {d[d.jaw == 'upper'][c].median():.2f}, lower {d[d.jaw == 'lower'][c].median():.2f}")
w("\n## Table 4 percentiles (boundary / round-trip)")
for p in (1, 5, 25, 50, 75, 95, 99):
    w(f"- P{p}: {np.percentile(d.boundary_acc, p):.2f} / {np.percentile(d.roundtrip_acc, p):.2f}")
w(f"- Pearson r(rt, boundary) = {stats.pearsonr(d.roundtrip_acc, d.boundary_acc)[0]:.2f}; "
  f"Spearman rho = {stats.spearmanr(d.roundtrip_acc, d.boundary_acc)[0]:.2f}")
for c in ["roundtrip_acc", "boundary_acc"]:
    med = d.groupby(["jaw", "part_no"])[c].median()
    w(f"- partition median range {c}: upper {med['upper'].max() - med['upper'].min():.2f} pp, lower {med['lower'].max() - med['lower'].min():.2f} pp")
lo = d[d.roundtrip_acc < 90]
w(f"- rt < 90 %: {len(lo)} ({lo.jaw.value_counts().to_dict()}); samples: {lo['sample'].tolist()}; their rt: {lo.roundtrip_acc.round(2).tolist()}")
w(f"- boundary exactly 0/50/100: {d.boundary_acc.isin([0, 50, 100]).sum()}")

w("\n## Processing time (1,741 automatic scans; the 59 corrected scans are timed separately)")
da = d[~d.blender]
w(f"- mean {da.time_s.mean():.2f} ± {da.time_s.std():.2f} s, median {da.time_s.median():.1f} s, total {da.time_s.sum() / 3600:.2f} h; "
  f"upper median {da[da.jaw == 'upper'].time_s.median():.1f} s, lower {da[da.jaw == 'lower'].time_s.median():.1f} s")
x = da.raw_faces / 1000                      # mesh actually processed
slow = da.time_s / x > 0.12
sl, ic = np.polyfit(x[~slow], da.time_s[~slow], 1)
r2 = np.corrcoef(x[~slow], da.time_s[~slow])[0, 1] ** 2
w(f"- main group n={(~slow).sum()} ({(~slow).mean() * 100:.1f}%): {sl:.3f} s per 1,000 faces, R2={r2:.2f}; slow group n={slow.sum()} ({slow.mean() * 100:.1f}%)")
w(f"- 10,000 scans at mean time: {10000 * da.time_s.mean() / 3600:.1f} h")
tsq = os.path.join(HERE, "blender_treated", "results", "time_sequential.csv")
if os.path.exists(tsq):
    t_ = pd.read_csv(tsq); w(f"- corrected scans, sequential timing (n={len(t_)}): {t_.seq_time_s.mean():.2f} ± {t_.seq_time_s.std():.2f} s (includes ICP alignment)")

w("\n## The 59 scans edited in Blender: automatic run vs after correction (reference C)")
a = auto[auto["sample"].isin(T)].set_index("sample"); b = new[new["sample"].isin(T)].set_index("sample").loc[a.index]
rows = [("Round-trip (%)", "roundtrip_acc"), ("Boundary (%)", "boundary_acc"), ("Output faces", "final_faces"), ("Time (s)", "time_s")]
for lab, c in rows:
    w(f"- {lab}: automatic {ms(a[c])} (median {a[c].median():.2f}, min {a[c].min():.2f}) -> Blender {ms(b[c])} (median {b[c].median():.2f}, min {b[c].min():.2f})")
w(f"- rt < 90: automatic {(a.roundtrip_acc < 90).sum()} -> Blender {(b.roundtrip_acc < 90).sum()}; faces > 12,500: {(a.final_faces > 12500).sum()} -> {(b.final_faces > 12500).sum()}; "
  f"quality pass: {int(a.quality_passed.sum())} -> {int(b.quality_passed.sum())}; boundary in {{0,50,100}}: {a.boundary_acc.isin([0, 50, 100]).sum()} -> {b.boundary_acc.isin([0, 50, 100]).sum()}")
diff = b.roundtrip_acc - a.roundtrip_acc
w(f"- paired rt gain: mean {diff.mean():.2f} pp, median {diff.median():.2f}; Wilcoxon p = {stats.wilcoxon(diff).pvalue:.1e}")
aa = auto[~auto["sample"].isin(T)]
w(f"- for reference, the 1,741 automatic scans: rt {ms(aa.roundtrip_acc)} (median {aa.roundtrip_acc.median():.2f}), boundary {ms(aa.boundary_acc)}, "
  f"quality pass {aa.quality_passed.mean() * 100:.1f}%, rt<90: {(aa.roundtrip_acc < 90).sum()}, faces>12,500: {(aa.final_faces > 12500).sum()}")

w("\n## Agreement with the original labels (raw reference), automatic vs Blender-corrected")
r = raw.copy(); r["blender"] = r["sample"].isin(T)
for k in ["rt_raw", "rt_raw_teeth", "rt_raw_boundary", "miou_raw", "fwd_agree", "dist_mean", "removed_share", "removed_teeth_share"]:
    w(f"- {k}: all {ms(r[k])} (median {r[k].median():.2f}) | automatic {ms(r[~r.blender][k])} | Blender {ms(r[r.blender][k])} (median {r[r.blender][k].median():.2f})")
w(f"- teeth classes lost: {int(r.n_teeth_lost.sum())} in {(r.n_teeth_lost > 0).sum()} scans; rt_raw < 90: {(r.rt_raw < 90).sum()}")

w("\n## The 59 scans: centroid alignment (first version) vs ICP alignment, against the original scans")
ro = raw_old[raw_old["sample"].isin(T)]; rn = raw[raw["sample"].isin(T)]
for k in ["rt_raw", "rt_raw_teeth", "rt_raw_boundary", "miou_raw", "fwd_agree", "dist_mean", "removed_share", "removed_teeth_share"]:
    w(f"- {k}: centroid {ms(ro[k])} -> ICP {ms(rn[k])}")
bdp = os.path.join(HERE, "boundary_distance", "results", "boundary_distance.csv")
if os.path.exists(bdp):
    b_ = pd.read_csv(bdp)
    w("\n## Boundary errors in millimetres (raw vertices whose transferred label differs from the ground truth)")
    for k in ["wrong_share", "wrong_d_median", "wrong_d_p95", "wrong_d_max", "wrong_within_05", "wrong_within_10", "wrong_within_20", "bnd_assd", "bnd_hd95", "edge_raw_median", "edge_out_median"]:
        w(f"- {k}: mean {b_[k].mean():.3f}, median {b_[k].median():.3f}, P5 {b_[k].quantile(.05):.3f}, P95 {b_[k].quantile(.95):.3f}")
    ok = b_[~b_["sample"].isin(d[(d.roundtrip_acc < 90)]["sample"])]
    w(f"- without the 4 flagged scans (n={len(ok)}): wrong_within_10 mean {ok.wrong_within_10.mean():.2f}, median {ok.wrong_within_10.median():.2f}; "
      f"wrong_d_p95 median {ok.wrong_d_p95.median():.3f}; bnd_assd mean {ok.bnd_assd.mean():.3f}; bnd_hd95 mean {ok.bnd_hd95.mean():.3f}; teeth_lost {int(ok.teeth_lost.sum())}")
out = os.path.join(HERE, "results", "final_stats.md")
open(out, "w").write("\n".join(L) + "\n")
print("\n".join(L))
