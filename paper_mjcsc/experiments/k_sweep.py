"""K sweep for the label-transfer stage (Stage 5).

For each scan, Stages 1-4 of the pipeline (repair + largest component,
DBSCAN outlier removal, quadric decimation to 12,000 faces) are run once
with the authors' own functions. The labels of the simplified mesh are
then transferred with every variant below, and every variant is scored
against the ground-truth labels of the pre-decimation mesh C:

  variants: 1-NN; unweighted majority K-NN (K = 3, 5, 7, 9);
            inverse-distance weighted K-NN (K = 3, 5, 7, 9; K = 7 is the
            pipeline default). Ties are broken in favour of the nearest
            neighbour, as in transfer_labels_knn.

  measures (ground truth = labels of C, Stage 6 not applied):
    rt          round-trip agreement over all vertices of C (%)
    rt_boundary round-trip agreement over ground-truth boundary vertices
                of C, i.e. vertices with a mesh edge to a differently
                labelled vertex (%)
    miou        mean IoU over the classes present in C, after
                back-projection (%)
    agree_1nn   the published 'boundary accuracy': agreement with the
                label of the nearest original vertex on simplified
                vertices whose 5 nearest original vertices carry >= 2
                labels (%) -- reported to show that it favours 1-NN.

Usage:  python k_sweep.py [--n N] [--workers W] [--seed S]
        (--n 0 = all 1,800 scans)
"""
import argparse, csv, glob, io, os, random, sys, time, contextlib
from multiprocessing import Pool

import numpy as np
from scipy.spatial import cKDTree

ROOT = ("/home/amine-kassimi/Documents/amine/DOC/ultrasound_models_Newch/"
        "dental_arcs_preparation")
RAW = os.path.join(ROOT, "all_parts_data_from_web")
sys.path.insert(0, ROOT)
from dental_preparation_codes.mesh_utils import (  # noqa: E402
    load_mesh_and_labels, repair_mesh, remove_outliers, simplify_mesh)
from dental_preparation_codes.config import (  # noqa: E402
    LABELS_JSON_KEY, TARGET_FACES, EPS_RATIO, DBSCAN_MIN_SAMPLES)

KMAX, KB = 9, 5
VARIANTS = [("1-NN", 1, False)] + \
           [(f"KNN-unweighted-{k}", k, False) for k in (3, 5, 7, 9)] + \
           [(f"KNN-weighted-{k}", k, True) for k in (3, 5, 7, 9)]
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")


def vote(lab, dist, k, weighted):
    """Label per row from the k nearest neighbours; ties -> nearest."""
    lab, dist = lab[:, :k], dist[:, :k]
    if k == 1:
        return lab[:, 0]
    w = np.where(dist > 0, 1.0 / np.maximum(dist, 1e-300), 1e12) if weighted \
        else np.ones_like(dist)
    # tiny rank bonus so that ties go to the label of the nearest neighbour
    w = w + 1e-9 * (k - np.arange(k))[None, :]
    classes = np.unique(lab)
    score = np.stack([(w * (lab == c)).sum(1) for c in classes], 1)
    return classes[score.argmax(1)]


def evaluate(clean_v, clean_l, edges, simp_v, simp_l, nn_back, idx, ):
    pred = simp_l[nn_back]
    ok = pred == clean_l
    diff = clean_l[edges[:, 0]] != clean_l[edges[:, 1]]
    gt_bnd = np.zeros(len(clean_l), bool)
    gt_bnd[edges[diff, 0]] = True
    gt_bnd[edges[diff, 1]] = True
    ious = []
    for c in np.unique(clean_l):
        t, p = clean_l == c, pred == c
        ious.append((t & p).sum() / (t | p).sum())
    nb = idx[:, :KB]
    nbl = clean_l[nb]
    s_bnd = (nbl != nbl[:, :1]).any(1)
    agree = (simp_l[s_bnd] == clean_l[idx[s_bnd, 0]]).mean() * 100 if s_bnd.any() else 100.0
    return dict(rt=ok.mean() * 100,
                rt_boundary=ok[gt_bnd].mean() * 100 if gt_bnd.any() else float("nan"),
                miou=float(np.mean(ious)) * 100, agree_1nn=agree,
                n_gt_boundary=int(gt_bnd.sum()), n_simp_boundary=int(s_bnd.sum()))


def run_one(job):
    part, jaw, sid = job
    d = os.path.join(RAW, part, jaw, sid)
    obj, js = os.path.join(d, f"{sid}_{jaw}.obj"), os.path.join(d, f"{sid}_{jaw}.json")
    t0 = time.time()
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            mesh, labels = load_mesh_and_labels(obj, js, LABELS_JSON_KEY)
            mesh, labels = repair_mesh(mesh, labels)
            clean, clean_l = remove_outliers(mesh, labels, EPS_RATIO, DBSCAN_MIN_SAMPLES)
            simp = simplify_mesh(clean, TARGET_FACES)
        clean_v, simp_v = np.asarray(clean.vertices), np.asarray(simp.vertices)
        clean_l = np.asarray(clean_l)
        edges = np.asarray(clean.edges_unique)
        dist, idx = cKDTree(clean_v).query(simp_v, k=KMAX)
        lab = clean_l[idx]
        _, nn_back = cKDTree(simp_v).query(clean_v, k=1)
        rows = []
        for name, k, wt in VARIANTS:
            simp_l = vote(lab, dist, k, wt)
            m = evaluate(clean_v, clean_l, edges, simp_v, simp_l, nn_back, idx)
            rows.append(dict(part=part, jaw=jaw, sample=f"{sid}_{jaw}", variant=name, k=k,
                             weighted=wt, **m, n_clean=len(clean_v), n_simp=len(simp_v),
                             time_s=round(time.time() - t0, 2)))
        return rows
    except Exception as e:  # keep going, record the failure
        return [dict(part=part, jaw=jaw, sample=f"{sid}_{jaw}", variant="ERROR", error=repr(e))]


def jobs(n, seed):
    allj = []
    for p in sorted(glob.glob(os.path.join(RAW, "data_part_*"))):
        for jaw in ("upper", "lower"):
            for d in sorted(glob.glob(os.path.join(p, jaw, "*"))):
                allj.append((os.path.basename(p), jaw, os.path.basename(d)))
    if n:
        rnd = random.Random(seed)
        # stratified: same number from every partition and jaw
        per = max(1, n // 12)
        allj = [j for key in sorted({(a, b) for a, b, _ in allj})
                for j in rnd.sample([x for x in allj if x[:2] == key], per)]
    return allj


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=0)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", default="k_sweep_per_scan.csv")
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    J = jobs(a.n, a.seed)
    print(f"{len(J)} scans, {a.workers} workers", flush=True)
    fields = ["part", "jaw", "sample", "variant", "k", "weighted", "rt", "rt_boundary", "miou",
              "agree_1nn", "n_gt_boundary", "n_simp_boundary", "n_clean", "n_simp", "time_s", "error"]
    t0 = time.time()
    with open(os.path.join(OUT, a.out), "w", newline="") as fh, Pool(a.workers) as pool:
        w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for i, rows in enumerate(pool.imap_unordered(run_one, J), 1):
            w.writerows(rows); fh.flush()
            if i % 25 == 0 or i == len(J):
                print(f"{i}/{len(J)} scans, {time.time() - t0:.0f} s", flush=True)
