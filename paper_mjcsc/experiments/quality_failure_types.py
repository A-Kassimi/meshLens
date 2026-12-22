"""Failure types of the outputs that fail the quality gate (final dataset, files on disk).
Uses the same four checks as the pipeline (check_mesh_quality of the released code)."""
import contextlib, io, os, sys
import pandas as pd
import trimesh
sys.path.insert(0, "/home/amine-kassimi/Documents/amine/DOC/papers_writing_sep_13_25/BJD/SoftwareX_version/repository_meshLens")
from dental_prep.mesh_utils import check_mesh_quality

ROOT = "/home/amine-kassimi/Documents/amine/DOC/ultrasound_models_Newch/dental_arcs_preparation"
O = os.path.join(ROOT, "output_all_parts")
HERE = os.path.dirname(os.path.abspath(__file__))
rep = pd.read_csv(os.path.join(HERE, "results", "final_batch_report.csv"))
REAL = os.path.join(HERE, "blender_treated", "realigned")
T = set(pd.read_csv(os.path.join(HERE, "raw_reference", "results", "blender_edited_scans.csv"))["sample"])
rows = []
for r in rep[~rep.quality_passed.astype(bool)].itertuples():
    m = trimesh.load(os.path.join(REAL if r.sample in T else O, r.part, r.jaw, f"{r.sample}.obj"), process=False, force="mesh")
    with contextlib.redirect_stdout(io.StringIO()):
        q = check_mesh_quality(m)
    rows.append(dict(sample=r.sample, jaw=r.jaw, **{k: v for k, v in q.items() if not isinstance(v, (list, dict))}))
df = pd.DataFrame(rows)
df.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), "results", "quality_failure_types.csv"), index=False)
print(df.columns.tolist()); print(df.head(3).to_string())
