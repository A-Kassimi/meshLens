"""
visualize_mesh.py
=================
Visualize a prepared dental mesh with per-vertex tooth labels rendered
as distinct colours.  Useful for visual sanity checks and generating
figures for the paper.
"""

import argparse
import json

import numpy as np
import trimesh
import matplotlib.cm as cm

from dental_prep.config import OUTPUT_LABELS_KEY


def visualize(mesh, labels, title="Dental Arc"):
    """
    Open a Polyscope window showing the mesh with each tooth class
    painted in a distinct colour (tab20 colourmap).
    """
    import polyscope as ps

    labels = np.asarray(labels)
    unique = np.unique(labels)
    cmap = cm.get_cmap("tab20", len(unique))

    colours = np.zeros((len(labels), 3))
    for i, lbl in enumerate(unique):
        colours[labels == lbl] = cmap(i)[:3]

    ps.init()
    ps_mesh = ps.register_surface_mesh(title, mesh.vertices, mesh.faces)
    ps_mesh.add_color_quantity(
        "tooth_labels", colours, defined_on="vertices", enabled=True
    )
    ps.show()


def main():
    parser = argparse.ArgumentParser(
        description="Visualize a dental mesh with coloured tooth labels."
    )
    parser.add_argument("--obj", required=True)
    parser.add_argument("--json", required=True)
    parser.add_argument("--labels-key", default=OUTPUT_LABELS_KEY)
    args = parser.parse_args()

    mesh = trimesh.load(args.obj, process=False)

    with open(args.json) as f:
        labels = np.array(json.load(f)[args.labels_key], dtype=int)

    print(f"Mesh: {len(mesh.vertices):,} vertices, {len(mesh.faces):,} faces")
    print(f"Classes: {len(np.unique(labels))}")

    visualize(mesh, labels, title=args.obj.split("/")[-1])


if __name__ == "__main__":
    main()
