"""
Configuration for the dental arcs dataset preparation pipeline.

Adjust these parameters to match your data paths and desired output.
"""

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

# All paths can be set with environment variables or overridden on the
# command line (--raw-dir / --out-dir). Defaults are relative to the
# current working directory.
import os

# Raw scan directory for single-folder runs (one .obj + .json per scan)
RAW_DATA_DIR = os.environ.get("DENTAL_PREP_RAW_DIR", os.path.join("data", "raw"))

# Where the processed (cleaned + simplified) meshes will be saved
OUTPUT_DIR = os.environ.get("DENTAL_PREP_OUT_DIR", os.path.join("data", "prepared"))

# ---------------------------------------------------------------------------
# ALL DATA PARTS (data_part_1 ... data_part_6, upper + lower), i.e. the
# folder layout of the 3DTeethSeg'22 / Teeth3DS download
# ---------------------------------------------------------------------------

ALL_PARTS_RAW_DIR = os.environ.get("DENTAL_PREP_ALL_PARTS_RAW_DIR",
                                   os.path.join("data", "3DTeethSeg22"))

ALL_PARTS_OUTPUT_DIR = os.environ.get("DENTAL_PREP_ALL_PARTS_OUT_DIR",
                                      os.path.join("data", "3DTeethSeg22_prepared"))

# ---------------------------------------------------------------------------
# Mesh simplification
# ---------------------------------------------------------------------------

TARGET_FACES = 12_000  # uniform face count after decimation

# ---------------------------------------------------------------------------
# Label transfer  (K-NN weighted majority voting)
# ---------------------------------------------------------------------------

KNN_K = 7  # number of neighbours for label voting

# ---------------------------------------------------------------------------
# Outlier removal  (DBSCAN)
# ---------------------------------------------------------------------------

# eps = None  →  auto-scaled to EPS_RATIO × bounding-box diagonal
EPS_RATIO = 0.02
DBSCAN_MIN_SAMPLES = 30

# ---------------------------------------------------------------------------
# JSON key that stores the per-vertex labels
# ---------------------------------------------------------------------------

LABELS_JSON_KEY = "labels"           # key in the raw .json files
OUTPUT_LABELS_KEY = "vertex_labels"  # key written to output .json files
