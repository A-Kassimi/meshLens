"""Compare decimation variants on given scans: default (as published), lower aggression,
and two-pass decimation. Reports faces, surface deviation, largest/median face area and
round-trip agreement with the published K = 7 weighted label transfer."""
import contextlib, io, os, sys
import numpy as np
from scipy.spatial import cKDTree

sys.path.insert(0, "/home/amine-kassimi/Documents/amine/DOC/papers_writing_sep_13_25/BJD/SoftwareX_version/repository_meshLens")
from dental_prep.mesh_utils import load_mesh_and_labels, repair_mesh, remove_outliers, transfer_labels_knn
from dental_prep.config import LABELS_JSON_KEY, TARGET_FACES, EPS_RATIO, DBSCAN_MIN_SAMPLES, KNN_K

RAW = "/home/amine-kassimi/Documents/amine/DOC/ultrasound_models_Newch/dental_arcs_preparation/all_parts_data_from_web"

VARIANTS = {
    "default": lambda c: c.simplify_quadric_decimation(face_count=TARGET_FACES),
    "aggr3": lambda c: c.simplify_quadric_decimation(face_count=TARGET_FACES, aggression=3),
    "twopass": lambda c: (c.simplify_quadric_decimation(face_count=60000) if len(c.faces) > 60000 else c)
                          .simplify_quadric_decimation(face_count=TARGET_FACES),
}


def clean(part, sample):
    sid, jaw = sample.rsplit("_", 1)
    d = os.path.join(RAW, part, jaw, sid)
    with contextlib.redirect_stdout(io.StringIO()):
        m, lab = load_mesh_and_labels(os.path.join(d, f"{sid}_{jaw}.obj"), os.path.join(d, f"{sid}_{jaw}.json"), LABELS_JSON_KEY)
        m, lab = repair_mesh(m, lab)
        c, cl = remove_outliers(m, lab, EPS_RATIO, DBSCAN_MIN_SAMPLES)
    return c, np.asarray(cl)


def score(c, cl, s):
    with contextlib.redirect_stdout(io.StringIO()):
        sl = np.asarray(transfer_labels_knn(c, s, cl, k=KNN_K))
    cv, sv = np.asarray(c.vertices), np.asarray(s.vertices)
    d_cs, nn = cKDTree(sv).query(cv)
    rt = (sl[nn] == cl).mean() * 100
    sa = s.area_faces
    return dict(faces=len(s.faces), dev_mean=d_cs.mean(), area_ratio=sa.max() / np.median(sa), rt=rt)


if __name__ == "__main__":
    for arg in sys.argv[1:]:
        part, sample = arg.split(":")
        c, cl = clean(part, sample)
        for name, fn in VARIANTS.items():
            r = score(c, cl, fn(c))
            print(f"{sample:16s} {name:8s} faces={r['faces']:6d} dev={r['dev_mean']:.3f} "
                  f"area_ratio={r['area_ratio']:9.1f} rt={r['rt']:.2f}", flush=True)
