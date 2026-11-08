# MeshLens

**Automated repair, simplification and label transfer for labelled 3D intraoral scans, with an interactive web viewer for labelled meshes.**

MeshLens has two parts:

| Part | Package | What it does |
|---|---|---|
| **Preparation pipeline** | [`dental_prep`](dental_prep/README.md) | Turns raw intraoral scans with per-vertex tooth labels (FDI notation) into topologically checked meshes of about 12,000 faces with synchronised labels, and writes a per-scan quality and label-agreement report. |
| **Web viewer** | [`meshlens`](meshlens/) | Browses, inspects and compares labelled meshes (ground truth and predictions) in the browser. |

![MeshLens detail view with the label-boundary overlay](docs/screenshots/meshlens_detail_boundaries.png)

---

## Installation

Requirements: Python 3.9+, pip. No GPU is needed.

```bash
git clone --branch v1.0.0 https://github.com/A-Kassimi/meshLens.git
cd meshLens
pip install -e .            # installs dental_prep and meshlens
pip install -e ".[test]"    # optional: also installs pytest
```

## Quick start

### 1. Prepare labelled scans

The pipeline reads the folder layout of the 3DTeethSeg'22 / Teeth3DS dataset
(`data_part_1 … data_part_6`, each with `upper/` and `lower/`, one `.obj` mesh
and one `.json` label file per scan). The data are **not** included in this
repository; download them from the
[3DTeethSeg'22 repository](https://github.com/abenhamadou/3DTeethSeg_MICCAI_Challenges)
(licence CC BY-NC-ND 4.0, see *Data* below).

```bash
# one scan, step by step
python -m dental_prep.scripts.prepare_dataset \
    --obj ID_upper.obj --json ID_upper.json --out-dir out/

# the whole dataset, with a per-scan report (batch_report.csv)
python -m dental_prep.scripts.batch_prepare_all_parts \
    --raw-dir data/3DTeethSeg22 --out-dir data/3DTeethSeg22_prepared

# re-process only the scans that failed
python -m dental_prep.scripts.rerun_failed
```

Each scan goes through six stages with one fixed configuration
([`dental_prep/config.py`](dental_prep/config.py)): (1) topological repair,
(2) largest connected component, (3) DBSCAN outlier removal, (4) quadric
decimation to 12,000 faces, (5) K-nearest-neighbour inverse-distance weighted
label transfer (K = 7), (6) a second repair pass and a quality gate (no
degenerate faces, no non-manifold edges, one connected component, consistent
winding). Paths can also be set with the environment variables
`DENTAL_PREP_ALL_PARTS_RAW_DIR` and `DENTAL_PREP_ALL_PARTS_OUT_DIR`.

**Outputs.** For each scan: `<ID>_<jaw>.obj` (simplified mesh) and
`<ID>_<jaw>.json` (`{"vertex_labels": [...]}`, one label per vertex, same
order as the vertices). For the run: `batch_report.csv` with one row per scan:

| Column | Meaning |
|---|---|
| `part`, `jaw`, `sample`, `status` | Scan identification and processing status |
| `raw_verts`, `raw_faces`, `final_verts`, `final_faces` | Mesh size before and after |
| `quality_passed` | `True` if all four topological checks pass |
| `roundtrip_acc` | % of pre-decimation vertices that recover their label from the simplified mesh |
| `interior_acc`, `boundary_acc` | Agreement with the nearest original label on interior / boundary vertices of the simplified mesh |
| `time_s` | Processing time (s) |

Full documentation of every function and script: [`dental_prep/README.md`](dental_prep/README.md).

### 2. Inspect the results in the viewer

```bash
python run.py --data data/3DTeethSeg22_prepared/data_part_1/upper --max 20
# then open http://localhost:5151
```

| Gallery | Statistics |
|---|---|
| ![Gallery](docs/screenshots/meshlens_gallery.png) | ![Statistics](docs/screenshots/meshlens_statistics.png) |

### 3. Run the tests

```bash
pytest tests/
```

---

## Viewer

### Features

| Feature | Description |
|---------|-------------|
| **Gallery View** | Grid of 3D mesh thumbnails rendered with label colors |
| **Detail Viewer** | Interactive 3D viewer with orbit controls (rotate, zoom, pan) |
| **GT / Pred / Compare** | Switch between ground truth, predictions, side-by-side comparison, or plain mesh |
| **Vertex Coloring** | Each vertex colored by its label; smooth interpolation across faces |
| **Face Coloring** | Each face uniformly colored by majority-vote of its 3 vertex labels |
| **Wireframe Overlay** | Semi-transparent wireframe showing mesh triangulation |
| **Edge Overlay** | All edges drawn as colored lines matching their label |
| **Boundary Overlay** | White lines at label-transition edges (where one region meets another) |
| **Mesh Info Panel** | Vertices, faces, edges, boundary edges, Euler characteristic, genus |
| **Label Legend** | Color swatches with class names and per-class counts |
| **Class Distribution** | Horizontal bar chart per sample |
| **Statistics Dashboard** | Dataset-wide overview with vertex/face stats and GT class distribution |
| **Search & Sort** | Filter samples by name; sort by name, vertex count, or face count |
| **Keyboard Navigation** | Arrow keys to browse samples, Escape to return to gallery |

---

## Viewer quick start

### Command Line

```bash
# Load 10 meshes from a directory of .obj + .json files
python3 run.py --data /path/to/meshes --max 10

# Load all meshes with a custom name
python3 run.py --data /path/to/meshes --name "My Dataset" --max 0

# Load meshes with separate prediction labels
python3 run.py --data /path/to/meshes --pred-dir /path/to/predictions

# Custom port
python3 run.py --data /path/to/meshes --port 8080
```

Then open **http://localhost:5151** in your browser.

### Python API

```python
from meshlens import Dataset, launch_app

# Create a dataset
ds = Dataset(name="Dental Arcs")

# Load meshes + ground-truth labels from a directory
ds.load_from_directory(
    mesh_dir="/path/to/meshes",
    mesh_ext=".obj",
    label_ext=".json",
    role="ground_truth",
    max_samples=20,
)

# Optionally attach prediction labels
ds.add_predictions_from_directory("/path/to/predictions")

# Launch the web app
launch_app(ds, port=5151)
```

---

## Data Format

### Mesh Files

Wavefront OBJ format (`.obj`) with vertices and triangular faces:

```
v  -12.170  -16.655  -97.242
v   -6.160  -17.292  -97.176
v   -9.033  -11.885  -86.773
f  1 2 3
f  2 3 4
```

### Label Files

JSON sidecar files (same stem as the mesh file) containing one of:

```json
{"vertex_labels": [0, 31, 31, 0, 42, 42, ...]}
```

```json
{"face_labels": [0, 31, 31, 0, 42, 42, ...]}
```

```json
{"edge_labels": [0, 31, -1, 0, 42, ...]}
```

The label type is auto-detected from the JSON key. When vertex labels are provided, face labels and edge labels are **automatically derived**:

- **Face labels:** majority vote of the face's three vertex labels
- **Edge labels:** if both endpoints share the same label, the edge gets that label; otherwise it is marked as a boundary edge (`-1`)

### File Pairing

Mesh and label files are paired by filename stem:

```
meshes/
  patient1_lower.obj    <-->  patient1_lower.json
  patient2_lower.obj    <-->  patient2_lower.json
```

---

## Web UI Guide

### Gallery View

Browse all samples as a grid of 3D thumbnails. Each card shows the sample name, vertex/face counts, and GT/PRED badges. Click a card to open it in the detail viewer.

### Detail View

The detail view has three areas:

1. **3D Viewer** (center) — Interactive mesh with orbit controls. Drag to rotate, scroll to zoom, right-drag to pan.
2. **Info Panel** (right) — Mesh topology info, label legend, accuracy metrics, and class distribution bars.
3. **Visualization Toolbar** (bottom of viewer) — Controls for coloring and overlays.

#### Label Source (top bar)

| Button | Description |
|--------|-------------|
| Ground Truth | Show ground-truth labels |
| Prediction | Show prediction labels |
| Compare | Side-by-side GT vs Pred (synced cameras) |
| Plain | Raw mesh without any label coloring |

#### Color-by Mode (toolbar: "Color by")

| Button | Description |
|--------|-------------|
| Vertices | Color each vertex by its label (smooth interpolation) |
| Faces | Color each face uniformly by majority-vote label (sharp regions) |

#### Overlay Toggles (toolbar: "Overlay")

All overlays can be enabled simultaneously:

| Button | Description |
|--------|-------------|
| Wireframe | Semi-transparent blue wireframe showing triangulation |
| Edges | All edges colored by their label (derived from vertex labels) |
| Boundaries | White lines only at label transitions — useful for evaluating segmentation quality |

### Statistics View

Dataset-level dashboard showing:

- Total sample count and class counts
- Vertex and face statistics (min, max, mean)
- Model accuracy (when predictions are provided)
- GT class distribution bar chart across all samples

### Keyboard Shortcuts

| Key | Action |
|-----|--------|
| `Arrow Right` / `Arrow Down` | Next sample |
| `Arrow Left` / `Arrow Up` | Previous sample |
| `Escape` | Back to gallery |

---

## REST API

MeshLens exposes a REST API for programmatic access:

| Endpoint | Description |
|----------|-------------|
| `GET /api/dataset` | Dataset-level statistics |
| `GET /api/samples` | Summary list of all samples |
| `GET /api/samples/<id>` | Full sample detail (mesh + labels + derived labels) |
| `GET /api/samples/<id>/mesh` | Mesh geometry only |
| `GET /api/samples/<id>/labels/<role>` | Labels only (`ground_truth` or `predictions`) |

---

## Project Structure

```
meshLens/
├── README.md                       # This file
├── Licence.txt                     # MIT licence
├── CITATION.cff                    # How to cite the software
├── pyproject.toml                  # Package definition (pip install -e .)
├── requirements.txt                # Dependencies
├── run.py                          # Viewer command-line entry point
├── dental_prep/                    # Preparation pipeline
│   ├── config.py                   # Fixed parameters and default paths
│   ├── mesh_utils.py               # Load, repair, outliers, decimation, label transfer, checks
│   ├── evaluate_labels.py          # Label-agreement measures
│   ├── README.md                   # Full pipeline documentation
│   └── scripts/                    # prepare_dataset, batch_prepare(_all_parts), rerun_failed
├── meshlens/                       # Web viewer
│   ├── core.py                     # Dataset, Sample, LabelField, mesh I/O
│   ├── server.py                   # Flask app + REST API
│   ├── templates/index.html        # SPA template
│   └── static/                     # Three.js viewer + UI logic, styles
├── tests/                          # Smoke tests on synthetic meshes
└── docs/
    ├── index.html                  # HTML documentation
    └── screenshots/                # Images used in this README
```

### Module Reference

#### `meshlens.Dataset`

```python
ds = Dataset(name="My Dataset")
ds.load_from_directory(mesh_dir, label_dir=None, mesh_ext=".obj",
                       label_ext=".json", role="ground_truth", max_samples=None)
ds.add_predictions_from_directory(pred_dir, label_ext=".json")
ds.add_sample(sample)
ds.stats()          # dict with dataset-level statistics
ds.summary_list()   # list of sample summaries
len(ds)             # number of samples
ds[0]               # access sample by index
```

#### `meshlens.Sample`

```python
s = Sample("/path/to/mesh.obj", name="my_mesh")
s.load_labels("/path/to/labels.json", role="ground_truth")
s.num_vertices      # int
s.num_faces         # int
s.num_edges         # int
s.vertices          # np.ndarray [N, 3]
s.faces             # np.ndarray [M, 3]
s.edges             # np.ndarray [E, 2]
s.normals           # np.ndarray [N, 3]
s.ground_truth      # LabelField or None
s.predictions       # LabelField or None
```

#### `meshlens.LabelField`

```python
lf = LabelField.from_json("/path/to/labels.json")
lf.label_type       # "vertex_labels" | "face_labels" | "edge_labels"
lf.labels           # List[int]
lf.unique_labels    # sorted list of unique label IDs
lf.class_counts     # dict {label_id: count}
```

#### `meshlens.launch_app`

```python
launch_app(dataset, port=5151, host="0.0.0.0", debug=False)
```

---

## Derived Label Algorithms

### Face Labels from Vertex Labels

For each triangular face with vertices (a, b, c) having labels (La, Lb, Lc):

- If La == Lb or La == Lc → face label = La
- Else if Lb == Lc → face label = Lb
- Else (all different) → face label = La

This is a majority-vote scheme that assigns a single label to each face.

### Edge Labels from Vertex Labels

For each edge connecting vertices (a, b) with labels (La, Lb):

- If La == Lb → edge label = La (interior edge)
- Else → edge label = -1 (boundary edge)

Boundary edges mark transitions between labeled regions.

---

## Technology

- **Backend:** Python 3 / Flask / NumPy
- **Frontend:** Three.js (ES modules via CDN), vanilla JavaScript
- **Rendering:** WebGL with Phong shading, vertex colors, orbit controls
- **Theme:** Dark UI inspired by FiftyOne

---

Final Output Data :
https://drive.google.com/file/d/1ooDFtD1GWadYlpTDRs5r2PkCAmOsssGF/view?usp=sharing
## Data

The 3DTeethSeg'22 / Teeth3DS scans are distributed by their authors under
CC BY-NC-ND 4.0 and are **not** part of this repository. Processed meshes
derived from them must not be redistributed without the dataset owners'
permission; the code here lets anyone regenerate them from the original
download.

## Citation

If you use MeshLens, please cite it using the metadata in
[`CITATION.cff`](CITATION.cff) and cite the 3DTeethSeg'22 papers when you use
that dataset.

## License

MIT License (see [`Licence.txt`](Licence.txt)).
