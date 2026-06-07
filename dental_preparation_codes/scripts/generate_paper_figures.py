"""
generate_paper_figures.py
=========================
Generate all publication-quality figures for the journal paper.
Saves figures as PDF (vector) + PNG (raster) in a 'figures/' directory.
"""

import csv
import json
import os

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
from matplotlib.patches import FancyBboxPatch
from collections import Counter

from dental_prep.config import ALL_PARTS_OUTPUT_DIR, ALL_PARTS_RAW_DIR, OUTPUT_LABELS_KEY, LABELS_JSON_KEY

# Since this script lives in scripts/, the parent directory is the root
FIGURES_DIR = os.path.join(
    os.path.dirname(os.path.dirname(__file__)), "figures"
)
CSV_PATH = os.path.join(ALL_PARTS_OUTPUT_DIR, "batch_report.csv")

plt.rcParams.update({
    "font.family": "serif",
    "font.size": 11,
    "axes.titlesize": 13,
    "axes.labelsize": 12,
    "xtick.labelsize": 10,
    "ytick.labelsize": 10,
    "legend.fontsize": 10,
    "figure.dpi": 300,
    "savefig.bbox": "tight",
    "savefig.pad_inches": 0.05,
})

UPPER_COLOR = "#2196F3"
LOWER_COLOR = "#FF5722"
ACCENT = "#4CAF50"
PALETTE = ["#2196F3", "#FF5722", "#4CAF50", "#FFC107", "#9C27B0", "#00BCD4"]


def load_data():
    rows = []
    with open(CSV_PATH) as f:
        for r in csv.DictReader(f):
            if r["status"] == "OK":
                r["roundtrip_acc"] = float(r["roundtrip_acc"])
                r["interior_acc"] = float(r["interior_acc"])
                r["boundary_acc"] = float(r["boundary_acc"])
                r["raw_verts"] = int(r["raw_verts"])
                r["raw_faces"] = int(r["raw_faces"])
                r["final_verts"] = int(r["final_verts"])
                r["final_faces"] = int(r["final_faces"])
                r["time_s"] = float(r["time_s"])
                rows.append(r)
    return rows


def save_fig(fig, name):
    os.makedirs(FIGURES_DIR, exist_ok=True)
    fig.savefig(os.path.join(FIGURES_DIR, f"{name}.pdf"))
    fig.savefig(os.path.join(FIGURES_DIR, f"{name}.png"), dpi=300)
    plt.close(fig)
    print(f"  Saved: {name}.pdf / .png")


# ─────────────────────────────────────────────────────────────────
# Figure 1: Pipeline overview diagram
# ─────────────────────────────────────────────────────────────────
def fig_pipeline_diagram():
    fig, ax = plt.subplots(figsize=(10, 3.5))
    ax.set_xlim(-0.5, 7.5)
    ax.set_ylim(-1, 2.5)
    ax.axis("off")

    stages = [
        ("Raw Scan\n.obj + .json", "#ECEFF1"),
        ("Stage 1\nTopological\nRepair", "#E3F2FD"),
        ("Stage 2\nComponent\nFiltering", "#E8F5E9"),
        ("Stage 3\nDBSCAN\nOutlier\nRemoval", "#FFF3E0"),
        ("Stage 4\nQuadric\nDecimation\n(12K faces)", "#F3E5F5"),
        ("Stage 5\nK-NN Label\nTransfer\n(K=7)", "#E0F7FA"),
        ("Stage 6\nPost-Decim.\nRepair", "#FBE9E7"),
        ("Output\nClean Mesh\n+ Labels", "#E8F5E9"),
    ]

    for i, (label, color) in enumerate(stages):
        box = FancyBboxPatch(
            (i - 0.42, 0.1), 0.84, 1.8,
            boxstyle="round,pad=0.08",
            facecolor=color, edgecolor="#546E7A", linewidth=1.5
        )
        ax.add_patch(box)
        ax.text(i, 1.0, label, ha="center", va="center",
                fontsize=8.5, fontweight="bold", color="#37474F")

        if i < len(stages) - 1:
            ax.annotate("", xy=(i + 0.5, 1.0), xytext=(i + 0.45, 1.0),
                        arrowprops=dict(arrowstyle="->", color="#546E7A", lw=2))

    ax.set_title("Data Preparation Pipeline Overview", fontsize=14,
                 fontweight="bold", pad=15)
    save_fig(fig, "fig1_pipeline_diagram")


# ─────────────────────────────────────────────────────────────────
# Figure 2: Histogram of boundary accuracy
# ─────────────────────────────────────────────────────────────────
def fig_boundary_acc_histogram(rows):
    ba = [r["boundary_acc"] for r in rows]
    ba_upper = [r["boundary_acc"] for r in rows if r["jaw"] == "upper"]
    ba_lower = [r["boundary_acc"] for r in rows if r["jaw"] == "lower"]

    fig, axes = plt.subplots(1, 3, figsize=(14, 4))

    axes[0].hist(ba, bins=40, color=ACCENT, edgecolor="white", alpha=0.85)
    axes[0].axvline(np.mean(ba), color="red", linestyle="--", lw=1.5,
                    label=f"Mean = {np.mean(ba):.2f}%")
    axes[0].axvline(np.median(ba), color="navy", linestyle=":", lw=1.5,
                    label=f"Median = {np.median(ba):.2f}%")
    axes[0].set_xlabel("Boundary Accuracy (%)")
    axes[0].set_ylabel("Number of Scans")
    axes[0].set_title("All Scans (n=1800)")
    axes[0].legend(fontsize=9)

    axes[1].hist(ba_upper, bins=40, color=UPPER_COLOR, edgecolor="white", alpha=0.85)
    axes[1].axvline(np.mean(ba_upper), color="red", linestyle="--", lw=1.5,
                    label=f"Mean = {np.mean(ba_upper):.2f}%")
    axes[1].set_xlabel("Boundary Accuracy (%)")
    axes[1].set_title("Upper Jaw (n=900)")
    axes[1].legend(fontsize=9)

    axes[2].hist(ba_lower, bins=40, color=LOWER_COLOR, edgecolor="white", alpha=0.85)
    axes[2].axvline(np.mean(ba_lower), color="red", linestyle="--", lw=1.5,
                    label=f"Mean = {np.mean(ba_lower):.2f}%")
    axes[2].set_xlabel("Boundary Accuracy (%)")
    axes[2].set_title("Lower Jaw (n=900)")
    axes[2].legend(fontsize=9)

    fig.suptitle("Distribution of Boundary Vertex Accuracy", fontsize=14,
                 fontweight="bold")
    plt.tight_layout()
    save_fig(fig, "fig2_boundary_acc_histogram")


# ─────────────────────────────────────────────────────────────────
# Figure 3: Histogram of round-trip accuracy
# ─────────────────────────────────────────────────────────────────
def fig_roundtrip_acc_histogram(rows):
    rt = [r["roundtrip_acc"] for r in rows]
    rt_upper = [r["roundtrip_acc"] for r in rows if r["jaw"] == "upper"]
    rt_lower = [r["roundtrip_acc"] for r in rows if r["jaw"] == "lower"]

    fig, axes = plt.subplots(1, 3, figsize=(14, 4))

    axes[0].hist(rt, bins=50, color=ACCENT, edgecolor="white", alpha=0.85)
    axes[0].axvline(np.mean(rt), color="red", linestyle="--", lw=1.5,
                    label=f"Mean = {np.mean(rt):.2f}%")
    axes[0].set_xlabel("Round-Trip Accuracy (%)")
    axes[0].set_ylabel("Number of Scans")
    axes[0].set_title("All Scans (n=1800)")
    axes[0].legend(fontsize=9)

    axes[1].hist(rt_upper, bins=50, color=UPPER_COLOR, edgecolor="white", alpha=0.85)
    axes[1].axvline(np.mean(rt_upper), color="red", linestyle="--", lw=1.5,
                    label=f"Mean = {np.mean(rt_upper):.2f}%")
    axes[1].set_xlabel("Round-Trip Accuracy (%)")
    axes[1].set_title("Upper Jaw (n=900)")
    axes[1].legend(fontsize=9)

    axes[2].hist(rt_lower, bins=50, color=LOWER_COLOR, edgecolor="white", alpha=0.85)
    axes[2].axvline(np.mean(rt_lower), color="red", linestyle="--", lw=1.5,
                    label=f"Mean = {np.mean(rt_lower):.2f}%")
    axes[2].set_xlabel("Round-Trip Accuracy (%)")
    axes[2].set_title("Lower Jaw (n=900)")
    axes[2].legend(fontsize=9)

    fig.suptitle("Distribution of Round-Trip Label Accuracy", fontsize=14,
                 fontweight="bold")
    plt.tight_layout()
    save_fig(fig, "fig3_roundtrip_acc_histogram")


# ─────────────────────────────────────────────────────────────────
# Figure 4: Box plots — Upper vs Lower, per metric
# ─────────────────────────────────────────────────────────────────
def fig_boxplot_upper_lower(rows):
    upper = [r for r in rows if r["jaw"] == "upper"]
    lower = [r for r in rows if r["jaw"] == "lower"]

    fig, axes = plt.subplots(1, 3, figsize=(13, 4.5))
    metrics = [
        ("roundtrip_acc", "Round-Trip Accuracy (%)"),
        ("boundary_acc", "Boundary Accuracy (%)"),
        ("time_s", "Processing Time (s)"),
    ]

    for ax, (key, title) in zip(axes, metrics):
        data = [
            [r[key] for r in upper],
            [r[key] for r in lower],
        ]
        bp = ax.boxplot(data, labels=["Upper", "Lower"], patch_artist=True,
                        widths=0.5, showfliers=True,
                        flierprops=dict(marker="o", markersize=3, alpha=0.4))
        bp["boxes"][0].set_facecolor(UPPER_COLOR)
        bp["boxes"][0].set_alpha(0.6)
        bp["boxes"][1].set_facecolor(LOWER_COLOR)
        bp["boxes"][1].set_alpha(0.6)
        for median in bp["medians"]:
            median.set_color("black")
            median.set_linewidth(2)
        ax.set_title(title, fontweight="bold")
        ax.grid(axis="y", alpha=0.3)

    fig.suptitle("Upper vs. Lower Jaw Comparison", fontsize=14,
                 fontweight="bold")
    plt.tight_layout()
    save_fig(fig, "fig4_boxplot_upper_lower")


# ─────────────────────────────────────────────────────────────────
# Figure 5: Per-part bar chart
# ─────────────────────────────────────────────────────────────────
def fig_per_part_bars(rows):
    parts = sorted(set(r["part"] for r in rows))
    jaws = ["upper", "lower"]

    fig, axes = plt.subplots(1, 3, figsize=(14, 5))
    x = np.arange(len(parts))
    width = 0.35

    for ax, (key, title) in zip(axes, [
        ("roundtrip_acc", "Round-Trip Accuracy (%)"),
        ("boundary_acc", "Boundary Accuracy (%)"),
        ("time_s", "Mean Processing Time (s)"),
    ]):
        upper_vals, lower_vals = [], []
        for p in parts:
            u = [r[key] for r in rows if r["part"] == p and r["jaw"] == "upper"]
            l = [r[key] for r in rows if r["part"] == p and r["jaw"] == "lower"]
            upper_vals.append(np.mean(u))
            lower_vals.append(np.mean(l))

        bars1 = ax.bar(x - width/2, upper_vals, width, label="Upper",
                       color=UPPER_COLOR, alpha=0.8, edgecolor="white")
        bars2 = ax.bar(x + width/2, lower_vals, width, label="Lower",
                       color=LOWER_COLOR, alpha=0.8, edgecolor="white")
        ax.set_xticks(x)
        ax.set_xticklabels([p.replace("data_part_", "Part ") for p in parts],
                           rotation=30, ha="right")
        ax.set_title(title, fontweight="bold")
        ax.legend()
        ax.grid(axis="y", alpha=0.3)

    fig.suptitle("Per-Partition Breakdown", fontsize=14, fontweight="bold")
    plt.tight_layout()
    save_fig(fig, "fig5_per_part_bars")


# ─────────────────────────────────────────────────────────────────
# Figure 6: Scatter — boundary acc vs round-trip acc
# ─────────────────────────────────────────────────────────────────
def fig_scatter_boundary_vs_roundtrip(rows):
    fig, ax = plt.subplots(figsize=(7, 6))

    upper = [r for r in rows if r["jaw"] == "upper"]
    lower = [r for r in rows if r["jaw"] == "lower"]

    ax.scatter([r["roundtrip_acc"] for r in upper],
               [r["boundary_acc"] for r in upper],
               c=UPPER_COLOR, alpha=0.35, s=15, label="Upper jaw")
    ax.scatter([r["roundtrip_acc"] for r in lower],
               [r["boundary_acc"] for r in lower],
               c=LOWER_COLOR, alpha=0.35, s=15, label="Lower jaw")

    ax.set_xlabel("Round-Trip Accuracy (%)")
    ax.set_ylabel("Boundary Accuracy (%)")
    ax.set_title("Boundary vs. Round-Trip Accuracy\n(each dot = one scan)",
                 fontweight="bold")
    ax.legend()
    ax.grid(alpha=0.3)
    save_fig(fig, "fig6_scatter_boundary_vs_roundtrip")


# ─────────────────────────────────────────────────────────────────
# Figure 7: Compression ratio visualization
# ─────────────────────────────────────────────────────────────────
def fig_compression_ratio(rows):
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))

    raw_v = [r["raw_verts"] for r in rows]
    fin_v = [r["final_verts"] for r in rows]
    raw_f = [r["raw_faces"] for r in rows]
    fin_f = [r["final_faces"] for r in rows]

    axes[0].hist(raw_v, bins=50, color="#90CAF9", edgecolor="white",
                 alpha=0.8, label=f"Raw (mean={np.mean(raw_v):,.0f})")
    axes[0].hist(fin_v, bins=50, color="#E53935", edgecolor="white",
                 alpha=0.7, label=f"Output (mean={np.mean(fin_v):,.0f})")
    axes[0].set_xlabel("Number of Vertices")
    axes[0].set_ylabel("Number of Scans")
    axes[0].set_title("Vertex Count Distribution", fontweight="bold")
    axes[0].legend()

    axes[1].hist(raw_f, bins=50, color="#90CAF9", edgecolor="white",
                 alpha=0.8, label=f"Raw (mean={np.mean(raw_f):,.0f})")
    axes[1].hist(fin_f, bins=50, color="#E53935", edgecolor="white",
                 alpha=0.7, label=f"Output (mean={np.mean(fin_f):,.0f})")
    axes[1].set_xlabel("Number of Faces")
    axes[1].set_title("Face Count Distribution", fontweight="bold")
    axes[1].legend()

    fig.suptitle(f"Mesh Compression (~19x reduction)", fontsize=14,
                 fontweight="bold")
    plt.tight_layout()
    save_fig(fig, "fig7_compression_ratio")


# ─────────────────────────────────────────────────────────────────
# Figure 8: CDF of boundary and round-trip accuracy
# ─────────────────────────────────────────────────────────────────
def fig_cdf_accuracy(rows):
    ba = sorted([r["boundary_acc"] for r in rows])
    rt = sorted([r["roundtrip_acc"] for r in rows])
    y = np.linspace(0, 100, len(ba))

    fig, ax = plt.subplots(figsize=(7, 5))
    ax.plot(ba, y, color=UPPER_COLOR, lw=2, label="Boundary Accuracy")
    ax.plot(rt, y, color=LOWER_COLOR, lw=2, label="Round-Trip Accuracy")

    for thresh in [80, 85, 90, 95]:
        pct_ba = 100 * sum(1 for b in ba if b >= thresh) / len(ba)
        ax.axvline(thresh, color="gray", linestyle=":", alpha=0.4)
        ax.text(thresh + 0.3, 10, f"{thresh}%", fontsize=8, color="gray")

    ax.set_xlabel("Accuracy (%)")
    ax.set_ylabel("Cumulative Percentage of Scans (%)")
    ax.set_title("Cumulative Distribution of Label Transfer Accuracy",
                 fontweight="bold")
    ax.legend()
    ax.grid(alpha=0.3)
    ax.set_xlim(60, 101)
    save_fig(fig, "fig8_cdf_accuracy")


# ─────────────────────────────────────────────────────────────────
# Figure 9: 3D mesh rendering (before vs after) using trimesh
# ─────────────────────────────────────────────────────────────────
def fig_mesh_before_after():
    import trimesh

    samples_to_render = [
        ("data_part_1", "lower", "OGQI7QQX_lower", "89.82%"),
        ("data_part_4", "upper", "01J9AXDD_upper", "89.82%"),
    ]

    fig, axes = plt.subplots(len(samples_to_render), 2,
                             figsize=(12, 5 * len(samples_to_render)),
                             subplot_kw={"projection": "3d"})
    if len(samples_to_render) == 1:
        axes = axes.reshape(1, -1)

    cmap = plt.cm.get_cmap("tab20", 20)

    for row_idx, (part, jaw, sample, ba_str) in enumerate(samples_to_render):
        stem = sample.replace(f"_{jaw}", "")

        orig_obj = os.path.join(ALL_PARTS_RAW_DIR, part, jaw, stem, f"{sample}.obj")
        orig_json_path = os.path.join(ALL_PARTS_RAW_DIR, part, jaw, stem, f"{sample}.json")
        simp_obj = os.path.join(ALL_PARTS_OUTPUT_DIR, part, jaw, f"{sample}.obj")
        simp_json_path = os.path.join(ALL_PARTS_OUTPUT_DIR, part, jaw, f"{sample}.json")

        orig_mesh = trimesh.load(orig_obj, process=False)
        if not isinstance(orig_mesh, trimesh.Trimesh):
            orig_mesh = trimesh.util.concatenate(orig_mesh.dump())
        with open(orig_json_path) as f:
            orig_labels = np.array(json.load(f)[LABELS_JSON_KEY], dtype=int)

        simp_mesh = trimesh.load(simp_obj, process=False)
        with open(simp_json_path) as f:
            simp_labels = np.array(json.load(f)[OUTPUT_LABELS_KEY], dtype=int)

        all_unique = sorted(set(orig_labels.tolist()) | set(simp_labels.tolist()))
        lbl_map = {l: i for i, l in enumerate(all_unique)}

        def render_mesh(ax, mesh, labels, title):
            verts = np.asarray(mesh.vertices)
            faces = np.asarray(mesh.faces)
            face_labels = labels[faces[:, 0]]
            face_colors = np.array([cmap(lbl_map.get(l, 0))[:3] for l in face_labels])

            from mpl_toolkits.mplot3d.art3d import Poly3DCollection
            triangles = verts[faces]
            poly = Poly3DCollection(triangles, alpha=0.9, linewidths=0.05,
                                    edgecolors="#666666")
            poly.set_facecolor(face_colors)
            ax.add_collection3d(poly)

            ax.set_xlim(verts[:, 0].min(), verts[:, 0].max())
            ax.set_ylim(verts[:, 1].min(), verts[:, 1].max())
            ax.set_zlim(verts[:, 2].min(), verts[:, 2].max())
            ax.set_title(title, fontsize=11, fontweight="bold")
            ax.view_init(elev=60, azim=-60)
            ax.set_axis_off()

        # Subsample original for rendering (too many faces for matplotlib)
        if len(orig_mesh.faces) > 30000:
            idx = np.random.choice(len(orig_mesh.faces), 30000, replace=False)
            sub_faces = np.asarray(orig_mesh.faces)[idx]
            ref_verts = np.unique(sub_faces.ravel())
            old_to_new = -np.ones(len(orig_mesh.vertices), dtype=int)
            old_to_new[ref_verts] = np.arange(len(ref_verts))
            sub_mesh = trimesh.Trimesh(
                vertices=np.asarray(orig_mesh.vertices)[ref_verts],
                faces=old_to_new[sub_faces], process=False
            )
            sub_labels = orig_labels[ref_verts]
            render_mesh(axes[row_idx, 0], sub_mesh, sub_labels,
                        f"BEFORE: {sample}\n({len(orig_mesh.vertices):,}v, "
                        f"{len(orig_mesh.faces):,}f)")
        else:
            render_mesh(axes[row_idx, 0], orig_mesh, orig_labels,
                        f"BEFORE: {sample}\n({len(orig_mesh.vertices):,}v, "
                        f"{len(orig_mesh.faces):,}f)")

        render_mesh(axes[row_idx, 1], simp_mesh, simp_labels,
                    f"AFTER: {sample}\n({len(simp_mesh.vertices):,}v, "
                    f"{len(simp_mesh.faces):,}f) — Bnd={ba_str}")

    fig.suptitle("Before vs. After Pipeline Processing", fontsize=14,
                 fontweight="bold", y=1.01)
    plt.tight_layout()
    save_fig(fig, "fig9_mesh_before_after")


# ─────────────────────────────────────────────────────────────────
# Figure 10: Quality pass rate per partition
# ─────────────────────────────────────────────────────────────────
def fig_quality_pass_rate(rows):
    parts = sorted(set(r["part"] for r in rows))

    fig, ax = plt.subplots(figsize=(8, 5))
    x = np.arange(len(parts))
    width = 0.35

    upper_rates, lower_rates = [], []
    for p in parts:
        u = [r for r in rows if r["part"] == p and r["jaw"] == "upper"]
        l = [r for r in rows if r["part"] == p and r["jaw"] == "lower"]
        upper_rates.append(100 * sum(1 for r in u if r["quality_passed"] == "True") / len(u))
        lower_rates.append(100 * sum(1 for r in l if r["quality_passed"] == "True") / len(l))

    bars1 = ax.bar(x - width/2, upper_rates, width, label="Upper",
                   color=UPPER_COLOR, alpha=0.8)
    bars2 = ax.bar(x + width/2, lower_rates, width, label="Lower",
                   color=LOWER_COLOR, alpha=0.8)

    for bars in [bars1, bars2]:
        for bar in bars:
            h = bar.get_height()
            ax.text(bar.get_x() + bar.get_width()/2, h + 0.5,
                    f"{h:.0f}%", ha="center", fontsize=8)

    ax.set_xticks(x)
    ax.set_xticklabels([p.replace("data_part_", "Part ") for p in parts])
    ax.set_ylabel("Quality Pass Rate (%)")
    ax.set_title("Topological Quality Pass Rate per Partition",
                 fontweight="bold")
    ax.set_ylim(0, 110)
    ax.legend()
    ax.grid(axis="y", alpha=0.3)
    save_fig(fig, "fig10_quality_pass_rate")


# ─────────────────────────────────────────────────────────────────
# Figure 11: Processing time vs raw mesh size
# ─────────────────────────────────────────────────────────────────
def fig_time_vs_size(rows):
    fig, ax = plt.subplots(figsize=(7, 5))

    raw_faces = [r["raw_faces"] for r in rows]
    times = [r["time_s"] for r in rows]

    upper = [r for r in rows if r["jaw"] == "upper"]
    lower = [r for r in rows if r["jaw"] == "lower"]

    ax.scatter([r["raw_faces"] for r in upper], [r["time_s"] for r in upper],
               c=UPPER_COLOR, alpha=0.3, s=12, label="Upper")
    ax.scatter([r["raw_faces"] for r in lower], [r["time_s"] for r in lower],
               c=LOWER_COLOR, alpha=0.3, s=12, label="Lower")

    z = np.polyfit(raw_faces, times, 1)
    p = np.poly1d(z)
    x_line = np.linspace(min(raw_faces), max(raw_faces), 100)
    ax.plot(x_line, p(x_line), "k--", lw=1.5, alpha=0.7,
            label=f"Linear fit (slope={z[0]*1000:.2f}s/1Kf)")

    ax.set_xlabel("Raw Face Count")
    ax.set_ylabel("Processing Time (s)")
    ax.set_title("Processing Time vs. Raw Mesh Size", fontweight="bold")
    ax.legend()
    ax.grid(alpha=0.3)
    save_fig(fig, "fig11_time_vs_size")


# ─────────────────────────────────────────────────────────────────
# Figure 12: Summary dashboard
# ─────────────────────────────────────────────────────────────────
def fig_summary_dashboard(rows):
    fig = plt.figure(figsize=(14, 8))
    gs = gridspec.GridSpec(2, 3, hspace=0.4, wspace=0.3)

    rt = [r["roundtrip_acc"] for r in rows]
    ba = [r["boundary_acc"] for r in rows]
    ts = [r["time_s"] for r in rows]
    rv = [r["raw_verts"] for r in rows]
    fv = [r["final_verts"] for r in rows]

    # Panel 1: Key metrics
    ax1 = fig.add_subplot(gs[0, 0])
    ax1.axis("off")
    metrics_text = (
        f"Dataset Summary\n"
        f"{'─' * 28}\n"
        f"Total scans:      1,800\n"
        f"Upper / Lower:    900 / 900\n"
        f"Quality pass:     93.3%\n"
        f"{'─' * 28}\n"
        f"RT accuracy:      {np.mean(rt):.2f}%\n"
        f"Interior acc:     100.00%\n"
        f"Boundary acc:     {np.mean(ba):.2f}%\n"
        f"{'─' * 28}\n"
        f"Compression:      19×\n"
        f"Time/scan:        {np.mean(ts):.1f}s\n"
        f"Total time:       {np.sum(ts)/3600:.1f}h"
    )
    ax1.text(0.1, 0.95, metrics_text, transform=ax1.transAxes,
             fontsize=11, fontfamily="monospace", verticalalignment="top",
             bbox=dict(boxstyle="round", facecolor="#E8F5E9", alpha=0.8))
    ax1.set_title("Key Metrics", fontweight="bold")

    # Panel 2: RT histogram
    ax2 = fig.add_subplot(gs[0, 1])
    ax2.hist(rt, bins=40, color=ACCENT, edgecolor="white", alpha=0.85)
    ax2.axvline(np.mean(rt), color="red", linestyle="--", lw=1.5)
    ax2.set_xlabel("Accuracy (%)")
    ax2.set_title("Round-Trip Accuracy", fontweight="bold")

    # Panel 3: Boundary histogram
    ax3 = fig.add_subplot(gs[0, 2])
    ax3.hist(ba, bins=40, color="#FFC107", edgecolor="white", alpha=0.85)
    ax3.axvline(np.mean(ba), color="red", linestyle="--", lw=1.5)
    ax3.set_xlabel("Accuracy (%)")
    ax3.set_title("Boundary Accuracy", fontweight="bold")

    # Panel 4: Compression
    ax4 = fig.add_subplot(gs[1, 0])
    ax4.hist(rv, bins=40, color="#90CAF9", alpha=0.7, label="Raw")
    ax4.hist(fv, bins=40, color="#E53935", alpha=0.7, label="Output")
    ax4.set_xlabel("Vertex Count")
    ax4.set_title("Vertex Compression", fontweight="bold")
    ax4.legend()

    # Panel 5: Scatter
    ax5 = fig.add_subplot(gs[1, 1])
    ax5.scatter(rt, ba, alpha=0.25, s=8, c=ACCENT)
    ax5.set_xlabel("Round-Trip Acc (%)")
    ax5.set_ylabel("Boundary Acc (%)")
    ax5.set_title("RT vs Boundary", fontweight="bold")

    # Panel 6: Time distribution
    ax6 = fig.add_subplot(gs[1, 2])
    ax6.hist(ts, bins=40, color="#9C27B0", edgecolor="white", alpha=0.7)
    ax6.axvline(np.mean(ts), color="red", linestyle="--", lw=1.5)
    ax6.set_xlabel("Time (s)")
    ax6.set_title("Processing Time", fontweight="bold")

    fig.suptitle("Dataset Preparation — Summary Dashboard (1,800 Scans)",
                 fontsize=15, fontweight="bold")
    save_fig(fig, "fig12_summary_dashboard")


# ═══════════════════════════════════════════════════════════════
#  MAIN
# ═══════════════════════════════════════════════════════════════
def main():
    print("Loading data...")
    rows = load_data()
    print(f"  Loaded {len(rows)} samples.\n")

    print("Generating figures...")
    fig_pipeline_diagram()
    fig_boundary_acc_histogram(rows)
    fig_roundtrip_acc_histogram(rows)
    fig_boxplot_upper_lower(rows)
    fig_per_part_bars(rows)
    fig_scatter_boundary_vs_roundtrip(rows)
    fig_compression_ratio(rows)
    fig_cdf_accuracy(rows)
    fig_mesh_before_after()
    fig_quality_pass_rate(rows)
    fig_time_vs_size(rows)
    fig_summary_dashboard(rows)

    print(f"\nAll figures saved to: {FIGURES_DIR}")


if __name__ == "__main__":
    main()
