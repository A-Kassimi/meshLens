"""Smoke tests for the MeshLens viewer back end (no browser needed)."""
import json

import numpy as np

from meshlens import Dataset
from meshlens.core import face_labels_from_vertices
from meshlens.server import _create_app


def write_tetra(folder, name="t_upper"):
    obj = folder / f"{name}.obj"
    obj.write_text("v 0 0 0\nv 1 0 0\nv 0 1 0\nv 0 0 1\n"
                   "f 1 3 2\nf 1 2 4\nf 2 3 4\nf 1 4 3\n")
    (folder / f"{name}.json").write_text(json.dumps({"vertex_labels": [0, 11, 11, 21]}))
    return obj


def test_face_labels_majority_vote():
    faces = np.array([[0, 1, 2], [1, 2, 3], [0, 1, 3]])
    assert face_labels_from_vertices([0, 11, 11, 21], faces) == [11, 11, 0]


def test_dataset_and_rest_api(tmp_path):
    write_tetra(tmp_path)
    ds = Dataset(name="test")
    ds.load_from_directory(mesh_dir=str(tmp_path), mesh_ext=".obj", label_ext=".json",
                           role="ground_truth")
    assert len(ds) == 1 and ds[0].num_faces == 4
    client = _create_app(ds).test_client()
    assert client.get("/api/dataset").status_code == 200
    samples = client.get("/api/samples").get_json()
    assert len(samples) == 1
    detail = client.get("/api/samples/0").get_json()
    assert "mesh" in json.dumps(detail) or "vertices" in json.dumps(detail)
