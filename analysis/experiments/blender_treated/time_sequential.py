"""Sequential timing of the ICP-aligned pipeline on a sample of the corrected scans
(one scan at a time, nothing else running), to compare with the automatic scans."""
import contextlib, glob, io, os, sys, time
import pandas as pd
import realign_icp as ri
from dental_prep.pipeline import process_scan
jobs = ri.edited_scans()[::7]
rows = []
for part, jaw, sample in jobs:
    sid = sample.rsplit("_", 1)[0]; d = os.path.join(ri.EDIT, part, jaw, sid)
    stl = glob.glob(os.path.join(d, "*.stl"))[0]
    obj = sorted(f for f in glob.glob(os.path.join(d, "*.obj")) if "_m." not in os.path.basename(f))[0]
    js = sorted(glob.glob(os.path.join(d, "*.json")))[0]
    out = os.path.join(os.environ["TMPDIR_SEQ"], part, jaw); os.makedirs(out, exist_ok=True)
    t = time.time()
    with contextlib.redirect_stdout(io.StringIO()):
        process_scan(stl, js, out, label_source_mesh_path=obj)
    rows.append(dict(sample=sample, seq_time_s=time.time() - t)); print(sample, round(rows[-1]["seq_time_s"], 1), flush=True)
df = pd.DataFrame(rows); df.to_csv(os.path.join(ri.HERE, "results", "time_sequential.csv"), index=False)
print("mean %.2f ± %.2f s over %d scans" % (df.seq_time_s.mean(), df.seq_time_s.std(), len(df)))
