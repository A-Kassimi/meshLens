#!/usr/bin/env python3
"""Render 3 usable and 3 damaged meshes side-by-side for comparison."""

import os, json, numpy as np, trimesh
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
import matplotlib.cm as cm

# Since this script lives in scripts/, the parent directory is the root
OUT_BASE = os.path.join(os.path.dirname(os.path.dirname(__file__)),
                        "output_all_parts")
RAW_BASE = "/home/amine-kassimi/Documents/USB16gb/doctorat/3Dteeths/DATA_PARTS_ALL"
FIG_DIR  = os.path.join(os.path.dirname(os.path.dirname(__file__)), "figures")
os.makedirs(FIG_DIR, exist_ok=True)

GOOD = [
    ("data_part_6", "upper", "DG27PDD4_upper",  97.15, 94.37),
    ("data_part_1", "upper", "AEOQ4Q9Q_upper",  96.45, 94.58),
    ("data_part_2", "lower", "F92OKIOI_lower",   97.19, 93.69),
]
BAD = [
    ("data_part_2", "upper", "OR84V09H_upper",   72.51,  0.00),
    ("data_part_3", "upper", "016KWDMV_upper",   72.83,  0.00),
    ("data_part_2", "upper", "VEAVRKX3_upper",   73.29,  0.00),
]

cmap = plt.get_cmap("tab20", 50)

def label_colors(labels):
    unique = sorted(set(labels))
    lut = {l: i for i, l in enumerate(unique)}
    return np.array([cmap(lut[l] % 20)[:3] for l in labels])

def load(part, jaw, sample, source="output"):
    if source == "output":
        obj = os.path.join(OUT_BASE, part, jaw, sample + ".obj")
        jsn = os.path.join(OUT_BASE, part, jaw, sample + ".json")
    else:
        stem = sample.replace("_upper", "").replace("_lower", "")
        obj = os.path.join(RAW_BASE, part, jaw, stem, sample + ".obj")
        jsn = os.path.join(RAW_BASE, part, jaw, stem, sample + ".json")
    mesh = trimesh.load(obj, process=False)
    with open(jsn) as f:
        data = json.load(f)
    for key in ("vertex_labels", "labels", "Labels"):
        if key in data:
            labels = data[key]
            break
    else:
        labels = data if isinstance(data, list) else []
    return mesh, labels

def add_mesh(ax, mesh, labels, title):
    verts = np.array(mesh.vertices)
    faces = np.array(mesh.faces)
    colors = label_colors(labels)
    face_colors = colors[faces[:, 0]]
    face_colors = np.column_stack([face_colors, np.full(len(face_colors), 0.85)])

    polys = verts[faces]
    pc = Poly3DCollection(polys, facecolors=face_colors, edgecolors="none",
                          linewidths=0.05)
    ax.add_collection3d(pc)

    mid = verts.mean(axis=0)
    span = np.ptp(verts, axis=0).max() / 2 * 1.15
    ax.set_xlim(mid[0] - span, mid[0] + span)
    ax.set_ylim(mid[1] - span, mid[1] + span)
    ax.set_zlim(mid[2] - span, mid[2] + span)
    ax.set_title(title, fontsize=9, fontweight="bold", pad=2)
    ax.axis("off")
    ax.view_init(elev=25, azim=-60)


fig, axes = plt.subplots(2, 3, figsize=(18, 11),
                         subplot_kw={"projection": "3d"})

for col, (part, jaw, sample, rt, bd) in enumerate(GOOD):
    mesh, labels = load(part, jaw, sample, "output")
    title = (f"USABLE\n{sample}\n"
             f"RT={rt:.1f}%  Bdry={bd:.1f}%\n"
             f"V={len(mesh.vertices)} F={len(mesh.faces)}")
    add_mesh(axes[0, col], mesh, labels, title)

for col, (part, jaw, sample, rt, bd) in enumerate(BAD):
    mesh, labels = load(part, jaw, sample, "output")
    title = (f"DAMAGED\n{sample}\n"
             f"RT={rt:.1f}%  Bdry={bd:.1f}%\n"
             f"V={len(mesh.vertices)} F={len(mesh.faces)}")
    add_mesh(axes[1, col], mesh, labels, title)

fig.suptitle("Deep-Learning Usable vs. Damaged Meshes — Label Transfer Quality",
             fontsize=14, fontweight="bold", y=0.98)

fig.text(0.02, 0.72, "USABLE\n(ready for\ntraining)",
         fontsize=12, fontweight="bold", color="green",
         ha="center", va="center",
         bbox=dict(boxstyle="round,pad=0.4", fc="#e6ffe6", ec="green"))
fig.text(0.02, 0.30, "DAMAGED\n(exclude from\ntraining)",
         fontsize=12, fontweight="bold", color="red",
         ha="center", va="center",
         bbox=dict(boxstyle="round,pad=0.4", fc="#ffe6e6", ec="red"))

plt.tight_layout(rect=[0.05, 0.0, 1.0, 0.95])

for fmt in ("png", "pdf"):
    fig.savefig(os.path.join(FIG_DIR, f"good_vs_damaged.{fmt}"),
                dpi=200, bbox_inches="tight")
    print(f"Saved figures/good_vs_damaged.{fmt}")

plt.close()
print("Done.")
