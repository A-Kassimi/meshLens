"""Effect of the manual Blender correction on the input meshes of the 61 treated scans.

The edited mesh B (STL exported from Blender) is in Blender's axis convention. The
pipeline brings it back to the frame of the original scan R with an axis remap
(x, y, z) -> (x, z, -y) and centroid matching (align_mesh_to_reference), then transfers
the labels of R to B by K-NN. Here, for every treated scan:
  1. B is aligned exactly as the pipeline does (pipeline alignment);
  2. the residual misalignment is estimated by a rigid ICP refinement of that
     alignment (translation and rotation it still needs);
  3. after ICP, the geometric effect of the edit is measured: share of R farther than
     1 mm from B (removed), within teeth and gingiva, and share of B farther than
     1 mm from R (added), together with size and area changes.
Usage: python blender_edit_effect.py OUT.csv [workers]"""
import glob, json, os, sys
from multiprocessing import Pool
import numpy as np
import pandas as pd
import trimesh
from scipy.spatial import cKDTree

ROOT = "/home/amine-kassimi/Documents/amine/DOC/ultrasound_models_Newch/dental_arcs_preparation"
RAW = os.path.join(ROOT, "all_parts_data_from_web")
EDIT = os.path.join(ROOT, "output_all_parts", "dentalARCS_data", "new_data_to_refine")
sys.path.insert(0, "/home/amine-kassimi/Documents/amine/DOC/papers_writing_sep_13_25/BJD/SoftwareX_version/repository_meshLens")
from dental_prep.mesh_utils import align_mesh_to_reference  # same function as the refined run


def dist_to_surface(points, mesh, n=300_000):
    pts, _ = trimesh.sample.sample_surface(mesh, n, seed=0)
    return cKDTree(np.vstack([pts, mesh.vertices])).query(points)[0]


def one(sample):
    sid, jaw = sample.rsplit("_", 1)
    try:
        part = [p for p in sorted(os.listdir(EDIT)) if os.path.isdir(os.path.join(EDIT, p, jaw, sid))][0]
        r = trimesh.load(os.path.join(RAW, part, jaw, sid, f"{sample}.obj"), process=False, force="mesh")
        rl = np.asarray(json.load(open(os.path.join(RAW, part, jaw, sid, f"{sample}.json")))["labels"])
        b = trimesh.load(glob.glob(os.path.join(EDIT, part, jaw, sid, "*.stl"))[0], process=False, force="mesh")
        b.merge_vertices(); b.remove_unreferenced_vertices()
        b = align_mesh_to_reference(b, r)                       # pipeline alignment
        rv = np.asarray(r.vertices)
        d_pipe = dist_to_surface(rv, b)
        # rigid ICP refinement of the pipeline alignment (B onto R)
        rng = np.random.default_rng(0)
        src = np.asarray(b.vertices)[rng.choice(len(b.vertices), min(60_000, len(b.vertices)), replace=False)]
        dst, _ = trimesh.sample.sample_surface(r, 300_000, seed=0)
        T, _, _ = trimesh.registration.icp(src, dst, max_iterations=60, threshold=1e-6,
                                           reflection=False, translation=True, scale=False)
        ang = np.degrees(np.arccos(np.clip((np.trace(T[:3, :3]) - 1) / 2, -1, 1)))
        bi = b.copy(); bi.apply_transform(T)
        d_icp = dist_to_surface(rv, bi)
        d_add = dist_to_surface(np.asarray(bi.vertices), r)
        teeth = rl != 0
        return dict(sample=sample, part=part, jaw=jaw,
                    raw_v=len(r.vertices), raw_f=len(r.faces), edit_v=len(b.vertices), edit_f=len(b.faces),
                    face_ratio=len(b.faces) / len(r.faces) * 100, area_ratio=b.area / r.area * 100,
                    pipe_median_dist=np.median(d_pipe), pipe_far=(d_pipe > 1).mean() * 100,
                    pipe_teeth_far=(d_pipe[teeth] > 1).mean() * 100,
                    icp_translation=np.linalg.norm(T[:3, 3]), icp_rotation_deg=ang,
                    removed=(d_icp > 1).mean() * 100, removed_teeth=(d_icp[teeth] > 1).mean() * 100,
                    removed_gingiva=(d_icp[~teeth] > 1).mean() * 100, added=(d_add > 1).mean() * 100,
                    icp_median_dist=np.median(d_icp))
    except Exception as e:
        return dict(sample=sample, error=repr(e))


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    S = pd.read_csv(os.path.join(here, "..", "raw_reference", "results", "blender_treated_scans.csv"))["sample"].tolist()
    res = []
    with Pool(int(sys.argv[2]) if len(sys.argv) > 2 else 6) as p:
        for i, r in enumerate(p.imap_unordered(one, S), 1):
            res.append(r)
            pd.DataFrame(res).to_csv(sys.argv[1], index=False)
            if i % 10 == 0 or i == len(S):
                print(f"{i}/{len(S)}", flush=True)
    out = pd.DataFrame(res)
    print(out.describe().round(2).T.to_string())
    if "error" in out:
        print(out[out.error.notna()][["sample", "error"]].to_string())
