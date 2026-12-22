"""Leave-one-partition-out validation of the two failure checks (sliver share on the
input, mean vertex deviation after decimation): the threshold maximising
sensitivity + specificity is chosen on five partitions and applied to the sixth."""
import os
import numpy as np
import pandas as pd

H = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
t = pd.read_csv(os.path.join(H, "triangulation_quality.csv"))
c = pd.read_csv(os.path.join(H, "collapse_check.csv"))[["sample", "dev_mean"]]
f = pd.read_csv(os.path.join(H, "failure_features.csv"))[["sample", "part"]]
d = t.merge(c, on="sample").merge(f, on="sample"); d["y"] = (d.group == "fail").astype(int)
for feat in ["sliver_share", "dev_mean"]:
    tp = fp = fn = tn = 0; ths = []
    for p in sorted(d.part.unique()):
        tr, te = d[d.part != p], d[d.part == p]
        best = max(np.unique(tr[feat]), key=lambda th: ((tr[feat] >= th) & (tr.y == 1)).sum() / tr.y.sum()
                   + ((tr[feat] < th) & (tr.y == 0)).sum() / (1 - tr.y).sum())
        ths.append(round(float(best), 2)); pred = te[feat] >= best
        tp += (pred & (te.y == 1)).sum(); fn += (~pred & (te.y == 1)).sum()
        fp += (pred & (te.y == 0)).sum(); tn += (~pred & (te.y == 0)).sum()
    print(f"{feat}: failing detected {tp}/{tp + fn}, controls flagged {fp}/{fp + tn}; thresholds {ths}")
