"""Reproducibility check: run the pipeline again on a stratified random sample and compare the
new meshes and labels with the saved ones, byte by byte.

Usage: python reproducibility_check.py OUT_DIR [N per partition and jaw]
Needs the outputs of the automatic run in $DENTAL_DATA_ROOT/output_all_parts."""
import os,sys,json
for v in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS"): os.environ[v]="1"
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,os.path.join(HERE,"..",".."))
out=sys.argv[1]; n=int(sys.argv[2]) if len(sys.argv)>2 else 4; os.makedirs(out,exist_ok=True)
import numpy as np,pandas as pd,trimesh
from multiprocessing import Pool
from dental_prep.pipeline import process_scan
R=os.environ.get("DENTAL_DATA_ROOT","data")
rep=pd.read_csv(R+"/output_all_parts/batch_report.csv"); T=set(pd.read_csv(os.path.join(HERE,"raw_reference","results","blender_edited_scans.csv"))["sample"])
s=rep[~rep["sample"].isin(T)].groupby(["part","jaw"]).sample(n,random_state=2026)
f=rep[rep["sample"].isin(T)&(rep.roundtrip_acc<90)].sample(4,random_state=2026)
def one(r):
    sid=r["sample"].rsplit("_",1)[0]; b=f"{R}/all_parts_data_from_web/{r['part']}/{r['jaw']}/{sid}/{r['sample']}"; d=f"{out}/{r['sample']}"; os.makedirs(d,exist_ok=True)
    try:
        q=process_scan(b+".obj",b+".json",d); x=dict(sample=r["sample"],kind=r["kind"])
        for k in ("final_verts","final_faces","quality_passed","roundtrip_acc","boundary_acc"): x[k]=q[k]; x[k+"_saved"]=r[k]
        if r["kind"]=="auto":
            old=f"{R}/output_all_parts/{r['part']}/{r['jaw']}/{r['sample']}"; new=f"{d}/{r['sample']}"
            x["same_obj"]=open(old+".obj","rb").read()==open(new+".obj","rb").read(); x["same_labels"]=json.load(open(old+".json"))["vertex_labels"]==json.load(open(new+".json"))["vertex_labels"]
        return x
    except Exception as e: return dict(sample=r["sample"],kind=r["kind"],error=repr(e))
if __name__=="__main__":
    rows=s.assign(kind="auto").to_dict("records")+f.assign(kind="failed").to_dict("records")
    with Pool(4) as p: d=pd.DataFrame(list(p.imap_unordered(one,rows)))
    d.to_csv(out+"/reproducibility_check.csv",index=False); pd.set_option("display.width",250)
    if "error" in d: print(d[d.error.notna()][["sample","error"]].to_string())
    for k in ("final_verts","final_faces","roundtrip_acc","boundary_acc"): print(k,"identical:",int((abs(d[k]-d[k+"_saved"])<1e-9).sum()),"/",len(d),"max diff",(d[k]-d[k+"_saved"]).abs().max())
    print("quality same",int((d.quality_passed.astype(bool)==d.quality_passed_saved.astype(bool)).sum()),"| mesh file identical",int((d.same_obj==True).sum()),"| labels identical",int((d.same_labels==True).sum()),"of",int((d.kind=="auto").sum()))
