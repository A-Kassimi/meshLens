"""
Configuration for the dental arcs dataset preparation pipeline.

Adjust these parameters to match your data paths and desired output.
"""

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

# Raw scan directory – each sub-folder should contain one .obj and one .json
RAW_DATA_DIR = (
    "/home/amine-kassimi/Documents/amine/DOC/"
    "TEETH_DATA_from_web/data_part_1/lower"
)

# Where the processed (cleaned + simplified) meshes will be saved
OUTPUT_DIR = (
    "/home/amine-kassimi/Documents/amine/DOC/"
    "Data Preparing DentalARCS 12000F/prepared_dataset"
)

# ---------------------------------------------------------------------------
# ALL DATA PARTS (data_part_1 … data_part_6, upper + lower)
# ---------------------------------------------------------------------------

ALL_PARTS_RAW_DIR = (
    "/home/amine-kassimi/Documents/USB16gb/doctorat/3Dteeths/DATA_PARTS_ALL"
)

ALL_PARTS_OUTPUT_DIR = (
    "/home/amine-kassimi/Documents/deep_Echo_files/Bench_Testing/"
    "ultrasound_models_Newch/dental_arcs_preparation/output_all_parts"
)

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
