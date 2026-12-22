"""Where are the labels lost at tooth boundaries, in millimetres?

For every scan of the final dataset, each vertex of the original scan R takes the label of its
nearest vertex in the output mesh S (the round-trip measure of the paper, against the original
labels). For the vertices whose label changes, this script measures how far they lie from the
ground-truth label boundary of R, and it compares the boundary implied by the transferred labels
with the ground-truth boundary (ASSD and HD95, in mm).

Per scan:
  n_raw, wrong_share          % of raw vertices whose transferred label differs from the ground truth
  wrong_d_median / _p95 / _max distance (mm) of those vertices to the nearest ground-truth boundary vertex
  wrong_within_05 / _10 / _20 % of the wrong vertices within 0.5 / 1.0 / 2.0 mm of the ground-truth boundary
  bnd_assd, bnd_hd95          symmetric mean / 95th-percentile distance (mm) between the boundary vertices
                              of the transferred labelling and those of the ground truth (both on R)
  edge_raw_median, edge_out_median   median edge length (mm) of R and of S
  teeth_lost                  tooth classes of R absent from the transferred labelling
Usage: python boundary_distance.py OUT.csv [workers]
"""
import json, os, sys
from multiprocessing import Pool
import numpy as np, pandas as pd, trimesh
from scipy.spatial import cKDTree

ROOT = "/home/amine-kassimi/Documents/amine/DOC/3DTeethSeg22_original_vs_simplified"


def boundary(edges, lab):
    d = lab[edges[:, 0]] != lab[edges[:, 1]]
    b = np.zeros(len(lab), bool); b[edges[d, 0]] = True; b[edges[d, 1]] = True
    return b


def one(r):
    try:
        R = trimesh.load(f"{ROOT}/{r['original_mesh']}", process=False, force="mesh")
        S = trimesh.load(f"{ROOT}/{r['simplified_mesh']}", process=False, force="mesh")
        gt = np.asarray(json.load(open(f"{ROOT}/{r['original_labels']}"))["labels"])
        sl = np.asarray(json.load(open(f"{ROOT}/{r['simplified_labels']}"))["vertex_labels"])
        rv, sv = np.asarray(R.vertices), np.asarray(S.vertices)
        pred = sl[cKDTree(sv).query(rv)[1]]
        e = np.asarray(R.edges_unique)
        bg, bp = boundary(e, gt), boundary(e, pred)
        wrong = pred != gt
        tg = cKDTree(rv[bg])
        dw = tg.query(rv[wrong])[0] if wrong.any() else np.zeros(0)
        if bp.any():
            d1 = cKDTree(rv[bp]).query(rv[bg])[0]; d2 = tg.query(rv[bp])[0]; dd = np.concatenate([d1, d2])
            assd, hd95 = dd.mean(), np.percentile(dd, 95)
        else:
            assd = hd95 = np.nan
        el = lambda m: float(np.median(m.edges_unique_length))
        return dict(sample=r["sample"], jaw=r["jaw"], preparation=r["preparation"], n_raw=len(rv),
                    wrong_share=wrong.mean() * 100,
                    wrong_d_median=np.median(dw) if len(dw) else 0, wrong_d_p95=np.percentile(dw, 95) if len(dw) else 0,
                    wrong_d_max=dw.max() if len(dw) else 0,
                    wrong_within_05=(dw <= 0.5).mean() * 100 if len(dw) else 100,
                    wrong_within_10=(dw <= 1.0).mean() * 100 if len(dw) else 100,
                    wrong_within_20=(dw <= 2.0).mean() * 100 if len(dw) else 100,
                    bnd_assd=assd, bnd_hd95=hd95, edge_raw_median=el(R), edge_out_median=el(S),
                    teeth_lost=len(set(np.unique(gt[gt > 0])) - set(np.unique(pred[pred > 0]))))
    except Exception as ex:
        return dict(sample=r["sample"], error=repr(ex))


if __name__ == "__main__":
    m = pd.read_csv(f"{ROOT}/manifest.csv")
    rows = m.to_dict("records")
    res = []
    with Pool(int(sys.argv[2]) if len(sys.argv) > 2 else 8) as p:
        for i, x in enumerate(p.imap_unordered(one, rows, chunksize=4), 1):
            res.append(x)
            if i % 100 == 0 or i == len(rows):
                print(f"{i}/{len(rows)}", flush=True); pd.DataFrame(res).to_csv(sys.argv[1], index=False)
