"""Core data model: Dataset, Sample, LabelField, and mesh I/O helpers."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np


# ---------------------------------------------------------------------------
# Color palette – 48 perceptually distinct colours (supports FDI tooth IDs)
# ---------------------------------------------------------------------------
_PALETTE = [
    "#e6194b", "#3cb44b", "#ffe119", "#4363d8", "#f58231",
    "#911eb4", "#42d4f4", "#f032e6", "#bfef45", "#fabed4",
    "#469990", "#dcbeff", "#9a6324", "#fffac8", "#800000",
    "#aaffc3", "#808000", "#ffd8b1", "#000075", "#a9a9a9",
    "#e6beff", "#1abc9c", "#aa6e28", "#800080", "#e74c3c",
    "#2ecc71", "#3498db", "#9b59b6", "#f39c12", "#1abc9c",
    "#d35400", "#c0392b", "#16a085", "#27ae60", "#2980b9",
    "#8e44ad", "#f1c40f", "#e67e22", "#ecf0f1", "#95a5a6",
    "#d4ac0d", "#1f618d", "#7d3c98", "#a93226", "#1e8449",
    "#2471a3", "#6c3483", "#cb4335",
]
BACKGROUND_COLOR = "#555555"


def label_color(label_id: int) -> str:
    if label_id == 0:
        return BACKGROUND_COLOR
    return _PALETTE[label_id % len(_PALETTE)]


def build_colormap(unique_labels: List[int]) -> Dict[int, str]:
    return {lid: label_color(lid) for lid in sorted(unique_labels)}


# ---------------------------------------------------------------------------
# OBJ parser
# ---------------------------------------------------------------------------
def parse_obj(filepath: str) -> Tuple[np.ndarray, np.ndarray]:
    """Return (vertices [N,3], faces [M,3]) from a Wavefront OBJ file."""
    vertices, faces = [], []
    with open(filepath, "r") as f:
        for line in f:
            parts = line.strip().split()
            if not parts:
                continue
            if parts[0] == "v" and len(parts) >= 4:
                vertices.append([float(parts[1]), float(parts[2]), float(parts[3])])
            elif parts[0] == "f":
                idx = [int(p.split("/")[0]) - 1 for p in parts[1:4]]
                faces.append(idx)
    return np.array(vertices, dtype=np.float64), np.array(faces, dtype=np.int32)


def compute_edges(faces: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """Return (unique_edges [E,2], face_edges [M,3]) from face array.

    Each edge is stored as (min_idx, max_idx) so duplicates collapse.
    face_edges maps each face to its 3 edge indices in unique_edges.
    """
    raw = np.vstack([
        np.sort(faces[:, [0, 1]], axis=1),
        np.sort(faces[:, [1, 2]], axis=1),
        np.sort(faces[:, [0, 2]], axis=1),
    ])
    unique_edges, inverse = np.unique(raw, axis=0, return_inverse=True)
    n_faces = len(faces)
    face_edges = inverse.reshape(3, n_faces).T
    return unique_edges, face_edges


def face_labels_from_vertices(vertex_labels: List[int], faces: np.ndarray) -> List[int]:
    """Majority-vote face label from its three vertex labels."""
    vl = np.array(vertex_labels)
    fl = []
    for a, b, c in faces:
        la, lb, lc = vl[a], vl[b], vl[c]
        if la == lb or la == lc:
            fl.append(int(la))
        elif lb == lc:
            fl.append(int(lb))
        else:
            fl.append(int(la))
    return fl


def edge_labels_from_vertices(
    vertex_labels: List[int], edges: np.ndarray
) -> Tuple[List[int], int]:
    """Label each edge.  Same label on both endpoints → that label, else -1 (boundary).

    Returns (edge_labels, boundary_count).
    """
    vl = np.array(vertex_labels)
    la = vl[edges[:, 0]]
    lb = vl[edges[:, 1]]
    labels = np.where(la == lb, la, -1).tolist()
    boundary = int(np.sum(la != lb))
    return labels, boundary


def compute_vertex_normals(vertices: np.ndarray, faces: np.ndarray) -> np.ndarray:
    normals = np.zeros_like(vertices)
    v0 = vertices[faces[:, 0]]
    v1 = vertices[faces[:, 1]]
    v2 = vertices[faces[:, 2]]
    face_normals = np.cross(v1 - v0, v2 - v0)
    for i in range(3):
        np.add.at(normals, faces[:, i], face_normals)
    norms = np.linalg.norm(normals, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return normals / norms


# ---------------------------------------------------------------------------
# LabelField
# ---------------------------------------------------------------------------
@dataclass
class LabelField:
    """Holds one set of labels (vertex / face / edge) for a sample."""

    label_type: str  # "vertex_labels" | "face_labels" | "edge_labels"
    labels: List[int] = field(default_factory=list)

    @property
    def unique_labels(self) -> List[int]:
        return sorted(set(self.labels))

    @property
    def class_counts(self) -> Dict[int, int]:
        counts: Dict[int, int] = {}
        for l in self.labels:
            counts[l] = counts.get(l, 0) + 1
        return dict(sorted(counts.items()))

    def to_dict(self) -> dict:
        return {
            "label_type": self.label_type,
            "labels": self.labels,
            "unique_labels": self.unique_labels,
            "class_counts": self.class_counts,
        }

    @staticmethod
    def from_json(filepath: str) -> LabelField:
        with open(filepath, "r") as f:
            data = json.load(f)
        for key in ("vertex_labels", "face_labels", "edge_labels"):
            if key in data:
                return LabelField(label_type=key, labels=data[key])
        raise ValueError(f"No recognised label key in {filepath}")


# ---------------------------------------------------------------------------
# Sample
# ---------------------------------------------------------------------------
class Sample:
    def __init__(self, mesh_path: str, *, name: Optional[str] = None):
        self.mesh_path = os.path.abspath(mesh_path)
        self.name = name or Path(mesh_path).stem
        self._vertices: Optional[np.ndarray] = None
        self._faces: Optional[np.ndarray] = None
        self._normals: Optional[np.ndarray] = None
        self._edges: Optional[np.ndarray] = None
        self._face_edges: Optional[np.ndarray] = None
        self.ground_truth: Optional[LabelField] = None
        self.predictions: Optional[LabelField] = None
        self.metadata: Dict[str, object] = {}

    def _ensure_loaded(self):
        if self._vertices is None:
            self._vertices, self._faces = parse_obj(self.mesh_path)
            self._normals = compute_vertex_normals(self._vertices, self._faces)
            self._edges, self._face_edges = compute_edges(self._faces)

    @property
    def vertices(self) -> np.ndarray:
        self._ensure_loaded()
        return self._vertices

    @property
    def faces(self) -> np.ndarray:
        self._ensure_loaded()
        return self._faces

    @property
    def normals(self) -> np.ndarray:
        self._ensure_loaded()
        return self._normals

    @property
    def edges(self) -> np.ndarray:
        self._ensure_loaded()
        return self._edges

    @property
    def num_vertices(self) -> int:
        return len(self.vertices)

    @property
    def num_faces(self) -> int:
        return len(self.faces)

    @property
    def num_edges(self) -> int:
        return len(self.edges)

    def set_ground_truth(self, label_field: LabelField):
        self.ground_truth = label_field

    def set_predictions(self, label_field: LabelField):
        self.predictions = label_field

    def load_labels(self, filepath: str, role: str = "ground_truth"):
        lf = LabelField.from_json(filepath)
        if role == "ground_truth":
            self.ground_truth = lf
        else:
            self.predictions = lf

    # ---- serialisation for API ----
    def mesh_to_dict(self) -> dict:
        verts = self.vertices
        center = verts.mean(axis=0)
        centered = verts - center
        scale = np.abs(centered).max()
        if scale == 0:
            scale = 1.0
        normalised = centered / scale

        V = int(len(verts))
        F = int(len(self.faces))
        E = int(len(self.edges))
        euler = V - E + F
        genus = max(0, (2 - euler) // 2)

        return {
            "vertices": normalised.tolist(),
            "faces": self.faces.tolist(),
            "edges": self.edges.tolist(),
            "normals": self.normals.tolist(),
            "vertex_count": V,
            "face_count": F,
            "edge_count": E,
            "euler_characteristic": euler,
            "genus": genus,
        }

    def summary_dict(self, idx: int) -> dict:
        self._ensure_loaded()
        d: dict = {
            "id": idx,
            "name": self.name,
            "vertex_count": int(len(self._vertices)),
            "face_count": int(len(self._faces)),
            "edge_count": int(len(self._edges)),
            "has_gt": self.ground_truth is not None,
            "has_pred": self.predictions is not None,
        }
        if self.ground_truth:
            d["gt_classes"] = len(self.ground_truth.unique_labels)
            d["gt_type"] = self.ground_truth.label_type
        if self.predictions:
            d["pred_classes"] = len(self.predictions.unique_labels)
            d["pred_type"] = self.predictions.label_type
        return d

    def _derived_labels(self, lf: Optional[LabelField]) -> dict:
        """Compute face & edge labels from a vertex-label field."""
        if lf is None or lf.label_type != "vertex_labels":
            return {}
        fl = face_labels_from_vertices(lf.labels, self._faces)
        el, boundary_count = edge_labels_from_vertices(lf.labels, self._edges)
        fl_field = LabelField(label_type="face_labels", labels=fl)
        el_field = LabelField(label_type="edge_labels", labels=el)
        return {
            "face_labels": fl_field.to_dict(),
            "edge_labels": el_field.to_dict(),
            "boundary_edge_count": boundary_count,
        }

    def detail_dict(self, idx: int) -> dict:
        d = self.summary_dict(idx)
        d["mesh"] = self.mesh_to_dict()
        if self.ground_truth:
            d["ground_truth"] = self.ground_truth.to_dict()
            d["gt_derived"] = self._derived_labels(self.ground_truth)
        if self.predictions:
            d["predictions"] = self.predictions.to_dict()
            d["pred_derived"] = self._derived_labels(self.predictions)
        all_labels: set = set()
        if self.ground_truth:
            all_labels.update(self.ground_truth.unique_labels)
        if self.predictions:
            all_labels.update(self.predictions.unique_labels)
        d["colormap"] = build_colormap(list(all_labels))
        d["colormap"][-1] = "#ffffff"
        if self.ground_truth and self.predictions:
            d["accuracy"] = self._compute_accuracy()
            d["full_metrics"] = self._compute_full_metrics()
        return d

    def _compute_accuracy(self) -> Optional[float]:
        if not self.ground_truth or not self.predictions:
            return None
        gt = np.array(self.ground_truth.labels)
        pr = np.array(self.predictions.labels)
        if len(gt) != len(pr):
            return None
        return float((gt == pr).mean())

    @staticmethod
    def _per_class_iou(gt: np.ndarray, pred: np.ndarray) -> Dict[int, float]:
        """Per-class IoU: intersection / union for each label present in GT or Pred."""
        labels = sorted(set(gt.tolist()) | set(pred.tolist()))
        result: Dict[int, float] = {}
        for lid in labels:
            if lid == -1:
                continue
            gt_mask = gt == lid
            pr_mask = pred == lid
            inter = int(np.sum(gt_mask & pr_mask))
            union = int(np.sum(gt_mask | pr_mask))
            result[lid] = inter / union if union > 0 else 0.0
        return result

    def _compute_full_metrics(self) -> Optional[dict]:
        """Compute vertex / face / edge level accuracy and per-class IoU."""
        if not self.ground_truth or not self.predictions:
            return None
        if self.ground_truth.label_type != "vertex_labels":
            return None
        if self.predictions.label_type != "vertex_labels":
            return None

        self._ensure_loaded()
        gt_v = np.array(self.ground_truth.labels)
        pr_v = np.array(self.predictions.labels)
        if len(gt_v) != len(pr_v):
            return None

        metrics: dict = {}

        # Vertex-level
        v_acc = float((gt_v == pr_v).mean())
        v_iou = self._per_class_iou(gt_v, pr_v)
        v_miou = float(np.mean(list(v_iou.values()))) if v_iou else 0.0
        metrics["vertex"] = {
            "accuracy": v_acc,
            "per_class_iou": {str(k): round(v, 4) for k, v in v_iou.items()},
            "mean_iou": round(v_miou, 4),
            "count": int(len(gt_v)),
        }

        # Face-level (derived)
        gt_fl = np.array(face_labels_from_vertices(self.ground_truth.labels, self._faces))
        pr_fl = np.array(face_labels_from_vertices(self.predictions.labels, self._faces))
        f_acc = float((gt_fl == pr_fl).mean())
        f_iou = self._per_class_iou(gt_fl, pr_fl)
        f_miou = float(np.mean(list(f_iou.values()))) if f_iou else 0.0
        metrics["face"] = {
            "accuracy": f_acc,
            "per_class_iou": {str(k): round(v, 4) for k, v in f_iou.items()},
            "mean_iou": round(f_miou, 4),
            "count": int(len(gt_fl)),
        }

        # Edge-level (derived, excluding boundary=-1 from IoU)
        gt_el = np.array(edge_labels_from_vertices(self.ground_truth.labels, self._edges)[0])
        pr_el = np.array(edge_labels_from_vertices(self.predictions.labels, self._edges)[0])
        mask = (gt_el != -1) | (pr_el != -1)
        if mask.any():
            e_acc = float((gt_el[mask] == pr_el[mask]).mean())
            e_iou = self._per_class_iou(gt_el[mask], pr_el[mask])
            e_miou = float(np.mean(list(e_iou.values()))) if e_iou else 0.0
        else:
            e_acc = 0.0
            e_iou = {}
            e_miou = 0.0
        metrics["edge"] = {
            "accuracy": e_acc,
            "per_class_iou": {str(k): round(v, 4) for k, v in e_iou.items()},
            "mean_iou": round(e_miou, 4),
            "count": int(mask.sum()),
        }

        return metrics


# ---------------------------------------------------------------------------
# Dataset
# ---------------------------------------------------------------------------
class Dataset:
    def __init__(self, name: str = "Untitled"):
        self.name = name
        self.samples: List[Sample] = []

    def __len__(self) -> int:
        return len(self.samples)

    def __getitem__(self, idx) -> Sample:
        return self.samples[idx]

    def add_sample(self, sample: Sample):
        self.samples.append(sample)

    def add_samples(self, samples: List[Sample]):
        self.samples.extend(samples)

    # ---- convenience loaders ----
    def load_from_directory(
        self,
        mesh_dir: str,
        label_dir: Optional[str] = None,
        mesh_ext: str = ".obj",
        label_ext: str = ".json",
        role: str = "ground_truth",
        max_samples: Optional[int] = None,
    ):
        """Load meshes and (optionally) sidecar label files from a directory."""
        mesh_dir = os.path.abspath(mesh_dir)
        label_dir = os.path.abspath(label_dir) if label_dir else mesh_dir

        mesh_files = sorted(
            f for f in os.listdir(mesh_dir) if f.endswith(mesh_ext)
        )
        if max_samples:
            mesh_files = mesh_files[:max_samples]

        for mf in mesh_files:
            stem = Path(mf).stem
            sample = Sample(os.path.join(mesh_dir, mf), name=stem)
            label_file = os.path.join(label_dir, stem + label_ext)
            if os.path.isfile(label_file):
                sample.load_labels(label_file, role=role)
            self.add_sample(sample)

    def add_predictions_from_directory(
        self,
        pred_dir: str,
        label_ext: str = ".json",
    ):
        """Attach prediction labels by matching filenames."""
        pred_dir = os.path.abspath(pred_dir)
        for sample in self.samples:
            pred_file = os.path.join(pred_dir, sample.name + label_ext)
            if os.path.isfile(pred_file):
                sample.load_labels(pred_file, role="predictions")

    # ---- dataset-level stats ----
    def stats(self) -> dict:
        vertex_counts = []
        face_counts = []
        all_gt_labels: set = set()
        all_pred_labels: set = set()
        accuracies = []

        for s in self.samples:
            vertex_counts.append(s.num_vertices)
            face_counts.append(s.num_faces)
            if s.ground_truth:
                all_gt_labels.update(s.ground_truth.unique_labels)
            if s.predictions:
                all_pred_labels.update(s.predictions.unique_labels)
            acc = s._compute_accuracy()
            if acc is not None:
                accuracies.append(acc)

        gt_class_totals: Dict[int, int] = {}
        for s in self.samples:
            if s.ground_truth:
                for k, v in s.ground_truth.class_counts.items():
                    gt_class_totals[k] = gt_class_totals.get(k, 0) + v

        return {
            "name": self.name,
            "num_samples": len(self.samples),
            "vertex_stats": {
                "min": int(min(vertex_counts)) if vertex_counts else 0,
                "max": int(max(vertex_counts)) if vertex_counts else 0,
                "mean": float(np.mean(vertex_counts)) if vertex_counts else 0,
            },
            "face_stats": {
                "min": int(min(face_counts)) if face_counts else 0,
                "max": int(max(face_counts)) if face_counts else 0,
                "mean": float(np.mean(face_counts)) if face_counts else 0,
            },
            "gt_classes": sorted(all_gt_labels),
            "pred_classes": sorted(all_pred_labels),
            "gt_class_distribution": dict(sorted(gt_class_totals.items())),
            "gt_colormap": build_colormap(list(all_gt_labels)),
            "accuracy": {
                "mean": float(np.mean(accuracies)) if accuracies else None,
                "min": float(min(accuracies)) if accuracies else None,
                "max": float(max(accuracies)) if accuracies else None,
                "per_sample": accuracies,
            },
        }

    def summary_list(self) -> List[dict]:
        return [s.summary_dict(i) for i, s in enumerate(self.samples)]
