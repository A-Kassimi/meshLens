"""Surface deviation and largest/median face-area ratio after the published (default)
decimation, for the 38 failing upper-jaw scans and the 76 random successful controls."""
import sys
from multiprocessing import Pool
import numpy as np
import pandas as pd
from scipy.spatial import cKDTree
sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
from remedy_probe import clean, TARGET_FACES


def one(row):
    try:
        c, cl = clean(row["part"], row["sample"])
        s = c.simplify_quadric_decimation(face_count=TARGET_FACES)
        d_cs, _ = cKDTree(np.asarray(s.vertices)).query(np.asarray(c.vertices))
        sa = s.area_faces
        return dict(sample=row["sample"], group=row["group"], dev_mean=d_cs.mean(),
                    dev_p99=np.percentile(d_cs, 99), area_ratio=sa.max() / np.median(sa), faces=len(s.faces))
    except Exception as e:
        return dict(sample=row["sample"], group=row["group"], error=repr(e))


if __name__ == "__main__":
    f = pd.read_csv(sys.argv[1])[["part", "sample", "group"]]
    with Pool(3) as p:
        out = pd.DataFrame(p.map(one, f.to_dict("records")))
    out.to_csv(sys.argv[2], index=False)
    print(out.groupby("group")[["dev_mean", "dev_p99", "area_ratio", "faces"]].describe().T.to_string())
