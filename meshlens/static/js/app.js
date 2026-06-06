import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";

// ============================================================
// TOOTH / LABEL NAMES (FDI notation for dental, generic fallback)
// ============================================================
const LABEL_NAMES = {
  0: "Gingiva",
  31: "Tooth 31", 32: "Tooth 32", 33: "Tooth 33", 34: "Tooth 34",
  35: "Tooth 35", 36: "Tooth 36", 37: "Tooth 37", 38: "Tooth 38",
  41: "Tooth 41", 42: "Tooth 42", 43: "Tooth 43", 44: "Tooth 44",
  45: "Tooth 45", 46: "Tooth 46", 47: "Tooth 47", 48: "Tooth 48",
};

function labelName(id) {
  return LABEL_NAMES[id] ?? `Class ${id}`;
}

// ============================================================
// STATE
// ============================================================
const state = {
  samples: [],
  datasetStats: null,
  currentView: "gallery",
  currentSampleIdx: null,
  currentSampleData: null,
  displayMode: "gt",          // gt | pred | compare | plain
  vizMode: "vertex",          // vertex | face
  metricsLevel: "vertex",     // vertex | face | edge
  showWireframe: false,
  showEdges: false,
  showBoundaries: false,
  searchQuery: "",
  sortBy: "name",
  viewers: { main: null, secondary: null },
  _compareSyncHandlers: null,
  currentAnimSampleIdx: null,
  currentAnimData: null,
  isRotating: false,
  isRecording: false,
  mediaRecorder: null,
  recordedChunks: [],
};

// ============================================================
// API HELPERS
// ============================================================
async function fetchJSON(url) {
  const res = await fetch(url);
  return res.json();
}

// ============================================================
// THREE.JS MESH BUILDER
// ============================================================
function hexToRGB(hex) {
  const n = parseInt(hex.slice(1), 16);
  return [(n >> 16 & 255) / 255, (n >> 8 & 255) / 255, (n & 255) / 255];
}

/**
 * Build face-soup BufferGeometry for the solid mesh.
 * @param {string} vizMode  "vertex" | "face"
 * @param {object} labelField  label object (vertex_labels or face_labels)
 */
function buildMeshGeometry(meshData, labelField, colormap, vizMode = "vertex") {
  const { vertices, faces, normals } = meshData;
  const fCount = faces.length;

  const positions = new Float32Array(fCount * 9);
  const norms = new Float32Array(fCount * 9);
  const colors = new Float32Array(fCount * 9);

  const hasLabels = labelField && colormap;
  const labels = labelField?.labels;
  const labelType = labelField?.label_type;

  const useVertexColoring = vizMode === "vertex" && labelType === "vertex_labels";
  const useFaceColoring   = vizMode === "face"   && labelType === "face_labels";

  for (let fi = 0; fi < fCount; fi++) {
    const base = fi * 9;

    let faceCol = null;
    if (useFaceColoring && labels) {
      const lid = labels[fi];
      const hex = colormap[lid] || "#888888";
      faceCol = hexToRGB(hex);
    }

    for (let vi = 0; vi < 3; vi++) {
      const idx = faces[fi][vi];
      const off = base + vi * 3;
      positions[off]     = vertices[idx][0];
      positions[off + 1] = vertices[idx][1];
      positions[off + 2] = vertices[idx][2];
      norms[off]     = normals[idx][0];
      norms[off + 1] = normals[idx][1];
      norms[off + 2] = normals[idx][2];

      let col = [0.6, 0.6, 0.65];
      if (hasLabels) {
        if (faceCol) {
          col = faceCol;
        } else if (useVertexColoring && labels) {
          const lid = labels[idx];
          const hex = colormap[lid] || "#888888";
          col = hexToRGB(hex);
        }
      }
      colors[off]     = col[0];
      colors[off + 1] = col[1];
      colors[off + 2] = col[2];
    }
  }

  const geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.BufferAttribute(positions, 3));
  geo.setAttribute("normal", new THREE.BufferAttribute(norms, 3));
  geo.setAttribute("color", new THREE.BufferAttribute(colors, 3));
  return geo;
}

/**
 * Build LineSegments geometry for all edges or only boundary edges.
 * @param {string} mode  "all" (all edges colored by label) | "boundary" (only boundary edges, white)
 */
function buildEdgeGeometry(meshData, edgeLabelField, colormap, mode = "all") {
  const { vertices, edges } = meshData;
  if (!edges) return null;

  const labels = edgeLabelField?.labels;
  const filtered = [];

  for (let i = 0; i < edges.length; i++) {
    const lid = labels ? labels[i] : 0;
    if (mode === "boundary" && lid !== -1) continue;
    const [a, b] = edges[i];

    let col = [1, 1, 1];
    if (mode === "all" && labels && colormap) {
      const hex = colormap[lid] || "#ffffff";
      col = hexToRGB(hex);
    }
    filtered.push({ a, b, col });
  }

  if (filtered.length === 0) return null;

  const positions = new Float32Array(filtered.length * 6);
  const colors = new Float32Array(filtered.length * 6);

  for (let i = 0; i < filtered.length; i++) {
    const { a, b, col } = filtered[i];
    const off = i * 6;
    positions[off]     = vertices[a][0];
    positions[off + 1] = vertices[a][1];
    positions[off + 2] = vertices[a][2];
    positions[off + 3] = vertices[b][0];
    positions[off + 4] = vertices[b][1];
    positions[off + 5] = vertices[b][2];
    colors[off]     = col[0]; colors[off + 1] = col[1]; colors[off + 2] = col[2];
    colors[off + 3] = col[0]; colors[off + 4] = col[1]; colors[off + 5] = col[2];
  }

  const geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.BufferAttribute(positions, 3));
  geo.setAttribute("color", new THREE.BufferAttribute(colors, 3));
  return geo;
}

function createMeshObject(geometry) {
  const material = new THREE.MeshPhongMaterial({
    vertexColors: true,
    side: THREE.DoubleSide,
    shininess: 40,
    specular: new THREE.Color(0x222222),
  });
  return new THREE.Mesh(geometry, material);
}

function buildScene() {
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x0f1729);

  const ambient = new THREE.AmbientLight(0xffffff, 0.5);
  scene.add(ambient);

  const dir1 = new THREE.DirectionalLight(0xffffff, 0.8);
  dir1.position.set(5, 8, 5);
  scene.add(dir1);

  const dir2 = new THREE.DirectionalLight(0x8899bb, 0.4);
  dir2.position.set(-5, -3, -5);
  scene.add(dir2);

  return scene;
}

// ============================================================
// 3D VIEWER CLASS
// ============================================================
class MeshViewer {
  constructor(canvas) {
    this.canvas = canvas;
    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    this.scene = buildScene();
    this.camera = new THREE.PerspectiveCamera(45, 1, 0.01, 100);
    this.camera.position.set(0, 0, 2.5);
    this.controls = new OrbitControls(this.camera, canvas);
    this.controls.enableDamping = true;
    this.controls.dampingFactor = 0.08;
    this.meshObj = null;
    this.wireframeObj = null;
    this.edgeObj = null;
    this.boundaryObj = null;
    this.animId = null;
    this._resize();
  }

  _clearObjects() {
    for (const key of ["meshObj", "wireframeObj", "edgeObj", "boundaryObj"]) {
      if (this[key]) {
        this.scene.remove(this[key]);
        this[key].geometry.dispose();
        if (this[key].material) this[key].material.dispose();
        this[key] = null;
      }
    }
  }

  setMesh(meshData, labelField, colormap, { vizMode = "vertex", derivedLabels = null } = {}) {
    this._clearObjects();

    const effectiveLabel = (vizMode === "face" && derivedLabels?.face_labels)
      ? derivedLabels.face_labels
      : labelField;

    const geo = buildMeshGeometry(meshData, effectiveLabel, colormap, vizMode);
    this.meshObj = createMeshObject(geo);
    this.scene.add(this.meshObj);

    // Pre-create wireframe (hidden by default)
    const wireGeo = new THREE.WireframeGeometry(geo);
    this.wireframeObj = new THREE.LineSegments(wireGeo,
      new THREE.LineBasicMaterial({ color: 0x4488aa, opacity: 0.15, transparent: true }));
    this.wireframeObj.visible = state.showWireframe;
    this.scene.add(this.wireframeObj);

    // Edge overlay (all edges colored by label)
    const edgeLF = derivedLabels?.edge_labels || null;
    const edgeGeo = buildEdgeGeometry(meshData, edgeLF, colormap, "all");
    if (edgeGeo) {
      this.edgeObj = new THREE.LineSegments(edgeGeo,
        new THREE.LineBasicMaterial({ vertexColors: true, linewidth: 1 }));
      this.edgeObj.visible = state.showEdges;
      this.scene.add(this.edgeObj);
    }

    // Boundary-only overlay (white lines where label transitions)
    const bndGeo = buildEdgeGeometry(meshData, edgeLF, colormap, "boundary");
    if (bndGeo) {
      this.boundaryObj = new THREE.LineSegments(bndGeo,
        new THREE.LineBasicMaterial({ color: 0xffffff, linewidth: 2 }));
      this.boundaryObj.visible = state.showBoundaries;
      this.scene.add(this.boundaryObj);
    }

    this.resetCamera();
  }

  toggleWireframe(on) {
    if (this.wireframeObj) this.wireframeObj.visible = on;
  }
  toggleEdges(on) {
    if (this.edgeObj) this.edgeObj.visible = on;
  }
  toggleBoundaries(on) {
    if (this.boundaryObj) this.boundaryObj.visible = on;
  }

  resetCamera() {
    this.camera.position.set(0, 1.4, 2.0);
    this.controls.target.set(0, 0, 0);
    this.controls.update();
  }

  syncCamera(other) {
    if (this._syncing) return;
    this._syncing = true;
    this.camera.position.copy(other.camera.position);
    this.camera.quaternion.copy(other.camera.quaternion);
    this.controls.target.copy(other.controls.target);
    this.controls.update();
    this._syncing = false;
  }

  start() {
    if (this.animId) return;
    const loop = () => {
      this.animId = requestAnimationFrame(loop);
      this.controls.update();
      this._resize();
      this.renderer.render(this.scene, this.camera);
    };
    loop();
  }

  stop() {
    if (this.animId) {
      cancelAnimationFrame(this.animId);
      this.animId = null;
    }
  }

  _resize() {
    const parent = this.canvas.parentElement;
    if (!parent) return;
    const w = parent.clientWidth;
    const h = parent.clientHeight;
    if (this.canvas.width !== w || this.canvas.height !== h) {
      this.renderer.setSize(w, h, false);
      this.camera.aspect = w / h;
      this.camera.updateProjectionMatrix();
    }
  }

  dispose() {
    this.stop();
    this._clearObjects();
    this.renderer.dispose();
  }
}

// ============================================================
// GALLERY CARD THUMBNAIL RENDERER (single shared WebGL context)
// ============================================================
const _thumbRenderer = (() => {
  const offCanvas = document.createElement("canvas");
  offCanvas.width = 400;
  offCanvas.height = 280;
  const renderer = new THREE.WebGLRenderer({ canvas: offCanvas, antialias: true, preserveDrawingBuffer: true });
  renderer.setPixelRatio(1.5);
  renderer.setSize(400, 280, false);
  return renderer;
})();

function renderThumbnail(meshData, labelField, colormap) {
  const scene = buildScene();
  const camera = new THREE.PerspectiveCamera(35, 400 / 280, 0.01, 100);
  camera.position.set(0, 1.6, 2.0);
  camera.lookAt(0, 0, 0);

  const geo = buildMeshGeometry(meshData, labelField, colormap);
  const mesh = createMeshObject(geo);
  mesh.rotation.y = 0.3;
  scene.add(mesh);

  _thumbRenderer.render(scene, camera);
  const dataUrl = _thumbRenderer.domElement.toDataURL("image/png");

  geo.dispose();
  mesh.material.dispose();

  return dataUrl;
}

// ============================================================
// UI RENDER FUNCTIONS
// ============================================================
function renderSidebar() {
  const list = document.getElementById("sample-list");
  const filtered = getFilteredSamples();
  list.innerHTML = "";

  for (const s of filtered) {
    const li = document.createElement("li");
    li.dataset.idx = s.id;
    if (state.currentSampleIdx === s.id) li.classList.add("active");

    let badges = "";
    if (s.has_gt) badges += '<span class="badge badge-gt">GT</span>';
    if (s.has_pred) badges += '<span class="badge badge-pred">PRED</span>';

    li.innerHTML = `
      <span class="s-name" title="${s.name}">${s.name}</span>
      <span class="s-meta">
        <span>V: ${s.vertex_count.toLocaleString()}</span>
        <span>F: ${s.face_count.toLocaleString()}</span>
        <span>E: ${(s.edge_count || 0).toLocaleString()}</span>
      </span>
      <span class="s-badges">${badges}</span>
    `;
    li.addEventListener("click", () => openSample(s.id));
    list.appendChild(li);
  }
}

function getFilteredSamples() {
  let items = [...state.samples];
  if (state.searchQuery) {
    const q = state.searchQuery.toLowerCase();
    items = items.filter((s) => s.name.toLowerCase().includes(q));
  }
  if (state.sortBy === "vertices") items.sort((a, b) => b.vertex_count - a.vertex_count);
  else if (state.sortBy === "faces") items.sort((a, b) => b.face_count - a.face_count);
  else items.sort((a, b) => a.name.localeCompare(b.name));
  return items;
}

async function renderGallery() {
  const grid = document.getElementById("gallery-grid");
  grid.innerHTML = "";

  const filtered = getFilteredSamples();

  for (const s of filtered) {
    const card = document.createElement("div");
    card.className = "mesh-card";
    card.dataset.idx = s.id;

    const img = document.createElement("div");
    img.className = "card-thumb";
    img.style.backgroundSize = "contain";
    img.style.backgroundRepeat = "no-repeat";
    img.style.backgroundPosition = "center";

    let badges = "";
    if (s.has_gt) badges += '<span class="badge badge-gt">GT</span>';
    if (s.has_pred) badges += '<span class="badge badge-pred">PRED</span>';

    card.appendChild(img);

    const info = document.createElement("div");
    info.className = "card-info";
    info.innerHTML = `
      <span class="card-name" title="${s.name}">${s.name}</span>
      <span class="card-meta">
        <span>Vertices: ${s.vertex_count.toLocaleString()}</span>
        <span>Faces: ${s.face_count.toLocaleString()}</span>
      </span>
      <span class="card-badges">${badges}</span>
      <button class="btn-animate" data-idx="${s.id}" style="display:block; margin-top: 10px; width: 100%; padding: 6px 0; background: #3b82f6; color: white; border: none; border-radius: 4px; cursor: pointer; font-weight: bold;">Animate</button>
    `;
    card.appendChild(info);
    card.addEventListener("click", (e) => {
      if (e.target.classList.contains("btn-animate")) {
        e.stopPropagation();
        openAnimation(s.id);
      } else {
        openSample(s.id);
      }
    });
    grid.appendChild(card);

    const observer = new IntersectionObserver(
      async (entries) => {
        for (const entry of entries) {
          if (entry.isIntersecting) {
            observer.unobserve(img);
            try {
              const data = await fetchJSON(`/api/samples/${s.id}`);
              const lf = data.ground_truth || data.predictions || null;
              const cm = data.colormap || {};
              img.style.backgroundImage = `url(${renderThumbnail(data.mesh, lf, cm)})`;
            } catch (e) {
              console.warn("Failed to load card mesh", s.id, e);
            }
          }
        }
      },
      { threshold: 0.1 }
    );
    observer.observe(img);
  }
}

// ============================================================
// DETAIL VIEW
// ============================================================
async function openSample(idx) {
  state.currentSampleIdx = idx;
  switchView("detail");

  const data = await fetchJSON(`/api/samples/${idx}`);
  state.currentSampleData = data;

  document.getElementById("detail-title").textContent = data.name;
  renderDetailPanel(data);
  updateViewerForMode();
  renderSidebar();
}

function renderDetailPanel(data) {
  const mesh = data.mesh || {};
  const derived = state.displayMode === "pred" ? data.pred_derived : data.gt_derived;
  const boundaryCount = derived?.boundary_edge_count ?? 0;

  const mi = document.getElementById("mesh-info");
  mi.innerHTML = `
    <div class="info-row"><span class="label">Vertices</span><span class="value">${data.vertex_count.toLocaleString()}</span></div>
    <div class="info-row"><span class="label">Faces</span><span class="value">${data.face_count.toLocaleString()}</span></div>
    <div class="info-row"><span class="label">Edges</span><span class="value">${(mesh.edge_count || data.edge_count || 0).toLocaleString()}</span></div>
    <div class="info-row"><span class="label">Boundary Edges</span><span class="value">${boundaryCount.toLocaleString()}</span></div>
    <div class="info-row"><span class="label">Euler (V-E+F)</span><span class="value">${mesh.euler_characteristic ?? "—"}</span></div>
    <div class="info-row"><span class="label">Genus</span><span class="value">${mesh.genus ?? "—"}</span></div>
    <div class="info-row"><span class="label">GT Labels</span><span class="value">${data.has_gt ? (data.gt_type || "—") : "None"}</span></div>
    <div class="info-row"><span class="label">Pred Labels</span><span class="value">${data.has_pred ? (data.pred_type || "—") : "None"}</span></div>
    <div class="info-row"><span class="label">Coloring</span><span class="value" style="text-transform:capitalize">${state.vizMode} labels</span></div>
  `;

  // Legend – use the derived labels when in face vizMode
  const legend = document.getElementById("label-legend");
  legend.innerHTML = "";
  if (data.colormap) {
    const derivedSet = state.displayMode === "pred" ? data.pred_derived : data.gt_derived;
    let activeLF;
    if (state.displayMode === "plain") {
      activeLF = null;
    } else if (state.vizMode === "face" && derivedSet?.face_labels) {
      activeLF = derivedSet.face_labels;
    } else {
      activeLF = state.displayMode === "pred" ? data.predictions : data.ground_truth;
    }
    const counts = activeLF?.class_counts || {};
    for (const [lid, hex] of Object.entries(data.colormap)) {
      if (parseInt(lid) === -1) continue;
      const count = counts[lid] || 0;
      const div = document.createElement("div");
      div.className = "legend-item";
      div.innerHTML = `
        <span class="legend-swatch" style="background:${hex}"></span>
        <span class="legend-label">${labelName(parseInt(lid))}</span>
        <span class="legend-count">${count.toLocaleString()}</span>
      `;
      legend.appendChild(div);
    }
  }

  // Metrics (accuracy + IoU)
  const accSection = document.getElementById("accuracy-section");
  const metricsEl = document.getElementById("metrics-info");
  const iouEl = document.getElementById("iou-detail");
  if (data.full_metrics) {
    accSection.style.display = "";
    renderMetricsForLevel(data);
  } else if (data.accuracy != null) {
    accSection.style.display = "";
    const pct = (data.accuracy * 100).toFixed(1);
    metricsEl.innerHTML = `
      <div class="metric-card">
        <div class="metric-value">${pct}%</div>
        <div class="metric-label">Vertex Accuracy</div>
      </div>
    `;
    iouEl.innerHTML = "";
    document.getElementById("metrics-level-selector").style.display = "none";
  } else {
    accSection.style.display = "none";
  }

  // Class distribution bars (reflects vizMode)
  const distEl = document.getElementById("class-distribution");
  distEl.innerHTML = "";
  const derivedDist = state.displayMode === "pred" ? data.pred_derived : data.gt_derived;
  let distLF;
  if (state.vizMode === "face" && derivedDist?.face_labels) {
    distLF = derivedDist.face_labels;
  } else {
    distLF = state.displayMode === "pred" ? data.predictions : data.ground_truth;
  }
  const lf = distLF;
  if (lf && lf.class_counts) {
    const maxCount = Math.max(...Object.values(lf.class_counts));
    for (const [lid, count] of Object.entries(lf.class_counts)) {
      const hex = data.colormap?.[lid] || "#888";
      const pct = ((count / maxCount) * 100).toFixed(0);
      const div = document.createElement("div");
      div.className = "dist-bar-container";
      div.innerHTML = `
        <div class="dist-bar-label">
          <span>${labelName(parseInt(lid))}</span>
          <span>${count.toLocaleString()}</span>
        </div>
        <div class="dist-bar">
          <div class="dist-bar-fill" style="width:${pct}%;background:${hex}"></div>
        </div>
      `;
      distEl.appendChild(div);
    }
  }
}

function renderMetricsForLevel(data) {
  const fm = data.full_metrics;
  if (!fm) return;
  const level = state.metricsLevel;
  const m = fm[level];
  if (!m) return;

  document.getElementById("metrics-level-selector").style.display = "";

  const metricsEl = document.getElementById("metrics-info");
  const accPct = (m.accuracy * 100).toFixed(1);
  const miouPct = (m.mean_iou * 100).toFixed(1);
  metricsEl.innerHTML = `
    <div class="metric-cards-row">
      <div class="metric-card">
        <div class="metric-value">${accPct}%</div>
        <div class="metric-label">${level} Accuracy</div>
      </div>
      <div class="metric-card">
        <div class="metric-value iou-value">${miouPct}%</div>
        <div class="metric-label">Mean IoU</div>
      </div>
    </div>
    <div style="font-size:10px;color:var(--text-muted);margin-bottom:4px">
      ${m.count.toLocaleString()} ${level}s evaluated
    </div>
  `;

  const iouEl = document.getElementById("iou-detail");
  iouEl.innerHTML = "";
  const iouEntries = Object.entries(m.per_class_iou).sort((a, b) => parseInt(a[0]) - parseInt(b[0]));
  for (const [lid, val] of iouEntries) {
    const pct = (val * 100).toFixed(1);
    const hex = data.colormap?.[lid] || "#888";
    const div = document.createElement("div");
    div.className = "iou-row";
    div.innerHTML = `
      <span class="iou-swatch" style="background:${hex}"></span>
      <span class="iou-classname">${labelName(parseInt(lid))}</span>
      <div class="iou-bar-track"><div class="iou-bar-fill" style="width:${pct}%;background:${hex}"></div></div>
      <span class="iou-val">${pct}%</span>
    `;
    iouEl.appendChild(div);
  }
}

function updateViewerForMode() {
  const data = state.currentSampleData;
  if (!data) return;

  const container1 = document.getElementById("viewer-container");
  const container2 = document.getElementById("viewer-container-2");
  const canvas1 = document.getElementById("viewer-canvas");
  const canvas2 = document.getElementById("viewer-canvas-2");

  container1.querySelectorAll(".viewer-label").forEach((el) => el.remove());
  container2.querySelectorAll(".viewer-label").forEach((el) => el.remove());

  const isCompare = state.displayMode === "compare";
  container2.style.display = isCompare ? "" : "none";

  // Remove previous compare-sync listeners
  if (state._compareSyncHandlers) {
    const { v1: pv1, v2: pv2, h1, h2 } = state._compareSyncHandlers;
    pv1.controls.removeEventListener("change", h1);
    pv2.controls.removeEventListener("change", h2);
    state._compareSyncHandlers = null;
  }

  const vizOpts = { vizMode: state.vizMode };

  if (!state.viewers.main) {
    state.viewers.main = new MeshViewer(canvas1);
  }
  const v1 = state.viewers.main;

  if (isCompare) {
    if (!state.viewers.secondary) {
      state.viewers.secondary = new MeshViewer(canvas2);
    }
    const v2 = state.viewers.secondary;

    v1.setMesh(data.mesh, data.ground_truth, data.colormap,
      { ...vizOpts, derivedLabels: data.gt_derived });
    v2.setMesh(data.mesh, data.predictions, data.colormap,
      { ...vizOpts, derivedLabels: data.pred_derived });
    v2.syncCamera(v1);

    const h1 = () => v2.syncCamera(v1);
    const h2 = () => v1.syncCamera(v2);
    v1.controls.addEventListener("change", h1);
    v2.controls.addEventListener("change", h2);
    state._compareSyncHandlers = { v1, v2, h1, h2 };

    addViewerLabel(container1, "Ground Truth");
    addViewerLabel(container2, "Prediction");

    v1.start();
    v2.start();
  } else {
    if (state.viewers.secondary) {
      state.viewers.secondary.stop();
    }

    let lf = null;
    let derived = null;
    let label = "Plain Mesh";
    if (state.displayMode === "gt") {
      lf = data.ground_truth;
      derived = data.gt_derived;
      label = "Ground Truth";
    } else if (state.displayMode === "pred") {
      lf = data.predictions;
      derived = data.pred_derived;
      label = "Prediction";
    }

    const vizSuffix = state.vizMode === "face" ? " (face)" : " (vertex)";
    v1.setMesh(data.mesh, lf, data.colormap,
      { ...vizOpts, derivedLabels: derived });
    addViewerLabel(container1, state.displayMode === "plain" ? label : label + vizSuffix);
    v1.start();
  }

  syncOverlayToggles();
}

function syncOverlayToggles() {
  for (const viewer of [state.viewers.main, state.viewers.secondary]) {
    if (!viewer) continue;
    viewer.toggleWireframe(state.showWireframe);
    viewer.toggleEdges(state.showEdges);
    viewer.toggleBoundaries(state.showBoundaries);
  }
}

function addViewerLabel(container, text) {
  const lbl = document.createElement("div");
  lbl.className = "viewer-label";
  lbl.textContent = text;
  container.appendChild(lbl);
}

// ============================================================
// STATS VIEW
// ============================================================
async function renderStats() {
  const grid = document.getElementById("stats-grid");
  if (!state.datasetStats) {
    state.datasetStats = await fetchJSON("/api/dataset");
  }
  const ds = state.datasetStats;
  grid.innerHTML = "";

  // Overview card
  grid.innerHTML += `
    <div class="stats-card">
      <h3>Dataset Overview</h3>
      <div class="big-number">${ds.num_samples}</div>
      <div class="big-label">Total Samples</div>
      <div style="margin-top:16px">
        <div class="stats-row"><span class="sl">GT Classes</span><span class="sv">${ds.gt_classes.length}</span></div>
        <div class="stats-row"><span class="sl">Pred Classes</span><span class="sv">${ds.pred_classes.length}</span></div>
      </div>
    </div>
  `;

  // Vertex stats
  grid.innerHTML += `
    <div class="stats-card">
      <h3>Vertex Statistics</h3>
      <div class="stats-row"><span class="sl">Min</span><span class="sv">${ds.vertex_stats.min.toLocaleString()}</span></div>
      <div class="stats-row"><span class="sl">Max</span><span class="sv">${ds.vertex_stats.max.toLocaleString()}</span></div>
      <div class="stats-row"><span class="sl">Mean</span><span class="sv">${Math.round(ds.vertex_stats.mean).toLocaleString()}</span></div>
    </div>
  `;

  // Face stats
  grid.innerHTML += `
    <div class="stats-card">
      <h3>Face Statistics</h3>
      <div class="stats-row"><span class="sl">Min</span><span class="sv">${ds.face_stats.min.toLocaleString()}</span></div>
      <div class="stats-row"><span class="sl">Max</span><span class="sv">${ds.face_stats.max.toLocaleString()}</span></div>
      <div class="stats-row"><span class="sl">Mean</span><span class="sv">${Math.round(ds.face_stats.mean).toLocaleString()}</span></div>
    </div>
  `;

  // Accuracy card
  if (ds.accuracy.mean != null) {
    grid.innerHTML += `
      <div class="stats-card">
        <h3>Model Accuracy</h3>
        <div class="big-number">${(ds.accuracy.mean * 100).toFixed(1)}%</div>
        <div class="big-label">Mean Accuracy</div>
        <div style="margin-top:16px">
          <div class="stats-row"><span class="sl">Min</span><span class="sv">${(ds.accuracy.min * 100).toFixed(1)}%</span></div>
          <div class="stats-row"><span class="sl">Max</span><span class="sv">${(ds.accuracy.max * 100).toFixed(1)}%</span></div>
        </div>
      </div>
    `;
  }

  // Class distribution card
  if (ds.gt_class_distribution && Object.keys(ds.gt_class_distribution).length) {
    const maxVal = Math.max(...Object.values(ds.gt_class_distribution));
    let barsHtml = "";
    for (const [lid, count] of Object.entries(ds.gt_class_distribution)) {
      const hex = ds.gt_colormap?.[lid] || "#888";
      const pct = ((count / maxVal) * 100).toFixed(0);
      barsHtml += `
        <div class="bar-row">
          <span class="bar-swatch" style="background:${hex}"></span>
          <span class="bar-name">${labelName(parseInt(lid))}</span>
          <div class="bar-track"><div class="bar-fill" style="width:${pct}%;background:${hex}"></div></div>
          <span class="bar-value">${count.toLocaleString()}</span>
        </div>
      `;
    }
    grid.innerHTML += `
      <div class="stats-card" style="grid-column: span 2">
        <h3>GT Class Distribution (All Samples)</h3>
        <div class="bar-chart">${barsHtml}</div>
      </div>
    `;
  }
}

// ============================================================
// ANIMATIONS VIEW
// ============================================================
let animViewer = null;

async function openAnimation(idx) {
  state.currentAnimSampleIdx = idx;
  switchView("animations");

  const data = await fetchJSON(`/api/samples/${idx}`);
  state.currentAnimData = data;
  document.getElementById("anim-title").textContent = `Animating: ${data.name}`;

  const canvas = document.getElementById("viewer-canvas-anim");
  if (!animViewer) {
    animViewer = new MeshViewer(canvas);
    
    // override start method to support rotation
    const origStart = animViewer.start.bind(animViewer);
    animViewer.start = function() {
      if (this.animId) return;
      const loop = () => {
        this.animId = requestAnimationFrame(loop);
        if (state.isRotating && this.meshObj) {
          const r = 0.01;
          this.meshObj.rotation.y += r;
          if (this.wireframeObj) this.wireframeObj.rotation.y += r;
          if (this.edgeObj) this.edgeObj.rotation.y += r;
          if (this.boundaryObj) this.boundaryObj.rotation.y += r;
        }
        this.controls.update();
        this._resize();
        this.renderer.render(this.scene, this.camera);
      };
      loop();
    };
  }

  // Load GT mesh for animation by default
  let lf = data.has_gt ? data.ground_truth : null;
  let derived = data.has_gt ? data.gt_derived : null;
  
  animViewer.setMesh(data.mesh, lf, data.colormap, { vizMode: state.vizMode, derivedLabels: derived });
  animViewer.start();
}

// ============================================================
// VIEW SWITCHING
// ============================================================
function switchView(name) {
  state.currentView = name;

  document.querySelectorAll(".view").forEach((v) => v.classList.remove("active-view"));
  document.getElementById(`${name}-view`).classList.add("active-view");

  document.querySelectorAll(".tab-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.view === name);
  });

  if (name === "gallery") {
    stopDetailViewers();
    if (animViewer) animViewer.stop();
    renderGallery();
  } else if (name === "stats") {
    stopDetailViewers();
    if (animViewer) animViewer.stop();
    renderStats();
  } else if (name === "detail") {
    if (animViewer) animViewer.stop();
  } else if (name === "animations") {
    stopDetailViewers();
    if (state.currentSampleIdx !== null && state.currentAnimSampleIdx !== state.currentSampleIdx) {
      openAnimation(state.currentSampleIdx);
    } else if (state.currentAnimSampleIdx === null && state.samples.length > 0) {
      openAnimation(state.samples[0].id);
    } else if (animViewer) {
      animViewer.start();
    }
  }
}

function stopDetailViewers() {
  if (state.viewers.main) state.viewers.main.stop();
  if (state.viewers.secondary) state.viewers.secondary.stop();
}

// ============================================================
// EVENT BINDING
// ============================================================
function bindEvents() {
  // Tab buttons
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      if (btn.dataset.view === "detail" && state.currentSampleIdx == null) return;
      if (btn.dataset.view === "animations" && state.currentAnimSampleIdx == null && state.samples.length === 0) return;
      switchView(btn.dataset.view);
    });
  });

  // Mode buttons
  document.querySelectorAll(".mode-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".mode-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      state.displayMode = btn.dataset.mode;
      updateViewerForMode();
      if (state.currentSampleData) renderDetailPanel(state.currentSampleData);
    });
  });

  // Back button
  document.getElementById("btn-back").addEventListener("click", () => {
    switchView("gallery");
  });

  // Viz mode buttons (vertex / face)
  document.querySelectorAll(".viz-btn[data-viz]").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".viz-btn[data-viz]").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      state.vizMode = btn.dataset.viz;
      updateViewerForMode();
      if (state.currentSampleData) renderDetailPanel(state.currentSampleData);
    });
  });

  // Metrics level buttons (vertex / face / edge)
  document.querySelectorAll(".metrics-level-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".metrics-level-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      state.metricsLevel = btn.dataset.level;
      if (state.currentSampleData) renderMetricsForLevel(state.currentSampleData);
    });
  });

  // Toggle buttons (wireframe, edges, boundaries)
  document.querySelectorAll(".toggle-btn[data-toggle]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const key = btn.dataset.toggle;
      if (key === "wireframe") state.showWireframe = !state.showWireframe;
      else if (key === "edges") state.showEdges = !state.showEdges;
      else if (key === "boundaries") state.showBoundaries = !state.showBoundaries;
      btn.classList.toggle("active");
      syncOverlayToggles();
    });
  });

  // Animation Controls
  document.getElementById("btn-anim-rotate").addEventListener("click", (e) => {
    state.isRotating = !state.isRotating;
    e.target.classList.toggle("active", state.isRotating);
  });

  document.getElementById("btn-anim-record").addEventListener("click", (e) => {
    if (!animViewer) return;
    const canvas = document.getElementById("viewer-canvas-anim");
    
    if (!state.isRecording) {
      // Start recording
      const stream = canvas.captureStream(60); // Use 60fps for smoother motion
      
      const bitrate = 15000000; // 15 Mbps for extremely high quality
      let options = { mimeType: 'video/webm', videoBitsPerSecond: bitrate };
      if (MediaRecorder.isTypeSupported('video/webm; codecs=vp9')) {
        options = { mimeType: 'video/webm; codecs=vp9', videoBitsPerSecond: bitrate };
      } else if (MediaRecorder.isTypeSupported('video/webm; codecs=vp8')) {
        options = { mimeType: 'video/webm; codecs=vp8', videoBitsPerSecond: bitrate };
      } else if (MediaRecorder.isTypeSupported('video/mp4')) {
        options = { mimeType: 'video/mp4', videoBitsPerSecond: bitrate };
      }
      
      state.mediaRecorder = new MediaRecorder(stream, options);
      state.recordedChunks = [];
      
      state.mediaRecorder.ondataavailable = (event) => {
        if (event.data.size > 0) {
          state.recordedChunks.push(event.data);
        }
      };
      
      state.mediaRecorder.onstop = () => {
        const blob = new Blob(state.recordedChunks, { type: options.mimeType.split(';')[0] });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        const ext = options.mimeType.includes('mp4') ? 'mp4' : 'webm';
        a.download = `animation_${state.currentAnimData?.name || 'mesh'}.${ext}`;
        a.click();
        URL.revokeObjectURL(url);
      };
      
      state.mediaRecorder.start();
      state.isRecording = true;
      e.target.textContent = "Stop Recording";
      e.target.style.color = "#ffffff";
      e.target.style.background = "#ff5555";
      e.target.classList.add("active");
    } else {
      // Stop recording
      state.mediaRecorder.stop();
      state.isRecording = false;
      e.target.textContent = "Record Video";
      e.target.style.color = "#ff5555";
      e.target.style.background = "";
      e.target.classList.remove("active");
    }
  });

  document.getElementById("bg-upload").addEventListener("change", (e) => {
    const file = e.target.files[0];
    if (file && animViewer) {
      const url = URL.createObjectURL(file);
      const loader = new THREE.TextureLoader();
      loader.load(url, (texture) => {
        texture.colorSpace = THREE.SRGBColorSpace;
        animViewer.scene.background = texture;
      });
    }
  });

  // Animations View Overlays
  document.querySelectorAll(".anim-toggle-btn[data-anim-toggle]").forEach((btn) => {
    btn.addEventListener("click", () => {
      if (!animViewer) return;
      const key = btn.dataset.animToggle;
      btn.classList.toggle("active");
      const isActive = btn.classList.contains("active");
      if (key === "wireframe") animViewer.toggleWireframe(isActive);
      else if (key === "edges") animViewer.toggleEdges(isActive);
      else if (key === "boundaries") animViewer.toggleBoundaries(isActive);
    });
  });

  // Animation Color Pickers
  document.getElementById("anim-mesh-color").addEventListener("input", (e) => {
    if (animViewer && animViewer.meshObj) {
      animViewer.meshObj.material.vertexColors = false;
      animViewer.meshObj.material.color.set(e.target.value);
      animViewer.meshObj.material.needsUpdate = true;
    }
  });

  document.getElementById("anim-bg-color").addEventListener("input", (e) => {
    if (animViewer) {
      animViewer.scene.background = new THREE.Color(e.target.value);
    }
  });

  // Search
  document.getElementById("search-input").addEventListener("input", (e) => {
    state.searchQuery = e.target.value;
    renderSidebar();
    if (state.currentView === "gallery") renderGallery();
  });

  // Sort
  document.getElementById("sort-select").addEventListener("change", (e) => {
    state.sortBy = e.target.value;
    renderSidebar();
    if (state.currentView === "gallery") renderGallery();
  });

  // Window resize
  window.addEventListener("resize", () => {
    if (state.viewers.main) state.viewers.main._resize();
    if (state.viewers.secondary) state.viewers.secondary._resize();
    if (animViewer) animViewer._resize();
  });

  // Keyboard shortcuts
  document.addEventListener("keydown", (e) => {
    if (e.target.tagName === "INPUT") return;
    if (e.key === "Escape" && state.currentView === "detail") {
      switchView("gallery");
    }
    if (state.currentView === "detail" && state.samples.length > 0) {
      if (e.key === "ArrowRight" || e.key === "ArrowDown") {
        e.preventDefault();
        const next = Math.min(state.currentSampleIdx + 1, state.samples.length - 1);
        openSample(next);
      }
      if (e.key === "ArrowLeft" || e.key === "ArrowUp") {
        e.preventDefault();
        const prev = Math.max(state.currentSampleIdx - 1, 0);
        openSample(prev);
      }
    }
  });
}

// ============================================================
// INIT
// ============================================================
async function init() {
  state.samples = await fetchJSON("/api/samples");
  document.getElementById("sample-count").textContent = `${state.samples.length} samples`;
  renderSidebar();
  renderGallery();
  bindEvents();
}

init();
