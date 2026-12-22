"""Build the final dataset tables after the ICP re-alignment of the 59 scans corrected in Blender.

final_batch_report.csv   per-scan report of the final dataset: the 1,741 automatic scans
                         (dentalARCS_data/batch_report.csv) + the 59 re-aligned scans
raw_vs_output_final.csv  metrics against the original scans for the final dataset
                         (automatic rows unchanged; the 59 rows recomputed on the re-aligned outputs)
The previous (centroid-aligned) metrics stay in raw_reference/results/raw_vs_output.csv."""
import os, sys
import pandas as pd

ROOT = "/home/amine-kassimi/Documents/amine/DOC/ultrasound_models_Newch/dental_arcs_preparation"
HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.join(HERE, "results"); os.makedirs(R, exist_ok=True)
REAL = os.path.join(HERE, "blender_treated", "realigned")
os.environ["RAW_VS_OUT_DIR"] = REAL
sys.path.insert(0, os.path.join(HERE, "raw_reference"))
import raw_vs_output as m                                      # noqa: E402  (reads RAW_VS_OUT_DIR)
from multiprocessing import Pool                               # noqa: E402

base = pd.read_csv(os.path.join(ROOT, "output_all_parts", "dentalARCS_data", "batch_report.csv"))
rep = pd.read_csv(os.path.join(HERE, "blender_treated", "results", "realigned_report.csv"))
assert (rep.status == "OK").all(), rep[rep.status != "OK"]
cols = list(base.columns)
final = pd.concat([base[~base["sample"].isin(rep["sample"])], rep[cols]]).sort_values(["part", "jaw", "sample"])
assert len(final) == 1800 and final["sample"].is_unique
final.to_csv(os.path.join(R, "final_batch_report.csv"), index=False)

rows = rep[["part", "jaw", "sample"]].to_dict("records")
with Pool(6) as p:
    new59 = pd.DataFrame(p.map(m.one, rows))
new59.to_csv(os.path.join(R, "raw_vs_output_realigned59.csv"), index=False)
old = pd.read_csv(os.path.join(HERE, "raw_reference", "results", "raw_vs_output.csv"))
fin = pd.concat([old[~old["sample"].isin(new59["sample"])], new59]).sort_values(["part", "jaw", "sample"])
assert len(fin) == 1800 and fin["sample"].is_unique and fin.get("error", pd.Series(dtype=str)).isna().all()
fin.to_csv(os.path.join(R, "raw_vs_output_final.csv"), index=False)
print("final_batch_report.csv, raw_vs_output_realigned59.csv, raw_vs_output_final.csv written")
