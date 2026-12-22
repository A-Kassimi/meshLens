"""Build the organised dataset folder: original scans and final simplified meshes with the
same path structure, the Blender-edited inputs of the 59 corrected scans, the reports and
one integrated manifest.

Files are HARD-LINKED (same filesystem, no extra disk space); a copy is made if linking fails.
Final simplified version of a scan = automatic output (1,741 scans) or the ICP-registered
output of the manual correction (59 scans, experiments/blender_treated/realigned).

Usage: python build_dataset_folder.py
"""
import glob, os, shutil, sys
import pandas as pd

ROOT = "/home/amine-kassimi/Documents/amine/DOC/ultrasound_models_Newch/dental_arcs_preparation"
RAW = f"{ROOT}/all_parts_data_from_web"
AUTO = f"{ROOT}/output_all_parts"
EDIT = f"{AUTO}/dentalARCS_data/new_data_to_refine"
HERE = os.path.dirname(os.path.abspath(__file__))
REAL = f"{HERE}/blender_treated/realigned"
NEW = "/home/amine-kassimi/Documents/amine/DOC/3DTeethSeg22_original_vs_simplified"

stats = {"linked": 0, "copied": 0, "existing": 0}


def place(src, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if os.path.exists(dst):
        stats["existing"] += 1
        return
    try:
        os.link(src, dst); stats["linked"] += 1
    except OSError:
        shutil.copy2(src, dst); stats["copied"] += 1


final = pd.read_csv(f"{HERE}/results/final_batch_report.csv")
auto = pd.read_csv(f"{AUTO}/batch_report.csv").set_index("sample")        # automatic run: original sizes
raw = pd.read_csv(f"{HERE}/results/raw_vs_output_final.csv").set_index("sample")
T = set(pd.read_csv(f"{HERE}/raw_reference/results/blender_edited_scans.csv")["sample"])

rows = []
for r in final.sort_values(["part", "jaw", "sample"]).itertuples():
    sid = r.sample.rsplit("_", 1)[0]; ed = r.sample in T
    rel = f"{r.part}/{r.jaw}/{sid}"
    o_obj, o_json = f"original/{rel}/{r.sample}.obj", f"original/{rel}/{r.sample}.json"
    s_obj, s_json = f"simplified/{rel}/{r.sample}.obj", f"simplified/{rel}/{r.sample}.json"
    src_dir = f"{REAL}/{r.part}/{r.jaw}" if ed else f"{AUTO}/{r.part}/{r.jaw}"
    place(f"{RAW}/{rel}/{r.sample}.obj", f"{NEW}/{o_obj}")
    place(f"{RAW}/{rel}/{r.sample}.json", f"{NEW}/{o_json}")
    place(f"{src_dir}/{r.sample}.obj", f"{NEW}/{s_obj}")
    place(f"{src_dir}/{r.sample}.json", f"{NEW}/{s_json}")
    stl_rel = ""
    if ed:
        stl = sorted(glob.glob(f"{EDIT}/{rel}/*.stl"))[0]
        stl_rel = f"blender_edited/{rel}/{os.path.basename(stl)}"
        place(stl, f"{NEW}/{stl_rel}")
    a, m = auto.loc[r.sample], raw.loc[r.sample]
    rows.append(dict(
        part=int(r.part.split("_")[-1]), jaw=r.jaw, scan_id=sid, sample=r.sample,
        preparation="manual correction (Blender) + ICP registration + pipeline" if ed else "automatic",
        original_mesh=o_obj, original_labels=o_json,
        simplified_mesh=s_obj, simplified_labels=s_json, blender_edited_mesh=stl_rel,
        original_vertices=int(a.raw_verts), original_faces=int(a.raw_faces),
        edited_vertices=int(r.raw_verts) if ed else "", edited_faces=int(r.raw_faces) if ed else "",
        simplified_vertices=int(r.final_verts), simplified_faces=int(r.final_faces),
        quality_gate_passed=bool(r.quality_passed),
        roundtrip_agreement=round(float(r.roundtrip_acc), 2), boundary_agreement=round(float(r.boundary_acc), 2),
        interior_agreement=round(float(r.interior_acc), 2),
        labels_kept_vs_original=round(float(m.rt_raw), 2), labels_kept_vs_original_teeth=round(float(m.rt_raw_teeth), 2),
        labels_kept_vs_original_boundary=round(float(m.rt_raw_boundary), 2), miou_vs_original=round(float(m.miou_raw), 2),
        mean_distance_to_original_mm=round(float(m.dist_mean), 3),
        automatic_run_roundtrip=round(float(a.roundtrip_acc), 2) if ed else round(float(r.roundtrip_acc), 2),
        processing_time_s=round(float(r.time_s), 2) if not ed else "",
        flag="collapsed output, not corrected (round-trip < 90 %)" if (float(r.roundtrip_acc) < 90) else ""))

man = pd.DataFrame(rows)
man.to_csv(f"{NEW}/manifest.csv", index=False)
os.makedirs(f"{NEW}/reports", exist_ok=True)
for f in ["final_batch_report.csv", "raw_vs_output_final.csv", "final_stats.md", "compare_auto_vs_blender.md"]:
    shutil.copy2(f"{HERE}/results/{f}", f"{NEW}/reports/{f}")
shutil.copy2(f"{AUTO}/batch_report.csv", f"{NEW}/reports/automatic_run_batch_report.csv")

# absolute-path version for scripts (replaces the earlier manifest that pointed to the source folders)
ab = man.copy()
for c in ["original_mesh", "original_labels", "simplified_mesh", "simplified_labels", "blender_edited_mesh"]:
    ab[c] = ab[c].map(lambda p: f"{NEW}/{p}" if p else "")
ab.to_csv(f"{HERE}/results/final_dataset_manifest.csv", index=False)
print(stats, "| manifest rows:", len(man))
