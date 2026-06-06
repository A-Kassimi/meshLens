"""Flask application serving the MeshLens web UI and REST API."""

from __future__ import annotations

import os
from typing import Optional

from flask import Flask, jsonify, render_template, request, send_from_directory

from meshlens.core import Dataset

_dataset: Optional[Dataset] = None

def _create_app(dataset: Dataset) -> Flask:
    global _dataset
    _dataset = dataset

    app = Flask(
        __name__,
        template_folder=os.path.join(os.path.dirname(__file__), "templates"),
        static_folder=os.path.join(os.path.dirname(__file__), "static"),
    )

    # ---- pages ----
    @app.route("/")
    def index():
        return render_template("index.html", dataset_name=_dataset.name)

    # ---- documentation ----
    _docs_dir = os.path.join(os.path.dirname(__file__), "..", "docs")

    @app.route("/docs")
    @app.route("/docs/")
    def docs_index():
        return send_from_directory(os.path.abspath(_docs_dir), "index.html")

    # ---- REST API ----
    @app.route("/api/dataset")
    def api_dataset():
        return jsonify(_dataset.stats())

    @app.route("/api/samples")
    def api_samples():
        return jsonify(_dataset.summary_list())

    @app.route("/api/samples/<int:idx>")
    def api_sample(idx: int):
        if idx < 0 or idx >= len(_dataset):
            return jsonify({"error": "Sample not found"}), 404
        return jsonify(_dataset[idx].detail_dict(idx))

    @app.route("/api/samples/<int:idx>/mesh")
    def api_mesh(idx: int):
        if idx < 0 or idx >= len(_dataset):
            return jsonify({"error": "Sample not found"}), 404
        return jsonify(_dataset[idx].mesh_to_dict())

    @app.route("/api/samples/<int:idx>/labels/<role>")
    def api_labels(idx: int, role: str):
        if idx < 0 or idx >= len(_dataset):
            return jsonify({"error": "Sample not found"}), 404
        sample = _dataset[idx]
        lf = sample.ground_truth if role == "ground_truth" else sample.predictions
        if lf is None:
            return jsonify({"error": f"No {role} labels"}), 404
        return jsonify(lf.to_dict())

    return app


def launch_app(dataset: Dataset, port: int = 5151, host: str = "0.0.0.0", debug: bool = False):
    """Launch the MeshLens web app for the given dataset."""
    print(f"\n  🔬  MeshLens v0.1 — {dataset.name}")
    print(f"      {len(dataset)} samples loaded")
    print(f"      http://localhost:{port}")
    print(f"      http://localhost:{port}/docs\n")
    app = _create_app(dataset)
    app.run(host=host, port=port, debug=debug)
