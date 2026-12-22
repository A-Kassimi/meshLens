"""sha256 checksums of every data file of the organised dataset folder (sha256sum format)."""
import hashlib, os, sys
from multiprocessing import Pool
N = "/home/amine-kassimi/Documents/amine/DOC/3DTeethSeg22_original_vs_simplified"

def h(rel):
    d = hashlib.sha256()
    with open(os.path.join(N, rel), "rb") as f:
        for blk in iter(lambda: f.read(1 << 22), b""):
            d.update(blk)
    return f"{d.hexdigest()}  {rel}"

if __name__ == "__main__":
    files = sorted(os.path.relpath(os.path.join(a, f), N) for sub in ("original", "simplified", "blender_edited")
                   for a, _, fs in os.walk(os.path.join(N, sub)) for f in fs)
    with Pool(4) as p, open(os.path.join(N, "checksums.sha256"), "w") as out:
        for i, line in enumerate(p.imap(h, files, chunksize=8), 1):
            out.write(line + "\n")
            if i % 500 == 0: print(i, "/", len(files), flush=True)
    print("done", len(files), "files")
