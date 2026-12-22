"""Raw-mesh features of the 38 failing upper-jaw scans (round-trip < 90 %) vs a random
control group of successful upper-jaw scans, to look for the cause of the failure."""
import json, os, sys, random
from multiprocessing import Pool
import numpy as np
import pandas as pd
import trimesh

ROOT = "/home/amine-kassimi/Documents/amine/DOC/ultrasound_models_Newch/dental_arcs_preparation"
RAW = os.path.join(ROOT, "all_parts_data_from_web")
REP = os.path.join(ROOT, "output_all_parts", "batch_report.csv")


def feats(row):
    part, sample = row["part"], row["sample"]
    sid, jaw = sample.rsplit("_", 1)
    d = os.path.join(RAW, part, jaw, sid)
    try:
        m = trimesh.load(os.path.join(d, f"{sid}_{jaw}.obj"), process=False, force="mesh")
        lab = np.asarray(json.load(open(os.path.join(d, f"{sid}_{jaw}.json")))["labels"])
        v, f = np.asarray(m.vertices), np.asarray(m.faces)
        tooth_v = lab != 0
        face_tooth = tooth_v[f].all(1)
        area = m.area_faces
        e = m.edges_unique
        el = np.linalg.norm(v[e[:, 0]] - v[e[:, 1]], axis=1)
        et = tooth_v[e].all(1); eg = (~tooth_v[e]).all(1)
        comps = trimesh.graph.connected_components(m.face_adjacency, nodes=np.arange(len(f)), min_len=1)
        sizes = sorted((len(c) for c in comps), reverse=True)
        # edges used by exactly one face (open boundary) and by > 2 faces (non-manifold)
        cnt = np.bincount(m.edges_unique_inverse, minlength=len(e))
        ext = v.max(0) - v.min(0)
        uniq = len(np.unique(np.round(v, 6), axis=0))
        return dict(part=part, sample=sample, n_v=len(v), n_f=len(f),
                    tooth_v_share=tooth_v.mean() * 100,
                    tooth_area_share=area[face_tooth].sum() / area.sum() * 100,
                    edge_len_tooth=np.median(el[et]) if et.any() else np.nan,
                    edge_len_ging=np.median(el[eg]) if eg.any() else np.nan,
                    n_components=len(sizes), largest_comp_share=sizes[0] / len(f) * 100,
                    boundary_edges=int((cnt == 1).sum()), nonmanifold_edges=int((cnt > 2).sum()),
                    dup_vertices=len(v) - uniq,
                    ext_x=ext[0], ext_y=ext[1], ext_z=ext[2], area_total=area.sum())
    except Exception as ex:
        return dict(part=part, sample=sample, error=repr(ex))


if __name__ == "__main__":
    rep = pd.read_csv(REP)
    up = rep[rep.jaw == "upper"]
    fail = up[up.roundtrip_acc < 90]
    ok = up[up.roundtrip_acc >= 90].sample(n=2 * len(fail), random_state=0)
    rows = [dict(r, group="fail") for r in fail.to_dict("records")] + \
           [dict(r, group="control") for r in ok.to_dict("records")]
    with Pool(int(sys.argv[2]) if len(sys.argv) > 2 else 3) as p:
        out = p.map(feats, rows)
    df = pd.DataFrame(out)
    df = df.merge(pd.DataFrame(rows)[["sample", "group", "raw_faces", "final_faces", "roundtrip_acc", "boundary_acc"]], on="sample")
    df.to_csv(sys.argv[1], index=False)
    print(df.groupby("group").median(numeric_only=True).T.to_string())
