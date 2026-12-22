"""Label and geometry measures of the pipeline outputs against the ORIGINAL (raw) scans.

The measures in the paper use as reference the mesh C after Stages 1-3, so geometry
removed by repair, component filtering and DBSCAN is never counted. Here every output
mesh S on disk is compared with the raw scan R as distributed (vertices and labels).

Per scan:
  rt_raw            % of raw vertices whose nearest S vertex carries the same label
  rt_raw_teeth      the same, over raw tooth vertices (label != 0)
  rt_raw_gingiva    the same, over raw gingiva vertices (label == 0)
  rt_raw_boundary   the same, over raw ground-truth boundary vertices
                    (joined by an edge to a vertex with a different label)
  miou_raw          mean IoU over the classes present in R, after back-projection
  n_teeth_raw / n_teeth_out / n_teeth_lost   tooth classes in R, in S, absent from S
  fwd_agree         % of S vertices whose label equals the label of the nearest raw vertex
  dist_mean / dist_p95 / dist_max  distance (mm) from each raw vertex to the surface of S,
                    approximated with a dense uniform sample of S (SAMPLES points)
  removed_share     % of raw vertices farther than 1 mm from S (geometry removed)
  removed_teeth_share / removed_gingiva_share   the same, within teeth / gingiva
Usage: python raw_vs_output.py OUT.csv [workers]
"""
import json, os, sys
from multiprocessing import Pool
import numpy as np
import pandas as pd
import trimesh
from scipy.spatial import cKDTree

ROOT = "/home/amine-kassimi/Documents/amine/DOC/ultrasound_models_Newch/dental_arcs_preparation"
RAW = os.path.join(ROOT, "all_parts_data_from_web")
OUT = os.environ.get("RAW_VS_OUT_DIR", os.path.join(ROOT, "output_all_parts"))   # folder with the output meshes
SAMPLES = 400_000
REMOVED_MM = 1.0


def load(obj, js, key):
    m = trimesh.load(obj, process=False, force="mesh")
    lab = np.asarray(json.load(open(js))[key])
    if len(lab) != len(m.vertices):
        raise ValueError(f"{len(lab)} labels for {len(m.vertices)} vertices in {obj}")
    return m, lab


def one(row):
    part, jaw, sample = row["part"], row["jaw"], row["sample"]
    sid = sample.rsplit("_", 1)[0]
    try:
        r, rl = load(os.path.join(RAW, part, jaw, sid, f"{sample}.obj"),
                     os.path.join(RAW, part, jaw, sid, f"{sample}.json"), "labels")
        s, sl = load(os.path.join(OUT, part, jaw, f"{sample}.obj"),
                     os.path.join(OUT, part, jaw, f"{sample}.json"), "vertex_labels")
        rv, sv = np.asarray(r.vertices), np.asarray(s.vertices)

        # labels: raw -> nearest output vertex (round trip) and output -> nearest raw vertex
        _, nn = cKDTree(sv).query(rv)
        pred = sl[nn]
        ok = pred == rl
        teeth = rl != 0
        e = np.asarray(r.edges_unique)
        diff = rl[e[:, 0]] != rl[e[:, 1]]
        bnd = np.zeros(len(rl), bool); bnd[e[diff, 0]] = True; bnd[e[diff, 1]] = True
        ious = [((rl == c) & (pred == c)).sum() / ((rl == c) | (pred == c)).sum() for c in np.unique(rl)]
        _, nn_f = cKDTree(rv).query(sv)
        fwd = (sl == rl[nn_f]).mean() * 100

        # geometry: raw vertex -> surface of S (dense uniform sample)
        pts, _ = trimesh.sample.sample_surface(s, SAMPLES, seed=0)
        d, _ = cKDTree(np.vstack([pts, sv])).query(rv)
        far = d > REMOVED_MM

        t_raw = set(np.unique(rl[teeth]).tolist()); t_out = set(np.unique(sl[sl != 0]).tolist())
        return dict(part=part, jaw=jaw, sample=sample, n_raw=len(rv), n_out=len(sv),
                    rt_raw=ok.mean() * 100,
                    rt_raw_teeth=ok[teeth].mean() * 100 if teeth.any() else np.nan,
                    rt_raw_gingiva=ok[~teeth].mean() * 100 if (~teeth).any() else np.nan,
                    rt_raw_boundary=ok[bnd].mean() * 100 if bnd.any() else np.nan,
                    miou_raw=float(np.mean(ious)) * 100,
                    n_teeth_raw=len(t_raw), n_teeth_out=len(t_out), n_teeth_lost=len(t_raw - t_out),
                    fwd_agree=fwd,
                    dist_mean=d.mean(), dist_p95=np.percentile(d, 95), dist_max=d.max(),
                    removed_share=far.mean() * 100,
                    removed_teeth_share=far[teeth].mean() * 100 if teeth.any() else np.nan,
                    removed_gingiva_share=far[~teeth].mean() * 100 if (~teeth).any() else np.nan)
    except Exception as ex:
        return dict(part=part, jaw=jaw, sample=sample, error=repr(ex))


if __name__ == "__main__":
    rep = pd.read_csv(os.path.join(OUT, "batch_report.csv"))
    rows = rep[["part", "jaw", "sample"]].to_dict("records")
    workers = int(sys.argv[2]) if len(sys.argv) > 2 else 8
    res = []
    with Pool(workers) as p:
        for i, r in enumerate(p.imap_unordered(one, rows, chunksize=4), 1):
            res.append(r)
            if i % 100 == 0 or i == len(rows):
                print(f"{i}/{len(rows)}", flush=True)
                pd.DataFrame(res).to_csv(sys.argv[1], index=False)
    pd.DataFrame(res).to_csv(sys.argv[1], index=False)
