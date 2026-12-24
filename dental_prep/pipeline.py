"""
pipeline.py
===========
Stage-tracked version of the preparation pipeline.

It calls the same functions, in the same order and with the same
parameters, as ``scripts/batch_prepare_all_parts.py`` (so outputs and the
``batch_report.csv`` columns are identical), but reports every stage of
every scan to a callback. The MeshLens platform and the ``meshlens
prepare`` command use it to show live progress, and every run writes a
per-stage log (``stage_log.csv``) next to ``batch_report.csv``.
"""

import contextlib
import csv
import glob
import io
import os
import time
from collections import Counter

import numpy as np

from dental_prep.config import (
    TARGET_FACES, KNN_K, EPS_RATIO, DBSCAN_MIN_SAMPLES,
    LABELS_JSON_KEY, OUTPUT_LABELS_KEY,
)
from dental_prep.mesh_utils import (
    load_mesh_and_labels, repair_mesh, check_mesh_quality,
    remove_outliers, simplify_mesh, transfer_labels_knn, save_mesh_and_labels,
)
from dental_prep.evaluate_labels import evaluate
from dental_prep.scripts.batch_prepare_all_parts import discover_samples

# (key, label shown to users)
STAGES = [
    ("load", "Load mesh + labels"),
    ("repair", "Stage 1-2: repair + largest component"),
    ("outliers", "Stage 3: DBSCAN outlier removal"),
    ("decimate", "Stage 4: quadric decimation"),
    ("transfer", "Stage 5: K-NN label transfer"),
    ("post_repair", "Stage 6: post-decimation repair"),
    ("quality", "Stage 6: quality gate"),
    ("save", "Save outputs"),
    ("evaluate", "Label agreement"),
]
STAGE_KEYS = [k for k, _ in STAGES]

REPORT_FIELDS = [
    "part", "jaw", "sample", "status",
    "raw_verts", "raw_faces", "final_verts", "final_faces",
    "quality_passed", "roundtrip_acc", "interior_acc", "boundary_acc",
    "time_s",
]
STAGE_LOG_FIELDS = ["part", "jaw", "sample", "stage", "status", "seconds",
                    "n_vertices", "n_faces", "detail"]


def _noop(*_args, **_kwargs):
    pass


def sample_name(mesh_path, json_path=None, label_source_mesh_path=None):
    """Output name of a scan, chosen exactly as in batch_prepare_all_parts."""
    name = os.path.splitext(os.path.basename(mesh_path))[0]
    if label_source_mesh_path:
        name = os.path.splitext(os.path.basename(label_source_mesh_path))[0]
    elif json_path:
        jname = os.path.splitext(os.path.basename(json_path))[0]
        if jname:
            name = jname
    return name


def process_scan(mesh_path, json_path, out_dir, target_faces=TARGET_FACES,
                 knn_k=KNN_K, label_source_mesh_path=None, on_stage=_noop,
                 quiet=True):
    """
    Run Stages 1-6 on one scan, save the outputs and evaluate them.

    ``on_stage(stage_key, status, info)`` is called with status
    ``"running"`` when a stage starts and ``"done"`` (or ``"failed"``) when
    it ends; ``info`` holds ``seconds``, ``n_vertices`` and ``n_faces`` of
    the mesh after the stage, and, for the quality gate, the check results.

    Returns the result dict written to ``batch_report.csv`` (plus
    ``label_counts``). Raises if a stage fails, after reporting it.
    """
    name = sample_name(mesh_path, json_path, label_source_mesh_path)
    out = io.StringIO()

    def run(key, fn, size_of=None):
        on_stage(key, "running", {})
        t = time.time()
        try:
            with (contextlib.redirect_stdout(out) if quiet else contextlib.nullcontext()):
                value = fn()
        except Exception as e:
            on_stage(key, "failed", {"seconds": time.time() - t, "detail": repr(e)})
            raise
        info = {"seconds": time.time() - t}
        if size_of is not None:
            m = size_of(value)
            info.update(n_vertices=len(m.vertices), n_faces=len(m.faces))
        on_stage(key, "done", info)
        return value

    t_start = time.time()
    mesh, labels = run("load", lambda: load_mesh_and_labels(
        mesh_path, json_path, LABELS_JSON_KEY,
        label_source_mesh_path=label_source_mesh_path, knn_k=knn_k),
        size_of=lambda v: v[0])
    n_verts_raw, n_faces_raw = len(mesh.vertices), len(mesh.faces)

    repaired_mesh, repaired_labels = run(
        "repair", lambda: repair_mesh(mesh, labels), size_of=lambda v: v[0])
    clean_mesh, clean_labels = run(
        "outliers", lambda: remove_outliers(repaired_mesh, repaired_labels,
                                            EPS_RATIO, DBSCAN_MIN_SAMPLES),
        size_of=lambda v: v[0])
    simp_mesh = run("decimate", lambda: simplify_mesh(clean_mesh, target_faces),
                    size_of=lambda v: v)
    simp_labels = run("transfer", lambda: transfer_labels_knn(
        clean_mesh, simp_mesh, clean_labels, k=knn_k))
    simp_mesh, simp_labels = run(
        "post_repair", lambda: repair_mesh(simp_mesh, simp_labels), size_of=lambda v: v[0])

    on_stage("quality", "running", {})
    t = time.time()
    with (contextlib.redirect_stdout(out) if quiet else contextlib.nullcontext()):
        quality = check_mesh_quality(simp_mesh, label=name)
    on_stage("quality", "done", {
        "seconds": time.time() - t, "passed": bool(quality["passed"]),
        "n_vertices": int(quality["n_vertices"]), "n_faces": int(quality["n_faces"]),
        "detail": (f"components={quality['n_components']}, "
                   f"consistent_normals={quality['consistent_normals']}, "
                   f"non_manifold_edges={quality['n_non_manifold_edges']}, "
                   f"degenerate_faces={quality['n_degenerate']}")})

    out_obj = os.path.join(out_dir, f"{name}.obj")
    out_json = os.path.join(out_dir, f"{name}.json")
    run("save", lambda: save_mesh_and_labels(simp_mesh, simp_labels, out_obj, out_json,
                                             OUTPUT_LABELS_KEY))

    res = run("evaluate", lambda: evaluate(
        np.asarray(clean_mesh.vertices), clean_labels,
        np.asarray(simp_mesh.vertices), simp_labels))

    return {
        "sample": name, "status": "OK",
        "raw_verts": n_verts_raw, "raw_faces": n_faces_raw,
        "final_verts": len(simp_mesh.vertices), "final_faces": len(simp_mesh.faces),
        "quality_passed": quality["passed"],
        "roundtrip_acc": res["roundtrip_accuracy"],
        "interior_acc": res["interior_accuracy"],
        "boundary_acc": res["boundary_accuracy"],
        "time_s": time.time() - t_start,
        "out_obj": out_obj, "out_json": out_json,
        "label_counts": Counter(simp_labels.tolist()),
    }


def list_scans(raw_dir, parts=None, jaws=("upper", "lower"), max_scans=None):
    """
    List the scans of a 3DTeethSeg-style tree
    (``raw_dir/data_part_*/{upper,lower}/...``), in the same order as
    batch_prepare_all_parts. Each item is a dict with part, jaw, mesh_path,
    json_path, label_source_mesh_path and name.
    """
    part_dirs = sorted(glob.glob(os.path.join(raw_dir, "data_part_*")))
    if parts:
        wanted = {f"data_part_{p}" for p in parts}
        part_dirs = [d for d in part_dirs if os.path.basename(d) in wanted]
    scans = []
    for part_dir in part_dirs:
        for jaw in jaws:
            jaw_dir = os.path.join(part_dir, jaw)
            if not os.path.isdir(jaw_dir):
                continue
            for mesh_p, json_p, obj_p in discover_samples(jaw_dir):
                scans.append(dict(part=os.path.basename(part_dir), jaw=jaw,
                                  mesh_path=mesh_p, json_path=json_p,
                                  label_source_mesh_path=obj_p,
                                  name=sample_name(mesh_p, json_p, obj_p)))
    return scans[:max_scans] if max_scans else scans


def run_dataset(raw_dir, out_dir, parts=None, jaws=("upper", "lower"),
                target_faces=TARGET_FACES, knn_k=KNN_K, max_scans=None,
                on_scan_start=_noop, on_stage=_noop, on_scan_end=_noop,
                should_stop=lambda: False):
    """
    Process every scan of a 3DTeethSeg-style tree with stage tracking.

    Writes ``batch_report.csv`` (same columns as batch_prepare_all_parts)
    and ``stage_log.csv`` (one row per scan and stage) to ``out_dir``,
    updating both after every scan so that a run can be followed or
    resumed. Callbacks: ``on_scan_start(index, scan)``,
    ``on_stage(index, scan, stage_key, status, info)`` and
    ``on_scan_end(index, scan, result)``. ``should_stop()`` is checked
    between scans.
    """
    scans = list_scans(raw_dir, parts, jaws, max_scans)
    os.makedirs(out_dir, exist_ok=True)
    report_path = os.path.join(out_dir, "batch_report.csv")
    log_path = os.path.join(out_dir, "stage_log.csv")
    results = []
    with open(report_path, "w", newline="") as rep, open(log_path, "w", newline="") as log:
        rep_w = csv.DictWriter(rep, fieldnames=REPORT_FIELDS, extrasaction="ignore")
        log_w = csv.DictWriter(log, fieldnames=STAGE_LOG_FIELDS, extrasaction="ignore")
        rep_w.writeheader(); log_w.writeheader()
        for i, scan in enumerate(scans):
            if should_stop():
                break
            on_scan_start(i, scan)
            scan_out = os.path.join(out_dir, scan["part"], scan["jaw"])
            os.makedirs(scan_out, exist_ok=True)

            def stage_cb(key, status, info, _i=i, _scan=scan):
                on_stage(_i, _scan, key, status, info)
                if status in ("done", "failed"):
                    log_w.writerow(dict(part=_scan["part"], jaw=_scan["jaw"], sample=_scan["name"],
                                        stage=key, status=status,
                                        seconds=round(info.get("seconds", 0.0), 4),
                                        n_vertices=info.get("n_vertices", ""),
                                        n_faces=info.get("n_faces", ""),
                                        detail=info.get("detail", "")))
            t0 = time.time()
            try:
                result = process_scan(scan["mesh_path"], scan["json_path"], scan_out,
                                      target_faces, knn_k, scan["label_source_mesh_path"],
                                      on_stage=stage_cb)
            except Exception as e:  # same behaviour as the batch script: record and continue
                result = {"sample": scan["name"], "status": f"ERROR: {e}",
                          "raw_verts": 0, "raw_faces": 0, "final_verts": 0, "final_faces": 0,
                          "quality_passed": False, "roundtrip_acc": 0, "interior_acc": 0,
                          "boundary_acc": 0, "time_s": time.time() - t0,
                          "label_counts": Counter()}
            result.update(part=scan["part"], jaw=scan["jaw"])
            rep_w.writerow(result); rep.flush(); log.flush()
            results.append(result)
            on_scan_end(i, scan, result)
    return results
