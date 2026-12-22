"""Summarise k_sweep results: table per variant, paired tests, figure.

Usage: python analyze_k_sweep.py results/k_sweep_300.csv
Writes results/k_sweep_summary.csv, results/k_sweep_summary.md and
results/fig8_k_sweep.{pdf,png}.
"""
import os, sys
import numpy as np
import pandas as pd
from scipy import stats
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

CSV = sys.argv[1]
OUT = os.path.dirname(os.path.abspath(CSV))
d = pd.read_csv(CSV)
err = d[d.variant == "ERROR"]
d = d[d.variant != "ERROR"].copy()
MEAS = {"rt": "Round-trip agreement", "rt_boundary": "Round-trip agreement at boundaries",
        "miou": "Mean IoU", "agree_1nn": "Published boundary measure"}
ORDER = ["1-NN"] + [f"KNN-unweighted-{k}" for k in (3, 5, 7, 9)] + [f"KNN-weighted-{k}" for k in (3, 5, 7, 9)]
n_scans = d["sample"].nunique()

wide = {m: d.pivot(index="sample", columns="variant", values=m)[ORDER] for m in MEAS}

rows = []
for v in ORDER:
    r = {"variant": v}
    for m in MEAS:
        x = wide[m][v]
        r[f"{m}_mean"], r[f"{m}_sd"], r[f"{m}_median"] = x.mean(), x.std(ddof=1), x.median()
        if v != "1-NN" and m != "agree_1nn":
            diff = (x - wide[m]["1-NN"]).dropna()
            ci = stats.t.interval(0.95, len(diff) - 1, loc=diff.mean(), scale=stats.sem(diff))
            r[f"{m}_diff_vs_1nn"] = diff.mean()
            r[f"{m}_ci_lo"], r[f"{m}_ci_hi"] = ci
            r[f"{m}_p_wilcoxon"] = stats.wilcoxon(diff).pvalue if (diff != 0).any() else 1.0
            r[f"{m}_share_scans_better"] = (diff > 0).mean() * 100
    rows.append(r)
S = pd.DataFrame(rows)
S.to_csv(os.path.join(OUT, "k_sweep_summary.csv"), index=False)

# weighted-7 (pipeline default) against unweighted-7 and weighted-5
pair = []
for a, b in [("KNN-weighted-7", "KNN-unweighted-7"), ("KNN-weighted-7", "KNN-weighted-5"),
             ("KNN-weighted-7", "KNN-weighted-9")]:
    for m in ("rt", "rt_boundary", "miou"):
        diff = (wide[m][a] - wide[m][b]).dropna()
        pair.append(dict(a=a, b=b, measure=m, diff=diff.mean(),
                         p=stats.wilcoxon(diff).pvalue if (diff != 0).any() else 1.0))
P = pd.DataFrame(pair)

with open(os.path.join(OUT, "k_sweep_summary.md"), "w") as fh:
    fh.write(f"# K sweep: {n_scans} scans ({len(err)} errors)\n\n")
    fh.write(f"Jaws: {d.drop_duplicates('sample').jaw.value_counts().to_dict()}\n\n")
    fh.write("| Variant | Round-trip (%) | Boundary round-trip (%) | mIoU (%) | Published boundary measure (%) |\n|---|---|---|---|---|\n")
    for _, r in S.iterrows():
        fh.write(f"| {r.variant} | {r.rt_mean:.2f} ± {r.rt_sd:.2f} | {r.rt_boundary_mean:.2f} ± {r.rt_boundary_sd:.2f} | "
                 f"{r.miou_mean:.2f} ± {r.miou_sd:.2f} | {r.agree_1nn_mean:.2f} ± {r.agree_1nn_sd:.2f} |\n")
    fh.write("\n## Paired difference against 1-NN (percentage points, 95 % CI, Wilcoxon p, % of scans better)\n\n")
    fh.write("| Variant | Round-trip | Boundary round-trip | mIoU |\n|---|---|---|---|\n")
    for _, r in S.iloc[1:].iterrows():
        cell = lambda m: (f"{r[f'{m}_diff_vs_1nn']:+.3f} [{r[f'{m}_ci_lo']:+.3f}, {r[f'{m}_ci_hi']:+.3f}], "
                          f"p={r[f'{m}_p_wilcoxon']:.1e}, {r[f'{m}_share_scans_better']:.0f}%")
        fh.write(f"| {r.variant} | {cell('rt')} | {cell('rt_boundary')} | {cell('miou')} |\n")
    fh.write("\n## Pipeline default (weighted, K = 7) against neighbours\n\n")
    fh.write(P.to_markdown(index=False, floatfmt=".4f") if hasattr(P, "to_markdown") else P.to_string())
    fh.write("\n")

# ---------------- figure (paper style, neutral inks) ----------------
INK, INK2, GRID, SPINE = "#1a1a1a", "#52514e", "#e4e3df", "#8a8984"
plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Liberation Sans", "Arial", "DejaVu Sans"],
                     "font.size": 7.5, "axes.labelsize": 7.5, "xtick.labelsize": 7, "ytick.labelsize": 7,
                     "text.color": INK, "axes.labelcolor": INK, "axes.edgecolor": SPINE, "axes.linewidth": 0.6,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
                     "axes.axisbelow": True, "grid.color": GRID, "grid.linewidth": 0.5,
                     "xtick.color": SPINE, "ytick.color": SPINE, "xtick.labelcolor": INK2,
                     "ytick.labelcolor": INK2, "pdf.fonttype": 42, "savefig.dpi": 600,
                     "savefig.bbox": "tight", "savefig.pad_inches": 0.02})
K = [3, 5, 7, 9]
fig, axes = plt.subplots(1, 4, figsize=(190 / 25.4, 52 / 25.4))
styles = {True: dict(color=INK, ls="-", marker="o", ms=4, lw=1.4, label="Weighted"),
          False: dict(color="#8a8984", ls="--", marker="s", ms=4, lw=1.4, label="Unweighted")}
TITLES = {"rt": "Round-trip", "rt_boundary": "Round-trip at boundaries", "miou": "Mean IoU"}
for ax, m, letter in zip(axes[:3], ("rt", "rt_boundary", "miou"), "abc"):
    ax.axhline(0, color=INK2, lw=0.8)          # 0 = no gain over 1-NN
    for wt in (True, False):
        names = [f"KNN-{'weighted' if wt else 'unweighted'}-{k}" for k in K]
        sub = S.set_index("variant").loc[names]
        y = sub[f"{m}_diff_vs_1nn"].values
        lo, hi = sub[f"{m}_ci_lo"].values, sub[f"{m}_ci_hi"].values
        ax.errorbar(K, y, yerr=[y - lo, hi - y], capsize=2, elinewidth=0.8, **styles[wt])
    ax.set_xticks(K); ax.set_xlabel("Number of neighbours $K$")
    ax.set_ylabel(f"Gain over 1-NN (pp)" if letter == "a" else "")
    ax.set_title(f"({letter}) {TITLES[m]}", loc="left", fontsize=7.5, fontweight="bold")
    ax.set_xlim(2.4, 9.6)
ax = axes[3]
for wt in (True, False):
    names = ["1-NN"] + [f"KNN-{'weighted' if wt else 'unweighted'}-{k}" for k in K]
    ax.plot([1] + K, S.set_index("variant").loc[names, "agree_1nn_mean"].values, **styles[wt])
ax.set_xticks([1] + K); ax.set_xlabel("Number of neighbours $K$")
ax.set_ylabel("Agreement (%)")
ax.set_title("(d) Published boundary measure", loc="left", fontsize=7.5, fontweight="bold")
ax.legend(loc="upper right", frameon=False, fontsize=6.5)
fig.tight_layout(w_pad=1.2)
for ext in ("pdf", "png"):
    fig.savefig(os.path.join(OUT, f"fig8_k_sweep.{ext}"), dpi=300 if ext == "png" else 600)
print(open(os.path.join(OUT, "k_sweep_summary.md")).read())
