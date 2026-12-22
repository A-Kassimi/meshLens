"""Re-run the scans corrected in Blender with an ICP-refined alignment.

The pipeline returns an edited mesh (STL exported from Blender) to the frame of the
original scan by the axis change (x, y, z) -> (x, z, -y) followed by centroid matching.
Deleting gingiva moves the centroid, so this leaves an offset of about 1.6 mm. Here the
same alignment is followed by a rigid ICP refinement (translation and rotation) of the
edited mesh onto the original scan before the labels are transferred; every other step
is the unchanged released pipeline (Stages 1-6, same configuration).

Outputs: realigned/<part>/<jaw>/<sample>.obj|json, results/realigned_report.csv
Usage: python realign_icp.py [workers]"""
import contextlib, glob, io, os, sys, time
from multiprocessing import Pool
import numpy as np
import pandas as pd
import trimesh

sys.path.insert(0, "/home/amine-kassimi/Documents/amine/DOC/papers_writing_sep_13_25/BJD/SoftwareX_version/repository_meshLens")
import dental_prep.mesh_utils as mu
from dental_prep.pipeline import process_scan

ROOT = "/home/amine-kassimi/Documents/amine/DOC/ultrasound_models_Newch/dental_arcs_preparation"
EDIT = os.path.join(ROOT, "output_all_parts", "dentalARCS_data", "new_data_to_refine")
HERE = os.path.dirname(os.path.abspath(__file__))
_centroid_align = mu.align_mesh_to_reference
STATS = {}


def align_with_icp(mesh, reference_mesh):
    out = _centroid_align(mesh, reference_mesh)                      # axis change + centroid matching
    rng = np.random.default_rng(0)
    v = np.asarray(out.vertices)
    src = v[rng.choice(len(v), min(60_000, len(v)), replace=False)]
    dst, _ = trimesh.sample.sample_surface(reference_mesh, 300_000, seed=0)
    T, _, cost = trimesh.registration.icp(src, dst, max_iterations=60, threshold=1e-6,
                                          reflection=False, translation=True, scale=False)
    out.apply_transform(T)
    STATS["icp_translation_mm"] = float(np.linalg.norm(T[:3, 3]))
    return out


mu.align_mesh_to_reference = align_with_icp                           # used by load_mesh_and_labels


def one(args):
    part, jaw, sample = args
    sid = sample.rsplit("_", 1)[0]
    d = os.path.join(EDIT, part, jaw, sid)
    stl = glob.glob(os.path.join(d, "*.stl"))[0]
    obj = sorted(f for f in glob.glob(os.path.join(d, "*.obj")) if "_m." not in os.path.basename(f))[0]
    js = sorted(glob.glob(os.path.join(d, "*.json")))[0]
    out = os.path.join(HERE, "realigned", part, jaw)
    os.makedirs(out, exist_ok=True)
    STATS.clear()
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            r = process_scan(stl, js, out, label_source_mesh_path=obj)
        row = dict(part=part, jaw=jaw, sample=sample, status=r.get("status", "OK"),
                   raw_verts=r["raw_verts"], raw_faces=r["raw_faces"], final_verts=r["final_verts"],
                   final_faces=r["final_faces"], quality_passed=r["quality_passed"],
                   roundtrip_acc=r["roundtrip_acc"], interior_acc=r["interior_acc"],
                   boundary_acc=r["boundary_acc"], time_s=r["time_s"], icp_translation_mm=STATS.get("icp_translation_mm"))
    except Exception as e:
        row = dict(part=part, jaw=jaw, sample=sample, status=f"ERROR: {e!r}")
    return row


def edited_scans():
    S = pd.read_csv(os.path.join(HERE, "..", "raw_reference", "results", "blender_edited_scans.csv"))["sample"]
    rep = pd.read_csv(os.path.join(ROOT, "output_all_parts", "dentalARCS_data", "batch_report.csv")).set_index("sample")
    return [(rep.loc[s, "part"], rep.loc[s, "jaw"], s) for s in S]


if __name__ == "__main__":
    jobs = edited_scans()
    if len(sys.argv) > 2 and sys.argv[2] == "test":
        jobs = [j for j in jobs if j[2] == "014996KX_upper"]
    os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
    rows = []
    with Pool(int(sys.argv[1]) if len(sys.argv) > 1 else 6) as p:
        for i, r in enumerate(p.imap_unordered(one, jobs), 1):
            rows.append(r)
            pd.DataFrame(rows).to_csv(os.path.join(HERE, "results", "realigned_report.csv" if len(jobs) > 1 else "realigned_test.csv"), index=False)
            if i % 10 == 0 or i == len(jobs):
                print(f"{i}/{len(jobs)}", flush=True)
    print(pd.DataFrame(rows)[["sample", "status", "final_faces", "quality_passed", "roundtrip_acc", "boundary_acc", "time_s", "icp_translation_mm"]].head(5).to_string())
