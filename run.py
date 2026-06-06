#!/usr/bin/env python3
"""Launch MeshLens with sample dental-arc data."""

import argparse
import sys
import os

sys.path.insert(0, os.path.dirname(__file__))

from meshlens import Dataset, launch_app

DEFAULT_DATA = (
    "/meshes/and/jsons/path"
)


def main():
    parser = argparse.ArgumentParser(description="MeshLens — 3D mesh label viewer")
    parser.add_argument("--data", default=DEFAULT_DATA, help="Directory with .obj + .json files")
    parser.add_argument("--pred-dir", default=None, help="Optional directory with prediction .json files")
    parser.add_argument("--name", default=None, help="Dataset display name (defaults to folder name)")
    parser.add_argument("--max", type=int, default=150, help="Max samples to load (0 = all)")
    parser.add_argument("--port", type=int, default=5151, help="Server port")
    args = parser.parse_args()

    dataset_name = args.name or os.path.basename(os.path.abspath(args.data))
    ds = Dataset(name=dataset_name)
    ds.load_from_directory(
        mesh_dir=args.data,
        mesh_ext=".obj",
        label_ext=".json",
        role="ground_truth",
        max_samples=args.max if args.max > 0 else None,
    )

    if args.pred_dir:
        ds.add_predictions_from_directory(args.pred_dir)

    launch_app(ds, port=args.port)


if __name__ == "__main__":
    main()
