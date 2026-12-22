"""
make_figures.py -- publication figures for the MJCSC manuscript.

Final dataset: per-scan report of the run in which the 61 scans whose automatic
output failed were corrected manually in Blender and processed again with the same
pipeline (dentalARCS_data/batch_report.csv). Raw sizes are those of the original
scans; Fig. 7 uses the size of the mesh actually processed.

Rebuilds every figure from the per-scan batch report (the CSV that
reproduces all numbers in the paper) and from the raw / processed meshes.

    python3 make_figures.py            # all figures
    python3 make_figures.py fig2       # one figure

Output: ../source/figures/figN_*.pdf (vector; mesh renders are rasterised
inside the PDF at 600 dpi) plus a PNG preview of each.

Style: Elsevier column widths (90 / 140 / 190 mm), Liberation Sans
(Arial-metric), 7-8 pt text, no in-figure titles (captions carry them),
panel letters (a), (b), (c), recessive grid. Upper jaw = blue, lower
jaw = orange throughout (validated colour pair, CVD dE 24.7).
"""

import json
import os
import sys

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

# ── Paths ────────────────────────────────────────────────────────────────
DATA_ROOT = ("/home/amine-kassimi/Documents/amine/DOC/ultrasound_models_Newch/"
             "dental_arcs_preparation")
CSV_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "experiments", "results", "final_batch_report.csv")   # 1,741 automatic + 59 ICP-aligned
AUTO_CSV = os.path.join(DATA_ROOT, "output_all_parts", "batch_report.csv")   # automatic run (before Blender)
TREATED_CSV = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "experiments",
                           "raw_reference", "results", "blender_edited_scans.csv")
RAW_DIR = os.path.join(DATA_ROOT, "all_parts_data_from_web")
OUT_DIR = os.path.join(DATA_ROOT, "output_all_parts")
FIG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "figures_updated")
_OLD_FIG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                       "..", "source", "figures")

# ── Style ────────────────────────────────────────────────────────────────
MM = 1 / 25.4
W1, W15, W2 = 90 * MM, 140 * MM, 190 * MM          # Elsevier widths

INK = "#1a1a1a"          # primary text
INK2 = "#52514e"         # secondary text
GRID = "#e4e3df"
SPINE = "#8a8984"
UPPER = "#2a78d6"        # categorical slot 1
LOWER = "#eb6834"        # categorical slot 2
RAW_GRAY = "#b9b6b0"     # raw (pre-processing) distributions
OUTPUT = "#4a3aa7"       # processed output (violet slot, not a jaw colour)
JAW_COL = {"upper": UPPER, "lower": LOWER}
JAW_NAME = {"upper": "Upper jaw", "lower": "Lower jaw"}

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Liberation Sans", "Arial", "DejaVu Sans"],
    "font.size": 7.5,
    "axes.labelsize": 7.5,
    "axes.titlesize": 7.5,
    "xtick.labelsize": 7,
    "ytick.labelsize": 7,
    "legend.fontsize": 7,
    "text.color": INK,
    "axes.labelcolor": INK,
    "axes.edgecolor": SPINE,
    "axes.linewidth": 0.6,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "axes.axisbelow": True,
    "grid.color": GRID,
    "grid.linewidth": 0.5,
    "xtick.color": SPINE,
    "ytick.color": SPINE,
    "xtick.labelcolor": INK2,
    "ytick.labelcolor": INK2,
    "xtick.major.width": 0.6,
    "ytick.major.width": 0.6,
    "xtick.major.size": 2.5,
    "ytick.major.size": 2.5,
    "legend.frameon": False,
    "legend.handlelength": 1.4,
    "pdf.fonttype": 42,
    "ps.fonttype": 42,
    "savefig.dpi": 600,
    "savefig.bbox": "tight",
    "savefig.pad_inches": 0.02,
    "figure.dpi": 150,
})


def panel_label(ax, letter, x=-0.16, y=1.04):
    ax.text(x, y, f"({letter})", transform=ax.transAxes, fontsize=8,
            fontweight="bold", va="bottom", ha="left", color=INK)


def save(fig, name):
    os.makedirs(FIG_DIR, exist_ok=True)
    fig.savefig(os.path.join(FIG_DIR, f"{name}.pdf"))
    fig.savefig(os.path.join(FIG_DIR, f"{name}.png"), dpi=300)
    plt.close(fig)
    print("  saved", name)


def load():
    d = pd.read_csv(CSV_PATH)
    d = d[d.status == "OK"].copy()
    auto = pd.read_csv(AUTO_CSV).set_index("sample")
    d["in_faces"] = d.raw_faces                                   # mesh actually processed
    d["raw_verts"] = d["sample"].map(auto.raw_verts)              # original scan sizes
    d["raw_faces"] = d["sample"].map(auto.raw_faces)
    d["blender"] = d["sample"].isin(pd.read_csv(TREATED_CSV)["sample"])
    d["part_no"] = d.part.str.replace("data_part_", "").astype(int)
    return d


# ═════════════════════════════════════════════════════════════════════════
# Fig. 1 -- pipeline diagram
# ═════════════════════════════════════════════════════════════════════════
def fig1_pipeline(_d=None):
    fig = plt.figure(figsize=(W2, 52 * MM))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 190)
    ax.set_ylim(0, 52)
    ax.axis("off")
    ax.grid(False)

    boxes = [
        ("in", "Raw scan", "mesh (.obj)\nvertex labels\n(.json, FDI)"),
        ("1", "Topological\nrepair", "degenerate and\nduplicate faces,\nnon-manifold\nedges, winding"),
        ("2", "Component\nfiltering", "keep the largest\nconnected\ncomponent"),
        ("3", "Outlier\nremoval", "DBSCAN\n$\\varepsilon = 0.02\\,d_{\\mathrm{bbox}}$\n$N_{\\min} = 30$"),
        ("4", "Quadric\ndecimation", "QEM to a\nfixed target of\n12,000 faces"),
        ("5", "Label\ntransfer", "$K$-NN inverse-\ndistance voting\n$K = 7$"),
        ("6", "Repair and\nquality gate", "stages 1\u20132\nrepeated; four\ninvariants checked"),
        ("out", "Standardised\nmesh", "12,000 faces\nverified labels\nQC report"),
    ]
    n = len(boxes)
    gap = 2.8
    bw = (186 - gap * (n - 1)) / n
    x0, y0, bh = 2, 14, 30
    for i, (tag, name, detail) in enumerate(boxes):
        x = x0 + i * (bw + gap)
        io = tag in ("in", "out")
        ax.add_patch(FancyBboxPatch(
            (x, y0), bw, bh, boxstyle="round,pad=0,rounding_size=1.6",
            fc="#f1f0ed" if io else "white", ec=SPINE if io else UPPER,
            lw=0.7 if io else 0.9))
        if not io:
            ax.add_patch(plt.Circle((x + bw / 2, y0 + bh), 3.1, fc=UPPER,
                                    ec="white", lw=0.8, zorder=3))
            ax.text(x + bw / 2, y0 + bh, tag, ha="center", va="center",
                    fontsize=7, color="white", fontweight="bold", zorder=4)
        ax.text(x + bw / 2, y0 + bh - 7.2, name, ha="center", va="center",
                fontsize=7.3, fontweight="bold", color=INK, linespacing=1.05)
        ax.text(x + bw / 2, y0 + bh - 13.2, detail, ha="center", va="top",
                fontsize=5.7, color=INK2, linespacing=1.2)
        if i < n - 1:
            ax.add_patch(FancyArrowPatch(
                (x + bw + 0.4, y0 + bh / 2), (x + bw + gap - 0.4, y0 + bh / 2),
                arrowstyle="-|>", mutation_scale=7, lw=0.8, color=SPINE))

    # bracket: labels kept in sync over stages 1-6
    xa = x0 + 1 * (bw + gap)
    xb = x0 + 6 * (bw + gap) + bw
    ax.plot([xa, xa, xb, xb], [10.5, 8.5, 8.5, 10.5], color=INK2, lw=0.6)
    ax.text((xa + xb) / 2, 5.6,
            "Per-vertex label array re-indexed together with the mesh at "
            "every step  •  one fixed configuration for all scans",
            ha="center", va="center", fontsize=6.3, color=INK2)
    save(fig, "fig1_pipeline")


# ═════════════════════════════════════════════════════════════════════════
# Fig. 2 -- mesh renders before / after
# ═════════════════════════════════════════════════════════════════════════
SAMPLES = [  # (part, jaw, sample)
    ("data_part_4", "upper", "01J9AXDD_upper"),
    ("data_part_6", "upper", "DG27PDD4_upper"),
    ("data_part_1", "lower", "OGQI7QQX_lower"),
    ("data_part_2", "lower", "F92OKIOI_lower"),
]
# Tooth colours: hue by tooth number (1..8, FDI), patient-left quadrants
# (2, 3) lighter so that neighbouring teeth across the midline differ.
_TOOTH_HUES = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100",
               "#e87ba4", "#008300", "#4a3aa7", "#e34948"]
GINGIVA = np.array([0.86, 0.83, 0.80])


def _hex(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)])


def label_rgb(labels):
    out = np.tile(GINGIVA, (len(labels), 1))
    for lab in np.unique(labels):
        if lab == 0:
            continue
        q, t = divmod(int(lab), 10)
        if not 1 <= t <= 8:
            continue
        c = _hex(_TOOTH_HUES[t - 1])
        if q in (2, 3):
            c = c + (1 - c) * 0.42
        out[labels == lab] = c
    return out


def read_obj(path):
    v, f = [], []
    with open(path) as fh:
        for line in fh:
            if line.startswith("v "):
                v.append(line.split()[1:4])
            elif line.startswith("f "):
                f.append([int(p.split("/")[0]) - 1 for p in line.split()[1:4]])
    return np.asarray(v, float), np.asarray(f, int)


def view_frame(v, labels):
    """Occlusal view: plane through the tooth centroids; no mirroring."""
    teeth = [t for t in np.unique(labels) if t != 0]
    cents = np.array([v[labels == t].mean(0) for t in teeth])
    c = cents.mean(0)
    _, _, vt = np.linalg.svd(cents - c, full_matrices=False)
    e3 = vt[2]
    if ((v[labels != 0] - c) @ e3).mean() < ((v[labels == 0] - c) @ e3).mean():
        e3 = -e3                                          # crowns towards viewer
    inc = np.isin(labels % 10, (1, 2)) & (labels != 0)
    front = (v[inc].mean(0) if inc.any() else cents[np.argmax(
        np.linalg.norm(cents - c, axis=1))]) - c
    e2 = front - (front @ e3) * e3                        # incisors at the top
    e2 /= np.linalg.norm(e2)
    e1 = np.cross(e2, e3)
    tilt = np.deg2rad(22)                                 # slight tilt for depth
    e2t = np.cos(tilt) * e2 + np.sin(tilt) * e3
    e3t = -np.sin(tilt) * e2 + np.cos(tilt) * e3
    return v[labels != 0].mean(0), np.stack([e1, e2t, e3t])


def render(ax, v, f, labels, frame, scale):
    c, R = frame
    p = (v - c) @ R.T
    tri = p[f]
    nrm = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    nrm /= np.linalg.norm(nrm, axis=1, keepdims=True) + 1e-12
    light = np.array([-0.35, 0.45, 0.82])
    light /= np.linalg.norm(light)
    shade = 0.30 + 0.70 * np.abs(nrm @ light)             # two-sided Lambert
    face_lab = labels[f[:, 0]]
    rgb = np.clip(label_rgb(face_lab) * shade[:, None], 0, 1)
    order = np.argsort(tri[:, :, 2].mean(1))              # painter's algorithm
    pc = PolyCollection(tri[order][:, :, :2], facecolors=rgb[order],
                        edgecolors="none", antialiaseds=False, rasterized=True)
    ax.add_collection(pc)
    ax.set_xlim(-scale, scale)
    ax.set_ylim(-scale * 0.80, scale * 0.80)
    ax.set_aspect("equal")
    ax.axis("off")


def fig2_before_after(d):
    rows = d.set_index("sample")
    fig, axes = plt.subplots(2, 4, figsize=(W2, 92 * MM),
                             gridspec_kw=dict(wspace=0.02, hspace=0.10))
    for j, (part, jaw, sample) in enumerate(SAMPLES):
        stem = sample.replace(f"_{jaw}", "")
        rv, rf = read_obj(os.path.join(RAW_DIR, part, jaw, stem, f"{sample}.obj"))
        with open(os.path.join(RAW_DIR, part, jaw, stem, f"{sample}.json")) as fh:
            rl = np.asarray(json.load(fh)["labels"], int)
        ov, of = read_obj(os.path.join(OUT_DIR, part, jaw, f"{sample}.obj"))
        with open(os.path.join(OUT_DIR, part, jaw, f"{sample}.json")) as fh:
            ol = np.asarray(json.load(fh)["vertex_labels"], int)
        frame = view_frame(rv, rl)
        p = (rv - frame[0]) @ frame[1].T
        scale = np.abs(p[:, :2]).max() * 1.02
        render(axes[0, j], rv, rf, rl, frame, scale)
        render(axes[1, j], ov, of, ol, frame, scale)
        r = rows.loc[sample]
        axes[0, j].set_title(f"{JAW_NAME[jaw]}, scan {stem}", fontsize=7,
                             color=INK, pad=2)
        axes[0, j].text(0.5, -0.02, f"{len(rf):,} faces",
                        transform=axes[0, j].transAxes, ha="center", va="top",
                        fontsize=6.3, color=INK2)
        axes[1, j].text(0.5, -0.02,
                        f"{len(of):,} faces\n"
                        f"boundary {r.boundary_acc:.1f}%, "
                        f"round-trip {r.roundtrip_acc:.1f}%",
                        transform=axes[1, j].transAxes, ha="center", va="top",
                        fontsize=6.3, color=INK2, linespacing=1.25)
    for i, txt in enumerate(["(a) Raw scan", "(b) Pipeline output"]):
        axes[i, 0].text(-0.03, 0.5, txt, transform=axes[i, 0].transAxes,
                        rotation=90, fontsize=7.5, fontweight="bold",
                        ha="right", va="center", color=INK)
    save(fig, "fig2_before_after")


# ═════════════════════════════════════════════════════════════════════════
# Fig. 3 -- mesh size normalisation
# ═════════════════════════════════════════════════════════════════════════
def fig3_compression(d):
    fig, axes = plt.subplots(1, 2, figsize=(W15, 50 * MM), sharey=True,
                             gridspec_kw=dict(wspace=0.12))
    for ax, (raw, out, unit), let in zip(
            axes, [("raw_verts", "final_verts", "vertices"),
                   ("raw_faces", "final_faces", "faces")], "ab"):
        lo = min(d[raw].min(), d[out].min()) * 0.9
        hi = max(d[raw].max(), d[out].max()) * 1.1
        bins = np.logspace(np.log10(lo), np.log10(hi), 70)
        ax.hist(d[raw], bins=bins, color=RAW_GRAY, edgecolor="white", lw=0.3)
        ax.hist(d[out], bins=bins, color=OUTPUT, edgecolor="white", lw=0.3)
        ax.set_xscale("log")
        ax.set_xlabel(f"Number of {unit} per scan (log scale)")
        ax.grid(axis="x", visible=False)
        ax.text(d[raw].median() / 1.4, 110, f"Raw scans\nmean {d[raw].mean():,.0f}",
                ha="right", va="bottom", fontsize=6.5, color=INK2)
        peak = np.histogram(d[out], bins=bins)[0].max()
        ax.text(d[out].median() * 1.2, 232,
                f"Output\nmean {d[out].mean():,.0f} ± {d[out].std():,.0f}\n"
                f"tallest bar: {peak:,} scans\n(truncated)",
                ha="left", va="top", fontsize=6.5, color=INK2, linespacing=1.2)
        panel_label(ax, let, x=-0.13 if let == "a" else -0.04)
    axes[0].set_ylabel("Number of scans")
    axes[0].set_ylim(0, 240)
    save(fig, "fig3_compression")


# ═════════════════════════════════════════════════════════════════════════
# Fig. 4 -- quality-gate pass rate
# ═════════════════════════════════════════════════════════════════════════
def fig4_quality(d):
    rate = d.groupby(["part_no", "jaw"]).quality_passed.mean().unstack() * 100
    fig, ax = plt.subplots(figsize=(W1, 55 * MM))
    x = np.arange(len(rate))
    w = 0.38
    for k, jaw in enumerate(["upper", "lower"]):
        xs = x + (k - 0.5) * (w + 0.03)
        ax.bar(xs, rate[jaw], w, color=JAW_COL[jaw], label=JAW_NAME[jaw],
               lw=0)
        for xi, val in zip(xs, rate[jaw]):
            ax.text(xi, val - 3, f"{val:.1f}", ha="center", va="top",
                    fontsize=5.4, color="white", rotation=90)
    overall = d.quality_passed.mean() * 100
    ax.axhline(overall, color=INK, lw=0.7, ls=(0, (3, 2)),
               label=f"All scans ({overall:.1f}%)")
    ax.set_xticks(x, [f"Part {i}" for i in rate.index])
    ax.set_ylabel("Scans passing the quality gate (%)")
    ax.set_ylim(0, 112)
    ax.set_yticks(range(0, 101, 20))
    ax.grid(axis="x", visible=False)
    ax.legend(loc="upper left", bbox_to_anchor=(-0.02, 1.1), ncol=3,
              handlelength=1.3, columnspacing=1.0)
    save(fig, "fig4_quality_gate")


# ═════════════════════════════════════════════════════════════════════════
# Fig. 5 -- label-transfer accuracy distributions
# ═════════════════════════════════════════════════════════════════════════
def _jaw_hist(ax, d, col, lo, hi, nb, xlabel):
    bins = np.linspace(lo, hi, nb)
    for jaw in ["upper", "lower"]:
        vals = d.loc[d.jaw == jaw, col].clip(upper=hi)
        ax.hist(vals[vals >= lo], bins=bins, histtype="stepfilled",
                color=JAW_COL[jaw], alpha=0.22, lw=0)
        ax.hist(vals[vals >= lo], bins=bins, histtype="step",
                color=JAW_COL[jaw], lw=1.0, label=JAW_NAME[jaw])
        ax.axvline(d.loc[d.jaw == jaw, col].median(), color=JAW_COL[jaw],
                   lw=0.8, ls=(0, (2, 1.5)))
    below = (d[col] < lo).sum()
    ax.text(0.02, 0.60, f"{below} scans\nbelow {lo:g}%\nnot shown",
            transform=ax.transAxes, ha="left", va="top", fontsize=6.2,
            color=INK2, linespacing=1.15)
    ax.set_xlim(lo, hi)
    ax.set_xlabel(xlabel)
    ax.grid(axis="x", visible=False)


def fig5_accuracy(d):
    fig, axes = plt.subplots(1, 3, figsize=(W2, 52 * MM),
                             gridspec_kw=dict(wspace=0.32))
    _jaw_hist(axes[0], d, "roundtrip_acc", 90, 98, 49,
              "Round-trip agreement (%)")
    _jaw_hist(axes[1], d, "boundary_acc", 80, 100, 51,
              "Boundary agreement (%)")
    axes[0].set_ylabel("Number of scans")
    axes[1].set_ylabel("Number of scans")
    axes[0].legend(loc="upper left", bbox_to_anchor=(0.0, 1.0))

    ax = axes[2]
    for col, name, ls, lx in [("roundtrip_acc", "Round-trip", "-", 95.6),
                              ("boundary_acc", "Boundary", (0, (3, 1.5)), 88.9)]:
        v = np.sort(d[col].values)
        y = np.arange(1, len(v) + 1) / len(v) * 100
        ax.plot(v, y, color=INK, lw=1.1, ls=ls)
        ax.text(lx, 30, name, fontsize=6.6, color=INK, ha="right")
    ax.set_xlim(80, 100)
    ax.set_ylim(0, 101)
    ax.set_xlabel("Agreement (%)")
    ax.set_ylabel("Cumulative share of scans (%)")
    for a, let in zip(axes, "abc"):
        panel_label(a, let, x=-0.22)
    save(fig, "fig5_accuracy")


# ═════════════════════════════════════════════════════════════════════════
# Fig. 6 -- robustness: per scan and per partition
# ═════════════════════════════════════════════════════════════════════════
def fig6_robustness(d):
    fig, axes = plt.subplots(1, 3, figsize=(W2, 54 * MM),
                             gridspec_kw=dict(wspace=0.38,
                                              width_ratios=[1.15, 1, 1]))
    ax = axes[0]
    for jaw in ["upper", "lower"]:
        s = d[d.jaw == jaw]
        ax.scatter(s.roundtrip_acc, s.boundary_acc, s=5, color=JAW_COL[jaw],
                   alpha=0.45, lw=0.25, edgecolors="white",
                   label=JAW_NAME[jaw], rasterized=True)
    ax.set_xlabel("Round-trip agreement (%)")
    ax.set_ylabel("Boundary agreement (%)")
    ax.set_xlim(64, 100)
    ax.set_ylim(-3, 103)
    ax.legend(loc="lower right", markerscale=2, handletextpad=0.2)

    g = d.groupby(["part_no", "jaw"])
    for ax, col, lab, lim in [(axes[1], "roundtrip_acc", "Round-trip agreement (%)", (94.5, 97.5)),
                              (axes[2], "boundary_acc", "Boundary agreement (%)", (86, 94))]:
        m = g[col].median().unstack()
        q1, q3 = g[col].quantile(0.25).unstack(), g[col].quantile(0.75).unstack()
        for k, jaw in enumerate(["upper", "lower"]):
            xs = m.index + (k - 0.5) * 0.28
            err = np.vstack([m[jaw] - q1[jaw], q3[jaw] - m[jaw]])
            ax.errorbar(xs, m[jaw], yerr=err, fmt="o", ms=3.4,
                        color=JAW_COL[jaw], ecolor=JAW_COL[jaw], elinewidth=0.8,
                        capsize=1.6, capthick=0.8, mec="white", mew=0.5,
                        label=JAW_NAME[jaw])
        ax.set_xticks(m.index, [f"P{i}" for i in m.index])
        ax.set_xlabel("Dataset partition")
        ax.set_ylabel(lab)
        ax.set_ylim(*lim)
        ax.grid(axis="x", visible=False)
    axes[1].legend(loc="lower left", handletextpad=0.2, ncol=2,
                   columnspacing=0.8)
    for a, let in zip(axes, "abc"):
        panel_label(a, let, x=-0.24)
    save(fig, "fig6_robustness")


# ═════════════════════════════════════════════════════════════════════════
# Fig. 7 -- processing time
# ═════════════════════════════════════════════════════════════════════════
def fig7_time(d):
    d = d[~d.blender]                       # automatic scans only (corrected scans are timed separately)
    fig, axes = plt.subplots(1, 2, figsize=(W15, 54 * MM),
                             gridspec_kw=dict(wspace=0.3,
                                              width_ratios=[1.5, 1]))
    ax = axes[0]
    for jaw in ["upper", "lower"]:
        s = d[d.jaw == jaw]
        ax.scatter(s.in_faces / 1000, s.time_s, s=5, color=JAW_COL[jaw],
                   alpha=0.45, lw=0.25, edgecolors="white",
                   label=JAW_NAME[jaw], rasterized=True)
    x = d.in_faces / 1000
    slow = d.time_s / x > SLOW_S_PER_KFACE
    slope, icpt = np.polyfit(x[~slow], d.time_s[~slow], 1)
    r2 = np.corrcoef(x[~slow], d.time_s[~slow])[0, 1] ** 2
    xl = np.linspace(max(x.min(), -icpt / slope), x.max(), 50)
    ax.plot(xl, slope * xl + icpt, color=INK, lw=0.9, ls=(0, (3, 2)))
    ax.text(0.03, 0.97,
            f"fit (main group, n = {(~slow).sum():,}): {slope:.3f} s per "
            f"1,000 faces, $R^2$ = {r2:.2f}",
            transform=ax.transAxes, ha="left", va="top", fontsize=6.3,
            color=INK)
    sx, sy = x[slow].median(), d.time_s[slow].median()
    ax.annotate(f"slower group\nn = {slow.sum()} ({slow.mean() * 100:.1f}%)",
                xy=(sx - 10, sy + 4), xytext=(95, 62), fontsize=6.3,
                color=INK2, ha="center",
                arrowprops=dict(arrowstyle="-", color=INK2, lw=0.6))
    ax.set_xlabel("Input mesh size (thousand faces)")
    ax.set_ylabel("Processing time per scan (s)")
    ax.set_xlim(0, None)
    ax.set_ylim(0, None)
    ax.legend(loc="center right", markerscale=2, handletextpad=0.2)

    ax = axes[1]
    data = [d.loc[d.jaw == j, "time_s"] for j in ["upper", "lower"]]
    bp = ax.boxplot(data, widths=0.5, patch_artist=True, showfliers=True,
                    medianprops=dict(color="white", lw=1.2),
                    whiskerprops=dict(color=SPINE, lw=0.7),
                    capprops=dict(color=SPINE, lw=0.7),
                    flierprops=dict(marker="o", ms=1.8, mew=0, alpha=0.5))
    for patch, fl, jaw in zip(bp["boxes"], bp["fliers"], ["upper", "lower"]):
        patch.set(facecolor=JAW_COL[jaw], edgecolor=JAW_COL[jaw], lw=0)
        fl.set(markerfacecolor=JAW_COL[jaw])
    ax.set_xticks([1, 2], ["Upper jaw", "Lower jaw"])
    ax.set_ylabel("Processing time per scan (s)")
    ax.set_ylim(0, None)
    ax.grid(axis="x", visible=False)
    for j, jaw in enumerate(["upper", "lower"], 1):
        med = d.loc[d.jaw == jaw, "time_s"].median()
        ax.text(j + 0.3, med, f"{med:.1f} s", va="center", fontsize=6.3,
                color=INK2)
    panel_label(axes[0], "a", x=-0.14)
    panel_label(axes[1], "b", x=-0.3)
    save(fig, "fig7_time")


# ═════════════════════════════════════════════════════════════════════════
# Graphical abstract (13 x 5 cm aspect, as required by Elsevier)
# ═════════════════════════════════════════════════════════════════════════
def graphical_abstract(d):
    part, jaw, sample = SAMPLES[0]
    stem = sample.replace(f"_{jaw}", "")
    rv, rf = read_obj(os.path.join(RAW_DIR, part, jaw, stem, f"{sample}.obj"))
    with open(os.path.join(RAW_DIR, part, jaw, stem, f"{sample}.json")) as fh:
        rl = np.asarray(json.load(fh)["labels"], int)
    ov, of = read_obj(os.path.join(OUT_DIR, part, jaw, f"{sample}.obj"))
    with open(os.path.join(OUT_DIR, part, jaw, f"{sample}.json")) as fh:
        ol = np.asarray(json.load(fh)["vertex_labels"], int)
    frame = view_frame(rv, rl)
    scale = np.abs(((rv - frame[0]) @ frame[1].T)[:, :2]).max() * 1.02

    fig = plt.figure(figsize=(13 / 2.54 * 2, 5 / 2.54 * 2))   # 26 x 10 cm
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 26)
    ax.set_ylim(0, 10)
    ax.axis("off")
    ax.grid(False)
    for x0, (v, f, lab), title, sub in [
            (0.2, (rv, rf, rl), "Raw intraoral scan",
             f"{len(rf):,} faces · defects · variable size"),
            (19.6, (ov, of, ol), "Standardised labelled mesh",
             f"{len(of):,} faces · verified labels")]:
        sub_ax = fig.add_axes([x0 / 26, 0.27, 6.2 / 26, 0.58])
        render(sub_ax, v, f, lab, frame, scale)
        ax.text(x0 + 3.1, 9.35, title, ha="center", va="center", fontsize=11,
                fontweight="bold", color=INK)
        ax.text(x0 + 3.1, 2.55, sub, ha="center", va="center", fontsize=8.5,
                color=INK2)

    stages = [("1", "Topological\nrepair"), ("2", "Component\nfiltering"),
              ("3", "DBSCAN outlier\nremoval"), ("4", "QEM decimation\n12,000 faces"),
              ("5", "K-NN label\ntransfer (K = 7)"), ("6", "Repair +\nquality gate")]
    ax.text(13, 9.35, "Automated six-stage pipeline, no per-scan tuning",
            ha="center", va="center", fontsize=11, fontweight="bold", color=INK)
    bw, bh, xs, ys = 3.55, 2.25, [7.4, 11.22, 15.04], [5.95, 3.0]
    for i, (n, lab) in enumerate(stages):
        r, col = divmod(i, 3)
        x, y = xs[col], ys[r]
        ax.add_patch(FancyBboxPatch((x, y), bw, bh,
                     boxstyle="round,pad=0,rounding_size=0.25",
                     fc="white", ec=UPPER, lw=1.2))
        ax.add_patch(plt.Circle((x + 0.42, y + bh - 0.42), 0.27, fc=UPPER,
                                ec="none"))
        ax.text(x + 0.42, y + bh - 0.42, n, ha="center", va="center",
                fontsize=8, color="white", fontweight="bold")
        ax.text(x + bw / 2 + 0.2, y + bh / 2 - 0.1, lab, ha="center",
                va="center", fontsize=8.6, color=INK, linespacing=1.15)

    def arrow(a, b):
        ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=11,
                                     lw=1.2, color=SPINE, shrinkA=0, shrinkB=1))
    my = [y + bh / 2 for y in ys]
    arrow((6.6, my[0]), (xs[0], my[0]))
    for r in range(2):
        arrow((xs[0] + bw, my[r]), (xs[1], my[r]))
        arrow((xs[1] + bw, my[r]), (xs[2], my[r]))
    gy = (ys[0] + ys[1] + bh) / 2
    ax.plot([xs[2] + bw / 2, xs[2] + bw / 2, xs[0] + bw / 2],
            [ys[0], gy, gy], color=SPINE, lw=1.2)
    arrow((xs[0] + bw / 2, gy), (xs[0] + bw / 2, ys[1] + bh))
    arrow((xs[2] + bw, my[1]), (19.5, my[1]))

    ax.add_patch(FancyBboxPatch((0.2, 0.2), 25.6, 1.75,
                 boxstyle="round,pad=0,rounding_size=0.2", fc="#f1f0ed",
                 ec="none"))
    mets = [("1,800", "scans validated"), ("95.70%", "round-trip accuracy"),
            ("100%", "interior accuracy"), ("89.91%", "boundary accuracy"),
            ("19×", "smaller meshes"), ("93.3%", "pass quality gate"),
            ("13.7 s", "per scan on a CPU")]
    for i, (val, lab) in enumerate(mets):
        x = 0.2 + 25.6 * (i + 0.5) / len(mets)
        ax.text(x, 1.35, val, ha="center", va="center", fontsize=12,
                fontweight="bold", color=UPPER)
        ax.text(x, 0.7, lab, ha="center", va="center", fontsize=7.8,
                color=INK)
    os.makedirs(FIG_DIR, exist_ok=True)
    fig.savefig(os.path.join(FIG_DIR, "graphical_abstract.pdf"),
                bbox_inches=None, pad_inches=0)
    fig.savefig(os.path.join(FIG_DIR, "..", "graphical_abstract.png"),
                dpi=300, bbox_inches=None, pad_inches=0)
    plt.close(fig)
    print("  saved graphical_abstract")



# =========================================================================
# Fig. 9 -- the 61 scans corrected in Blender: automatic vs corrected output
# =========================================================================
def fig9_blender(d):
    auto = pd.read_csv(AUTO_CSV).set_index("sample")
    t = d[d.blender].set_index("sample")
    cols = [("roundtrip_acc", "Round-trip agreement (%)"),
            ("boundary_acc", "Boundary agreement (%)"),
            ("final_faces", "Output faces")]
    fig, axes = plt.subplots(1, 3, figsize=(W2, 60 * MM),
                             gridspec_kw=dict(wspace=0.32))
    order = auto.loc[t.index, "roundtrip_acc"].sort_values().index
    y = np.arange(len(order))
    for ax, (c, lab), let in zip(axes, cols, "abc"):
        a = auto.loc[order, c].values
        b = t.loc[order, c].values
        ax.hlines(y, np.minimum(a, b), np.maximum(a, b), color=GRID, lw=0.8, zorder=1)
        ax.scatter(a, y, s=9, color=RAW_GRAY, lw=0, zorder=2, label="Automatic run")
        ax.scatter(b, y, s=9, color=OUTPUT, lw=0, zorder=3, label="After Blender correction")
        ax.set_xlabel(lab)
        ax.set_yticks([])
        ax.set_ylim(-1, len(order))
        ax.grid(axis="y", visible=False)
        if c == "roundtrip_acc":
            ax.axvline(90, color=INK2, lw=0.6, ls=(0, (3, 2)))
        if c == "final_faces":
            ax.axvline(12000, color=INK2, lw=0.6, ls=(0, (3, 2)))
            ax.set_xscale("log")
            ax.set_xticks([1.2e4, 2e4, 3e4], ["12,000", "20,000", "30,000"])
            ax.minorticks_off()
        panel_label(ax, let, x=-0.06)
    axes[0].set_ylabel(f"Scans corrected in Blender (n = {len(order)}),\nsorted by automatic round-trip")
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="upper center", ncol=2, bbox_to_anchor=(0.5, 1.07), handletextpad=0.2)
    save(fig, "fig9_blender")


# =========================================================================
# Fig. 10 -- ground truth vs automatic output and vs output after manual
#            correction in Blender (same occlusal view as Fig. 2)
# =========================================================================
FIG10_SAMPLES = [  # (group, part, jaw, sample)
    ("auto", "data_part_6", "upper", "X35AUUVF_upper"),
    ("auto", "data_part_3", "lower", "01DXDP2R_lower"),
    ("blender", "data_part_4", "upper", "01JZ8C06_upper"),
    ("blender", "data_part_3", "lower", "00OMSZGW_lower"),
]
REAL_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "experiments",
                        "blender_treated", "realigned")
RAWREF_CSV = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "experiments",
                          "results", "raw_vs_output_final.csv")


def fig10_gt_vs_outputs(d):
    rr = pd.read_csv(RAWREF_CSV).set_index("sample")
    fig, axes = plt.subplots(2, 4, figsize=(W2, 84 * MM),
                             gridspec_kw=dict(wspace=0.02, hspace=0.22))
    for j, (grp, part, jaw, sample) in enumerate(FIG10_SAMPLES):
        stem = sample.replace(f"_{jaw}", "")
        rv, rf = read_obj(os.path.join(RAW_DIR, part, jaw, stem, f"{sample}.obj"))
        with open(os.path.join(RAW_DIR, part, jaw, stem, f"{sample}.json")) as fh:
            rl = np.asarray(json.load(fh)["labels"], int)
        ov, of = read_obj(os.path.join((REAL_DIR if grp == 'blender' else OUT_DIR), part, jaw, f"{sample}.obj"))
        with open(os.path.join((REAL_DIR if grp == 'blender' else OUT_DIR), part, jaw, f"{sample}.json")) as fh:
            ol = np.asarray(json.load(fh)["vertex_labels"], int)
        frame = view_frame(rv, rl)
        p = (rv - frame[0]) @ frame[1].T
        scale = np.abs(p[:, :2]).max() * 1.02
        render(axes[0, j], rv, rf, rl, frame, scale)
        render(axes[1, j], ov, of, ol, frame, scale)
        r = rr.loc[sample]
        axes[0, j].set_title(f"{JAW_NAME[jaw]}, scan {stem}", fontsize=7, color=INK, pad=2)
        axes[0, j].text(0.5, -0.02, f"{len(rf):,} faces", transform=axes[0, j].transAxes,
                        ha="center", va="top", fontsize=6.3, color=INK2)
        axes[1, j].text(0.5, -0.02,
                        f"{len(of):,} faces\n"
                        f"agreement with ground truth {r.rt_raw:.1f}%\n"
                        f"(tooth boundaries {r.rt_raw_boundary:.1f}%)",
                        transform=axes[1, j].transAxes, ha="center", va="top",
                        fontsize=6.3, color=INK2, linespacing=1.25)
    for i, txt in enumerate(["(a) Ground truth", "(b) Output"]):
        axes[i, 0].text(-0.03, 0.5, txt, transform=axes[i, 0].transAxes, rotation=90,
                        fontsize=7.5, fontweight="bold", ha="right", va="center", color=INK)
    for x, txt in [(0.31, "Automatic preparation"), (0.715, "Manual correction in Blender")]:
        fig.text(x, 0.93, txt, ha="center", va="bottom", fontsize=8, fontweight="bold", color=INK)
    fig.add_artist(plt.Line2D([0.513, 0.513], [0.06, 0.92], transform=fig.transFigure,
                              color=SPINE, lw=0.6, ls=(0, (3, 2))))
    save(fig, "fig10_gt_vs_outputs")


# =========================================================================
# Fig. 9 -- why the automatic pipeline fails on some scans: remeshing
#           artefacts (sliver triangles) in the original scan and the
#           resulting collapse of the decimated output
# =========================================================================
_FA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "experiments", "failure_analysis")
FAIL_EXAMPLES = [  # (title, part, jaw, sample, output dir of the AUTOMATIC run)
    ("Failing scan", "data_part_4", "upper", "01JZ8C06_upper", os.path.join(_FA, "regenerated_example")),
    ("Successful scan", "data_part_3", "upper", "018UV7KV_upper", None),
]
SLIVER = "#e34948"


def _sliver_mask(v, f, ratio=10.0):
    e = np.linalg.norm(v[f[:, [1, 2, 0]]] - v[f], axis=2)
    return e.max(1) / np.maximum(e.min(1), 1e-12) > ratio


def _closeup(ax, v, f, labels, frame, sl, center, half):
    c, R = frame
    p = (v - c) @ R.T
    tri = p[f]
    cen = tri[:, :, :2].mean(1)
    keep = (np.abs(cen - center) < half * 1.15).all(1)
    tri, fl, s_ = tri[keep], labels[f[keep, 0]], sl[keep]
    rgb = label_rgb(fl) * 0.55 + 0.45                     # pale label colours
    rgb[s_] = _hex(SLIVER)
    order = np.argsort(tri[:, :, 2].mean(1) + 1e3 * s_)   # slivers drawn on top
    ec = np.tile(_hex(INK2), (len(tri), 1)); ec[s_] = _hex(SLIVER)
    lw = np.where(s_, 0.55, 0.12)
    ax.add_collection(PolyCollection(tri[order][:, :, :2], facecolors=rgb[order],
                                     edgecolors=ec[order], linewidths=lw[order], rasterized=True))
    ax.set_xlim(center[0] - half, center[0] + half)
    ax.set_ylim(center[1] - half, center[1] + half)
    ax.set_aspect("equal")
    ax.set_xticks([]); ax.set_yticks([])
    for sp in ax.spines.values():
        sp.set_visible(True); sp.set_color(SLIVER); sp.set_linewidth(0.8)


def fig_failure_examples(d):
    from scipy.spatial import cKDTree
    from matplotlib.patches import Rectangle
    auto = pd.read_csv(AUTO_CSV).set_index("sample")
    fig, axes = plt.subplots(2, 3, figsize=(W2, 118 * MM),
                             gridspec_kw=dict(wspace=0.06, hspace=0.30, width_ratios=[1.25, 0.9, 1.25]))
    half = 5.0                                              # close-up half-width (mm)
    for i, (title, part, jaw, sample, out_dir) in enumerate(FAIL_EXAMPLES):
        stem = sample.replace(f"_{jaw}", "")
        rv, rf = read_obj(os.path.join(RAW_DIR, part, jaw, stem, f"{sample}.obj"))
        with open(os.path.join(RAW_DIR, part, jaw, stem, f"{sample}.json")) as fh:
            rl = np.asarray(json.load(fh)["labels"], int)
        od = out_dir or os.path.join(OUT_DIR, part, jaw)
        ov, of = read_obj(os.path.join(od, f"{sample}.obj"))
        with open(os.path.join(od, f"{sample}.json")) as fh:
            ol = np.asarray(json.load(fh)["vertex_labels"], int)
        frame = view_frame(rv, rl)
        p = (rv - frame[0]) @ frame[1].T
        scale = np.abs(p[:, :2]).max() * 1.02
        sl = _sliver_mask(rv, rf)
        # close-up centre: densest cluster of sliver triangles (projected)
        sc = p[rf[sl]].mean(1)[:, :2]
        cnt = np.array([len(x) for x in cKDTree(sc).query_ball_point(sc, r=half)])
        center = sc[np.argmax(cnt)]
        render(axes[i, 0], rv, rf, rl, frame, scale)
        axes[i, 0].add_patch(Rectangle(center - half, 2 * half, 2 * half, fill=False,
                                       ec=SLIVER, lw=0.9, zorder=5))
        _closeup(axes[i, 1], rv, rf, rl, frame, sl, center, half)
        render(axes[i, 2], ov, of, ol, frame, scale)
        a_ = np.linalg.norm(np.cross(ov[of[:, 1]] - ov[of[:, 0]], ov[of[:, 2]] - ov[of[:, 0]]), axis=1) / 2
        r = auto.loc[sample]
        axes[i, 0].text(-0.04, 0.5, f"{title}\n{stem}", transform=axes[i, 0].transAxes, rotation=90,
                        fontsize=7.5, fontweight="bold", ha="right", va="center", color=INK)
        axes[i, 0].text(0.5, -0.03, f"{len(rf):,} faces", transform=axes[i, 0].transAxes,
                        ha="center", va="top", fontsize=6.3, color=INK2)
        axes[i, 1].text(0.5, -0.04, f"sliver triangles (red):\n{sl.mean() * 100:.2f}% of all faces",
                        transform=axes[i, 1].transAxes, ha="center", va="top", fontsize=6.3,
                        color=INK2, linespacing=1.2)
        axes[i, 2].text(0.5, -0.03,
                        f"{len(of):,} faces, round-trip {r.roundtrip_acc:.1f}%\n"
                        f"largest face {a_.max() / np.median(a_):,.0f}x the median",
                        transform=axes[i, 2].transAxes, ha="center", va="top", fontsize=6.3,
                        color=INK2, linespacing=1.2)
    for j, txt in enumerate(["(a) Original scan, ground truth", "(b) Triangulation, close-up",
                             "(c) Automatic output"]):
        axes[0, j].set_title(txt, fontsize=7.5, fontweight="bold", color=INK, pad=4)
    save(fig, "fig_failure_examples")

SLOW_S_PER_KFACE = 0.12   # scans above this time per 1,000 faces = slow group

FIGS = {"fig1": fig1_pipeline, "fig2": fig2_before_after,
        "fig3": fig3_compression, "fig4": fig4_quality,
        "fig5": fig5_accuracy, "fig6": fig6_robustness, "fig7": fig7_time, "fig9": fig9_blender, "fig10": fig10_gt_vs_outputs, "failure": fig_failure_examples, "ga": graphical_abstract}

if __name__ == "__main__":
    data = load()
    print(f"{len(data)} scans loaded")
    for key in (sys.argv[1:] or FIGS):
        FIGS[key](data)
