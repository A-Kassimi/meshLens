# `dental_prep` — Core Library Package

This is the **Python library package** at the heart of the dental arc dataset
preparation pipeline. It provides all reusable, importable functions and
configuration used by the scripts in `../scripts/`.

---

## Table of Contents

1. [Package Overview](#package-overview)
2. [Module Reference](#module-reference)
   - [config.py](#configpy)
   - [mesh_utils.py](#mesh_utilspy)
   - [evaluate_labels.py](#evaluate_labelspy)
3. [Function Reference](#function-reference)
   - [Loading](#loading)
   - [Mesh Repair](#mesh-repair)
   - [Mesh Quality Check](#mesh-quality-check)
   - [Outlier Removal](#outlier-removal)
   - [Simplification](#simplification)
   - [Label Transfer](#label-transfer)
   - [Saving](#saving)
   - [Evaluation](#evaluation)
4. [Design Decisions](#design-decisions)
5. [Dependencies](#dependencies)
6. [Usage Examples](#usage-examples)

---

## Package Overview

```
dental_prep/
├── __init__.py          ← Makes this a Python package
├── config.py            ← All paths and hyperparameters in one place
├── mesh_utils.py        ← Core geometry functions (load / repair / simplify / save)
├── evaluate_labels.py   ← Label transfer quality metrics
└── README.md            ← This file
```

**How to import** (from the project root `dental_arcs_preparation/`):

```python
from dental_prep.config import TARGET_FACES, KNN_K
from dental_prep.mesh_utils import load_mesh_and_labels, repair_mesh
from dental_prep.evaluate_labels import evaluate, print_report
```

---

## Module Reference

---

### `config.py`

Central configuration file. **Edit this file** when moving to a new machine
or changing processing parameters. All scripts import their settings from here.

#### Path Variables

| Variable | Type | Description |
|---|---|---|
| `RAW_DATA_DIR` | `str` | Single-part raw scan directory (used by `batch_prepare.py`) |
| `OUTPUT_DIR` | `str` | Single-part output directory |
| `ALL_PARTS_RAW_DIR` | `str` | Root containing `data_part_1/` … `data_part_6/` |
| `ALL_PARTS_OUTPUT_DIR` | `str` | Root output directory for all-parts processing |

#### Pipeline Hyperparameters

| Variable | Default | Description |
|---|---|---|
| `TARGET_FACES` | `12_000` | Target face count after quadric decimation |
| `KNN_K` | `7` | Number of nearest neighbours for label voting |
| `EPS_RATIO` | `0.02` | DBSCAN eps as a fraction of the bounding-box diagonal |
| `DBSCAN_MIN_SAMPLES` | `30` | DBSCAN minimum cluster density |

#### JSON Key Names

| Variable | Default | Description |
|---|---|---|
| `LABELS_JSON_KEY` | `"labels"` | Key name in the **input** `.json` files |
| `OUTPUT_LABELS_KEY` | `"vertex_labels"` | Key name written to **output** `.json` files |

---

### `mesh_utils.py`

The largest and most critical module. Contains every geometry operation applied
to a dental mesh during the preparation pipeline.

#### Public Functions

| Function | Purpose |
|---|---|
| `load_mesh_and_labels` | Load `.obj` mesh + per-vertex labels from `.json` |
| `repair_mesh` | Fix degenerate geometry while keeping labels in sync |
| `check_mesh_quality` | Report mesh statistics and return a pass/fail result |
| `get_dense_region_mask` | DBSCAN mask identifying the main body of the mesh |
| `remove_outliers` | Apply the DBSCAN mask to strip floating fragments |
| `simplify_mesh` | Quadric decimation to a fixed face count |
| `transfer_labels_knn` | Assign labels to simplified vertices via K-NN voting |
| `save_mesh_and_labels` | Export mesh (`.obj`) and labels (`.json`) |

#### Private Helpers

| Function | Purpose |
|---|---|
| `_find_non_manifold_edges` | Return edges shared by > 2 faces |
| `_split_non_manifold_edges` | Resolve non-manifold edges by vertex duplication |

---

### `evaluate_labels.py`

Quantitative validation of label transfer quality. Produces metrics that can
be directly inserted into a paper table.

#### Public Functions

| Function | Purpose |
|---|---|
| `evaluate` | Compute all metrics; returns a result dictionary |
| `print_report` | Pretty-print the result dict |
| `main` | CLI entry point (`python -m dental_prep.evaluate_labels --help`) |

---

## Function Reference

---

### Loading

#### `load_mesh_and_labels(obj_path, labels_json_path, labels_key="labels")`

Loads a triangular mesh and its per-vertex tooth labels.

**Parameters**

| Name | Type | Description |
|---|---|---|
| `obj_path` | `str` | Path to `.obj` mesh file |
| `labels_json_path` | `str` | Path to `.json` labels file |
| `labels_key` | `str` | JSON key under which labels are stored (default: `"labels"`) |

**Returns** `(mesh, vertex_labels)`

| Name | Type | Description |
|---|---|---|
| `mesh` | `trimesh.Trimesh` | Loaded triangular mesh (no auto-processing) |
| `vertex_labels` | `np.ndarray[int]` | Shape `(V,)` — one integer label per vertex |

**Raises** `ValueError` if the number of labels doesn't match the number of vertices.

---

### Mesh Repair

#### `repair_mesh(mesh, vertex_labels)`

Fixes six categories of defect that cause training pipeline failures. Crucially,
the label array is **kept in sync** through every vertex re-indexing operation,
so no label information is lost.

**Repair steps (in order)**

| Step | Defect | Fix |
|---|---|---|
| 1 | Degenerate faces (zero area or collapsed) | Removed |
| 2 | Duplicate faces | Removed (keeps the first occurrence) |
| 3 | Unreferenced vertices | Removed; indices remapped |
| 4 | Multiple connected components | Only the **largest** component is kept |
| 5 | Non-manifold edges (shared by > 2 faces) | Vertices duplicated to resolve conflict |
| 6 | Inconsistent face winding | `trimesh.repair.fix_normals()` applied |

**Parameters**

| Name | Type | Description |
|---|---|---|
| `mesh` | `trimesh.Trimesh` | Input mesh (may have defects) |
| `vertex_labels` | `array-like[int]` | Per-vertex labels aligned with `mesh.vertices` |

**Returns** `(repaired_mesh, updated_labels)`

---

### Mesh Quality Check

#### `check_mesh_quality(mesh, label="Mesh")`

Runs a comprehensive diagnostic and prints a formatted report. Returns a
dictionary suitable for logging to a CSV.

**Checks performed**

| Check | Ideal value |
|---|---|
| Watertight (closed surface) | `True` |
| Consistent face winding | `True` |
| Connected components | `1` |
| Degenerate faces | `0` |
| Non-manifold edges | `0` |
| Euler characteristic (V − E + F) | `2` for a closed sphere-like surface |

**Returns** `dict` with keys:

```python
{
    "passed": bool,           # True = no training-breaking defects
    "n_vertices": int,
    "n_faces": int,
    "n_edges": int,
    "euler": int,
    "watertight": bool,
    "consistent_normals": bool,
    "n_components": int,
    "n_degenerate": int,
    "n_non_manifold_edges": int,
}
```

**`passed` is True** when: `n_degenerate == 0`, `n_non_manifold_edges == 0`,
`n_components == 1`, and `consistent_normals == True`.

---

### Outlier Removal

#### `get_dense_region_mask(vertices, eps_ratio=0.02, min_samples=30)`

Uses DBSCAN to identify the main body of the dental arch and return a boolean
mask (`True` = keep). The neighbourhood radius is automatically scaled:

```
eps = eps_ratio × ‖ bbox_max − bbox_min ‖
```

This makes the algorithm scale-invariant — no manual tuning required when
processing scans of different physical sizes.

**Returns** `np.ndarray[bool]` of shape `(V,)`

---

#### `remove_outliers(mesh, vertex_labels, eps_ratio=0.02, min_samples=30)`

Applies the DBSCAN mask to filter vertices and faces. Faces are kept only if
**all three** of their vertices survive.

**Returns** `(clean_mesh, clean_labels)`

---

### Simplification

#### `simplify_mesh(mesh, target_faces)`

Reduces the mesh to `target_faces` faces using **Garland & Heckbert quadric
error decimation** (via `trimesh`). If the mesh already has fewer faces than
`target_faces`, it is returned unchanged.

> **Why 12,000 faces?**  
> This was chosen to produce meshes with ~6,000 vertices — the standard input
> size for MeshSegNet and similar architectures — while maintaining enough
> geometric detail to distinguish individual tooth surfaces.

**Returns** `trimesh.Trimesh`

---

### Label Transfer

#### `transfer_labels_knn(original_mesh, simplified_mesh, original_labels, k=7)`

After decimation, the simplified mesh has entirely new vertex positions that
did not exist in the original. This function re-assigns labels by:

1. Building a `scipy.spatial.cKDTree` on the **original** mesh vertices
2. For each simplified vertex, querying its `k` nearest originals
3. Assigning the label that wins **inverse-distance weighted majority voting**:
   ```
   weight_i = 1 / distance_i    (or 1e12 if distance == 0)
   winner   = argmax_label  Σ weight_i  for all neighbours with that label
   ```

**Why K=7 instead of 1?**  
At tooth boundaries, the nearest neighbour may belong to the wrong tooth class
depending on tiny floating-point variations in the decimated vertex positions.
Using 7 neighbours smooths this boundary noise without blurring interior labels
(which are confirmed to reach ~100% accuracy with this method).

**Parameters**

| Name | Type | Description |
|---|---|---|
| `original_mesh` | `trimesh.Trimesh` | The pre-decimation mesh (reference) |
| `simplified_mesh` | `trimesh.Trimesh` | The post-decimation mesh (target) |
| `original_labels` | `array-like[int]` | Ground-truth labels on the original |
| `k` | `int` | Number of neighbours (default: `7`) |

**Returns** `np.ndarray[int]` of shape `(V_simplified,)`

---

### Saving

#### `save_mesh_and_labels(mesh, labels, obj_path, json_path, labels_key="vertex_labels")`

Exports the final mesh and labels. Parent directories are created automatically.

**Output `.json` format:**

```json
{
  "vertex_labels": [0, 33, 33, 0, 34, 35, ...]
}
```

---

### Evaluation

#### `evaluate(orig_verts, orig_labels, simp_verts, simp_labels, k_boundary=5)`

Computes three quality metrics between the original and simplified meshes:

| Metric | How it works |
|---|---|
| **Round-trip accuracy** | Project simplified labels back to the original mesh via 1-NN, compare to ground truth. Expected ≥ 95%. |
| **Interior accuracy** | Accuracy on vertices far from tooth boundaries (where `k_boundary` neighbours all share the same label). Expected ~100%. |
| **Boundary accuracy** | Accuracy on vertices that neighbour multiple tooth classes (the hard case). Expected ≥ 85%. |

Also reports the **per-class proportion shift** (Δ%) between the original and
simplified label distributions. This should be < ±1% for a valid decimation.

**Returns** `dict`:

```python
{
    "roundtrip_accuracy": float,   # 0–100 %
    "interior_accuracy":  float,   # 0–100 %
    "boundary_accuracy":  float,   # 0–100 %
    "n_interior":         int,     # number of interior vertices
    "n_boundary":         int,     # number of boundary vertices
    "class_distribution": list,    # [(class_id, orig_pct, simp_pct, delta), ...]
}
```

---

#### `print_report(res)`

Prints the result dict from `evaluate()` in a formatted table:

```
=================================================================
       LABEL TRANSFER QUALITY REPORT
=================================================================

  Round-trip accuracy:       96.54%
  Interior vertex accuracy:  100.00%  (5,742 vertices)
  Boundary vertex accuracy:   89.06%  (448 vertices)

     Class    Orig %    Simp %         Δ
  --------  --------  --------  --------
         0    52.75%    52.67%    -0.09%
        31     2.82%     2.92%    +0.10%
        ...
=================================================================
```

---

#### CLI Usage

```bash
# Run from dental_arcs_preparation/ root
python -m dental_prep.evaluate_labels \
    --orig-obj  /path/to/raw/PATIENT_lower.obj \
    --orig-json /path/to/raw/PATIENT_lower.json \
    --simp-obj  ./output_all_parts/data_part_1/lower/PATIENT_lower.obj \
    --simp-json ./output_all_parts/data_part_1/lower/PATIENT_lower.json
```

---

## Design Decisions

### Why DBSCAN for outlier removal?
DBSCAN is the only common clustering algorithm that does **not** require
knowing the number of clusters in advance and explicitly marks noise points
as outliers. The `eps_ratio` trick makes it adaptive to any mesh scale.

### Why split non-manifold edges rather than delete them?
Deleting faces around non-manifold edges can create holes (and new boundary
edges) in the mesh, which is often worse. Vertex duplication resolves the
topological issue while **preserving all geometry** — important for dental
arches where every surface region carries diagnostic information.

### Why run `repair_mesh` twice (before and after decimation)?
Quadric decimation can **re-introduce** non-manifold edges and micro-components
as it merges vertices. The second repair pass (post-decimation) catches these
new defects and guarantees the final mesh is clean.

### Why keep labels in sync during `repair_mesh`?
Every vertex removal step creates a new index mapping. If labels are not
remapped in the same step, a label at index `i` will be assigned to the wrong
geometric vertex after the index space changes. This function does all remapping
atomically to prevent silent label corruption.

---

## Dependencies

| Package | Role |
|---|---|
| `numpy` | Array math, index remapping |
| `trimesh` | Mesh I/O, repair, adjacency, decimation |
| `scipy.spatial.cKDTree` | Fast K-nearest-neighbour queries |
| `sklearn.cluster.DBSCAN` | Outlier removal clustering |

Install all dependencies from the project root:

```bash
pip install -r ../requirements.txt
```

---

## Usage Examples

### Minimal single-scan pipeline

```python
from dental_prep.config import TARGET_FACES, KNN_K, EPS_RATIO, DBSCAN_MIN_SAMPLES
from dental_prep.mesh_utils import (
    load_mesh_and_labels, repair_mesh, check_mesh_quality,
    remove_outliers, simplify_mesh, transfer_labels_knn, save_mesh_and_labels,
)
from dental_prep.evaluate_labels import evaluate, print_report
import numpy as np

# 1. Load
mesh, labels = load_mesh_and_labels("scan.obj", "scan.json", labels_key="labels")

# 2. Pre-repair
mesh, labels = repair_mesh(mesh, labels)

# 3. Outlier removal
mesh, labels = remove_outliers(mesh, labels, EPS_RATIO, DBSCAN_MIN_SAMPLES)

# 4. Keep reference for label transfer
ref_mesh, ref_labels = mesh, labels

# 5. Simplify
simp = simplify_mesh(mesh, TARGET_FACES)

# 6. Transfer labels
simp_labels = transfer_labels_knn(ref_mesh, simp, ref_labels, k=KNN_K)

# 7. Post-repair
simp, simp_labels = repair_mesh(simp, simp_labels)

# 8. Quality check
quality = check_mesh_quality(simp, label="Final mesh")
print("Passed:", quality["passed"])

# 9. Evaluate
res = evaluate(np.asarray(ref_mesh.vertices), ref_labels,
               np.asarray(simp.vertices), simp_labels)
print_report(res)

# 10. Save
save_mesh_and_labels(simp, simp_labels, "out.obj", "out.json")
```

### Import individual functions

```python
# Just the quality checker
from dental_prep.mesh_utils import check_mesh_quality
import trimesh
mesh = trimesh.load("some_mesh.obj", process=False)
result = check_mesh_quality(mesh, label="test")

# Just the evaluator
from dental_prep.evaluate_labels import evaluate, print_report
import numpy as np
res = evaluate(orig_verts, orig_labels, simp_verts, simp_labels)
print_report(res)

# Just config values
from dental_prep.config import TARGET_FACES, KNN_K
print(f"Decimation target: {TARGET_FACES} faces, KNN K={KNN_K}")
```
