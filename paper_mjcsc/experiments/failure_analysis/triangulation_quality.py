"""Triangulation quality of the ORIGINAL meshes of the 38 scans that failed in the
automatic run vs 76 successful upper-jaw controls (same groups as failure_features.py):
non-uniform triangulation (remeshing / hole filling) and scanning density.
Usage: python triangulation_quality.py results/failure_features.csv OUT.csv"""
import json, os, sys
from multiprocessing import Pool
import numpy as np
import pandas as pd
import trimesh

RAW = "/home/amine-kassimi/Documents/amine/DOC/ultrasound_models_Newch/dental_arcs_preparation/all_parts_data_from_web"


def one(row):
    sid, jaw = row["sample"].rsplit("_", 1)
    d = os.path.join(RAW, row["part"], jaw, sid)
    m = trimesh.load(os.path.join(d, f"{row['sample']}.obj"), process=False, force="mesh")
    lab = np.asarray(json.load(open(os.path.join(d, f"{row['sample']}.json")))["labels"])
    a = m.area_faces
    e = np.linalg.norm(m.vertices[m.faces[:, [1, 2, 0]]] - m.vertices[m.faces], axis=2)   # 3 edges per face
    ratio = e.max(1) / np.maximum(e.min(1), 1e-12)                                       # edge-length ratio
    med = np.median(a)
    teeth_f = (lab[m.faces] != 0).all(1)
    gum_f = (lab[m.faces] == 0).all(1)
    return dict(sample=row["sample"], group=row["group"], n_faces=len(a),
                area_cv=a.std() / a.mean(), area_max_over_median=a.max() / med,
                big_tri_area_share=a[a > 20 * med].sum() / a.sum() * 100,      # surface in triangles > 20x median
                sliver_share=(ratio > 10).mean() * 100,                         # edge ratio > 10
                sliver_area_share=a[ratio > 10].sum() / a.sum() * 100,
                density_teeth=teeth_f.sum() / a[teeth_f].sum(),                 # faces per mm^2
                density_gingiva=gum_f.sum() / a[gum_f].sum(),
                gingiva_area_share=a[gum_f].sum() / a.sum() * 100,
                total_area=a.sum())


if __name__ == "__main__":
    rows = pd.read_csv(sys.argv[1])[["part", "sample", "group"]].to_dict("records")
    with Pool(6) as p:
        out = pd.DataFrame(p.map(one, rows))
    out["density_ratio"] = out.density_teeth / out.density_gingiva
    out.to_csv(sys.argv[2], index=False)
    from scipy.stats import mannwhitneyu
    cols = [c for c in out.columns if c not in ("sample", "group")]
    f, c = out[out.group == "fail"], out[out.group == "control"]
    print(f"{'measure':24s} {'fail median':>12s} {'control median':>15s} {'MWU p':>9s}")
    for k in cols:
        print(f"{k:24s} {f[k].median():12.3f} {c[k].median():15.3f} {mannwhitneyu(f[k], c[k]).pvalue:9.1e}")
