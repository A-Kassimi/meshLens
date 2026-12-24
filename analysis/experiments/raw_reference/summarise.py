"""Summarise raw_vs_output.csv over all 1,800 outputs, by jaw.
Usage: python summarise.py results/raw_vs_output.csv  -> results/raw_vs_output_all1800.md"""
import os, sys
import numpy as np
import pandas as pd

src = sys.argv[1]
d = pd.read_csv(src)
if "error" in d:
    d = d[d.error.isna()]

M = [("rt_raw", "Round-trip vs raw, all vertices (%)"),
     ("rt_raw_teeth", "Round-trip vs raw, tooth vertices (%)"),
     ("rt_raw_gingiva", "Round-trip vs raw, gingiva vertices (%)"),
     ("rt_raw_boundary", "Round-trip vs raw, ground-truth boundary (%)"),
     ("miou_raw", "Mean IoU vs raw (%)"),
     ("fwd_agree", "Output label = nearest raw label (%)"),
     ("dist_mean", "Mean distance raw -> output surface (mm)"),
     ("dist_p95", "P95 distance raw -> output surface (mm)"),
     ("removed_share", "Raw vertices > 1 mm from output (%)"),
     ("removed_teeth_share", "Raw tooth vertices > 1 mm (%)"),
     ("removed_gingiva_share", "Raw gingiva vertices > 1 mm (%)")]
G = [("Upper", d[d.jaw == "upper"]), ("Lower", d[d.jaw == "lower"]), ("All", d)]
lines = [f"# Outputs vs original (raw) scans: all {len(d)} scans", "",
         "| Measure | " + " | ".join(f"{g} (n={len(x)})" for g, x in G) + " |", "|---|---|---|---|"]
for k, label in M:
    lines.append(f"| {label} | " + " | ".join(
        f"{x[k].mean():.2f} ± {x[k].std():.2f} (median {x[k].median():.2f})" for _, x in G) + " |")
lines += ["",
          f"- scans with round-trip vs raw < 90 %: {(d.rt_raw < 90).sum()} "
          f"(upper {((d.rt_raw < 90) & (d.jaw == 'upper')).sum()}, lower {((d.rt_raw < 90) & (d.jaw == 'lower')).sum()})",
          f"- scans that lost >= 1 tooth class: {(d.n_teeth_lost > 0).sum()} (classes lost: {int(d.n_teeth_lost.sum())})",
          f"- scans with > 5 % of raw tooth vertices farther than 1 mm: {(d.removed_teeth_share > 5).sum()}",
          "- round-trip vs raw percentiles P1/P5/P25/P50/P75/P95/P99: " +
          "/".join(f"{np.percentile(d.rt_raw, q):.2f}" for q in (1, 5, 25, 50, 75, 95, 99))]
out = os.path.join(os.path.dirname(os.path.abspath(src)), "raw_vs_output_all1800.md")
open(out, "w").write("\n".join(lines) + "\n")
print("\n".join(lines))
