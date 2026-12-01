#!/usr/bin/env python3
# Copyright (c) 2026 Zeflrur. Licensed under the GNU Affero General Public License v3.0 or later (see LICENSE).
# SPDX-License-Identifier: AGPL-3.0-or-later
"""
FDIP Modular Host & Live Software Updater (fdip_host.py)
--------------------------------------------------------
Zero-dependency Python 3 host that runs the core FDIP Multi-Viewport Simulator
and dynamically loads modular plugins from a local `./plugins/` folder (or via
the built-in Software Updater modal) so new features can be added incrementally
without ever rewriting the core program.
"""

import http.server
import json
import os
import re
import socketserver
import sys
import threading
import webbrowser
from urllib.parse import urlparse

PLUGIN_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "plugins")
# Safe mode (set by the launcher): serve the core simulator with no plugins.
VERSION = "0.3.1"
SAFE_MODE = bool(os.environ.get("FDIP_SAFE_MODE"))

# --- Local-only request guard -------------------------------------------------
# These servers only ever talk to the page they serve on 127.0.0.1. Rejecting any
# other Host/Origin stops "drive-by" requests from other websites you may have
# open in the same browser (and DNS-rebinding tricks) from installing plugins.
MAX_BODY_BYTES = 2 * 1024 * 1024
_LOCAL_HOSTNAMES = ("127.0.0.1", "localhost")


def request_is_local(headers):
    host = headers.get("Host") or ""
    if host.rsplit(":", 1)[0] not in _LOCAL_HOSTNAMES:
        return False
    origin = headers.get("Origin")
    return origin is None or origin == "http://" + host


def safe_plugin_name(raw):
    name = re.sub(r"[^a-zA-Z0-9_-]", "_", str(raw or "")).strip("_")[:80]
    return name or "plugin"


def is_tombstone(code):
    """Files the UI 'deletes' by overwriting them with a marker comment."""
    head = (code or "").lstrip()[:40]
    return head.startswith("// Deleted") or head.startswith("// removed")


HTML_APP = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>FDIP Modular Host &amp; Software Updater (tau = 2pi)</title>
<style>
  :root {
    --bg: #0f172a; --panel: #1e293b; --border: #334155;
    --text: #f8fafc; --muted: #94a3b8; --accent: #38bdf8;
    --green: #22c55e; --purple: #a855f7; --red: #ef4444; --amber: #f59e0b;
  }
  * { box-sizing: border-box; font-family: system-ui, -apple-system, sans-serif; }
  body { margin: 0; background: var(--bg); color: var(--text); display: flex; height: 100vh; overflow: hidden; }
  #sidebar {
    width: 365px; background: var(--panel); border-right: 1px solid var(--border);
    padding: 12px; overflow-y: auto; display: flex; flex-direction: column; gap: 8px;
  }
  h1 { font-size: 16px; margin: 0 0 2px 0; color: var(--accent); }
  .card { background: #0f172a88; border: 1px solid var(--border); border-radius: 8px; padding: 9px; }
  .card-title { font-size: 11px; font-weight: 700; text-transform: uppercase; color: var(--muted); margin-bottom: 6px; letter-spacing: 0.04em; }
  .row { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-bottom: 5px; }
  label { font-size: 12px; color: var(--text); }
  select, input[type="text"], input[type="number"], textarea {
    background: #0f172a; color: var(--text); border: 1px solid var(--border);
    border-radius: 5px; padding: 4px 7px; font-size: 12px;
  }
  input[type="number"] { width: 72px; text-align: right; }
  input[type="text"], textarea { width: 100%; font-family: monospace; }
  input[type="range"] { width: 100%; accent-color: var(--accent); cursor: pointer; }
  button {
    background: #334155; color: var(--text); border: 1px solid #475569;
    border-radius: 6px; padding: 6px 10px; font-size: 12px; font-weight: 600; cursor: pointer;
  }
  button:hover { background: #475569; }
  button.primary { background: var(--accent); color: #0f172a; border: none; }
  button.primary.running { background: var(--red); color: #fff; }
  button.success { background: var(--green); color: #052e16; border: none; }
  button.amber { background: var(--amber); color: #1c1917; border: none; }
  .btn-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 6px; }
  #main { flex: 1; display: flex; flex-direction: column; position: relative; overflow: hidden; }
  #topbar {
    background: var(--panel); border-bottom: 1px solid var(--border);
    padding: 8px 14px; display: flex; justify-content: space-between; align-items: center; font-size: 12px; gap: 10px;
  }
  #statusBanner { font-weight: 600; color: var(--accent); }
  #metricsBanner { font-family: monospace; font-size: 11px; color: #e2e8f0; }
  #pluginToolbar { display: flex; gap: 6px; align-items: center; flex-wrap: wrap; }
  #completionPrompt {
    display: none; background: #052e16; border-bottom: 2px solid var(--green);
    padding: 9px 14px; align-items: center; justify-content: space-between; gap: 10px;
  }
  #completionPrompt.show { display: flex; }
  #viewportGrid {
    flex: 1; padding: 12px; display: grid; gap: 10px; overflow-y: auto;
    grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); align-content: start;
  }
  .attempt-card {
    background: #090d16; border: 2px solid var(--border); border-radius: 8px;
    display: flex; flex-direction: column; overflow: hidden;
  }
  .attempt-card.leader { border-color: var(--green); box-shadow: 0 0 14px rgba(34,197,94,0.35); }
  .attempt-card.overtaken { border-color: var(--red); box-shadow: 0 0 10px rgba(239,68,68,0.25); }
  .attempt-header {
    background: #1e293b; padding: 5px 9px; font-size: 11px;
    display: flex; justify-content: space-between; align-items: center;
  }
  .attempt-badge { padding: 1px 6px; border-radius: 4px; font-weight: 700; font-size: 10px; }
  .badge-leader { background: #14532d; color: #86efac; }
  .badge-overtaken { background: #7f1d1d; color: #fca5a5; }
  .badge-testing { background: #1e3a8a; color: #93c5fd; }
  .attempt-canvas { width: 100%; height: 240px; display: block; cursor: crosshair; }   /* height is refined by script */
  .modal-backdrop {
    display: none; position: fixed; inset: 0; background: #000000aa;
    align-items: center; justify-content: center; z-index: 50;
  }
  .modal-backdrop.open { display: flex; }
  .modal {
    background: var(--panel); border: 1px solid var(--border); border-radius: 10px;
    width: 820px; max-width: 95vw; max-height: 88vh; display: flex; flex-direction: column; padding: 16px; gap: 10px; overflow-y: auto;
  }
  .modal pre {
    background: #090d16; border: 1px solid var(--border); border-radius: 6px;
    padding: 10px; overflow: auto; max-height: 360px; font-size: 12px; color: #e2e8f0; margin: 0;
  }
  .hint { font-size: 11px; color: var(--muted); }
</style>
</head>
<body>

<div id="sidebar">
  <div>
    <h1>FDIP Modular Host</h1>
    <div class="hint">Core Engine + Live Plugin Updater (&tau; = 2&pi;)</div>
    <div class="hint"><a id="fdipAboutLink" href="#about" style="color:#38bdf8;text-decoration:none;">About</a></div>
  </div>

  <div class="card">
    <div class="card-title">1. Multi-Viewport &amp; Execution</div>
    <div class="row">
      <label>Visible Viewports (N)</label>
      <input type="number" id="viewportCountNum" value="1" min="1" max="16" step="1" />
    </div>
    <div class="row">
      <label>Execution Mode</label>
      <select id="execModeSelect">
        <option value="sequential">Sequential (One After Another)</option>
        <option value="parallel">Concurrent Batch (N Side-by-Side)</option>
      </select>
    </div>
    <div class="row">
      <label>Total Offset Attempts</label>
      <input type="number" id="maxAttemptsNum" value="6" min="1" max="100" step="1" />
    </div>
    <div class="row">
      <label>Offset Step Jitter</label>
      <input type="number" id="offsetStepNum" value="0.18" min="0.01" max="2.0" step="0.01" />
    </div>
  </div>

  <div class="card">
    <div class="card-title">2. Boundary &amp; Image Tracer</div>
    <div class="row">
      <label><input type="checkbox" id="enforceBoundaryCheck" checked /> Enforce Outer Boundary Clip</label>
    </div>
    <div class="row">
      <label>Container Shape</label>
      <select id="shapeSelect">
        <option value="circle">Circle</option>
        <option value="square">Square</option>
        <option value="hexagon">Hexagon</option>
        <option value="custom">Custom Traced Polygon</option>
      </select>
    </div>
    <div class="row">
      <label><input type="checkbox" id="drawToggle" /> Click-to-Draw Polygon</label>
      <button id="clearPolyBtn" style="padding:3px 7px;">Clear Trace</button>
    </div>
    <div class="row">
      <label>Trace PNG / JPG</label>
      <input type="file" id="bgFileInput" accept="image/png, image/jpeg, image/webp" style="width:180px; font-size:11px;" />
    </div>
    <div class="row">
      <label>Image Opacity</label>
      <input type="range" id="bgOpacity" min="0" max="1" step="0.05" value="0.35" style="width:140px;" />
      <button id="clearBgBtn" style="padding:3px 6px; font-size:11px;">Hide</button>
    </div>
  </div>

  <div class="card">
    <div class="card-title">3. Dimensions &amp; Auto-Scaling</div>
    <div class="row">
      <label>Outer Reference Radius (R_out)</label>
      <input type="number" id="outerRNum" value="160" step="1" />
    </div>
    <input type="range" id="outerRSlider" min="40" max="400" step="1" value="160" />

    <div class="row" style="margin-top:5px;">
      <label>Inner Unit Radius (r0)</label>
      <input type="number" id="innerRNum" value="16" step="0.5" />
    </div>
    <input type="range" id="innerRSlider" min="3" max="80" step="0.5" value="16" />

    <div class="row" style="margin-top:5px;">
      <label>Target Inner Units (N)</label>
      <input type="number" id="targetNNum" value="55" step="1" />
    </div>
    <input type="range" id="targetNSlider" min="1" max="300" step="1" value="55" />
  </div>

  <div class="card">
    <div class="card-title">4. Overlap &amp; Formula</div>
    <div class="row">
      <label><input type="checkbox" id="strictOverlap" checked /> Strict Tangent (0)</label>
      <div>
        <select id="overlapMode" disabled>
          <option value="ratio">ratio</option>
          <option value="units">units</option>
        </select>
        <input type="number" id="overlapNum" value="0" step="0.05" disabled style="width:58px;" />
      </div>
    </div>
    <input type="range" id="overlapSlider" min="-1" max="1" step="0.05" value="0" disabled />

    <div class="row" style="margin-top:6px;">
      <label>Placement Mode</label>
      <select id="placementMode">
        <option value="tangent">Tangent-Contact Snap</option>
        <option value="raw">Raw Formula Coordinates</option>
      </select>
    </div>
    <div class="row">
      <label>Growth Pattern</label>
      <select id="formulaPreset">
        <option value="swirl">Swirl (Golden Angle tau/phi^2)</option>
        <option value="branch">Branch (Hexagonal Shells)</option>
        <option value="wave">Wave (Harmonic Radial)</option>
        <option value="linear">Linear (Radial Rings)</option>
        <option value="log">Logarithmic Spiral</option>
        <option value="lava_lamp">Lava Lamp (Chaotic Flow)</option>
      </select>
    </div>
    <label>r(n) Expression</label>
    <input type="text" id="rExprInput" value="r_step * sqrt(n + offset)" style="margin-bottom:4px;" />
    <label>theta(n) Expression</label>
    <input type="text" id="thetaExprInput" value="n * tau / (phi ** 2) + offset * tau" />
  </div>

  <div class="card">
    <div class="card-title">5. Hardware Feed &amp; Options</div>
    <div class="row">
      <label>Hardware Preset</label>
      <select id="hardwarePreset">
        <option value="mobile">Mobile / Low-Power</option>
        <option value="laptop" selected>Laptop / Steam Deck</option>
        <option value="workstation">Workstation / HPC</option>
      </select>
    </div>
    <div class="row"><label><input type="checkbox" id="topSeedCheck" checked /> Start Seed at Top (when Bounded)</label></div>
    <div class="row"><label><input type="checkbox" id="stepDownCheck" checked /> Gen-1 Interstitial Step-Down Fill</label></div>
  </div>

  <div class="btn-grid">
    <button id="toggleRunBtn" class="primary">Start Sweep</button>
    <button id="openLogBtn">Attempt Ledger</button>
  </div>
</div>

<div id="main">
  <div id="topbar">
    <div>
      <div id="statusBanner">Ready &mdash; Core Host Loaded.</div>
      <div id="metricsBanner">Best &eta;: 0.00% | Completed: 0/6</div>
    </div>
    <div id="pluginToolbar">
      <button id="openUpdaterBtn" class="amber">Software Updater / Plugins (<span id="pluginCount">0</span>)</button>
    </div>
  </div>

  <div id="completionPrompt">
    <div>
      <strong style="color:#86efac;">Sweep Complete!</strong>
      <span id="promptSummaryText" style="font-size:12px; margin-left:8px;"></span>
    </div>
    <div id="promptActions" style="display:flex; gap:8px;">
      <button id="dismissPromptBtn">Dismiss</button>
    </div>
  </div>

  <div id="viewportGrid"></div>
</div>

<!-- Attempt Ledger Modal -->
<div id="logModal" class="modal-backdrop">
  <div class="modal">
    <div class="row">
      <h2 style="margin:0; font-size:15px; color:var(--accent);">Compressed Attempt &amp; Breach Ledger</h2>
      <div>
        <button id="clearLogBtn" style="margin-right:6px;">Clear</button>
        <button id="closeLogBtn">Close</button>
      </div>
    </div>
    <pre id="logContent">No runs logged yet.</pre>
  </div>
</div>

<!-- Software Updater / Plugin Installer Modal -->
<div id="updaterModal" class="modal-backdrop">
  <div class="modal">
    <div class="row">
      <h2 style="margin:0; font-size:15px; color:var(--amber);">FDIP Modular Software Updater &amp; Feature Drop-In</h2>
      <button id="closeUpdaterBtn">Close</button>
    </div>
    <div class="hint">
      Add new theorized features, analysis modals, or custom growth formulas as lightweight plugins without modifying the core simulator.
      Plugins are saved to <code>./plugins/</code> and auto-load every time you launch <code>fdip_host.py</code>.
    </div>
    <div class="row">
      <label>Plugin Module Name (e.g. <code>step2a_results</code>)</label>
      <input type="text" id="pluginNameInput" placeholder="my_feature_update" style="width:240px;" />
      <button id="reloadPluginsBtn">Reload ./plugins/</button>
    </div>
    <label>Paste Update / Feature Plugin Code (JS via <code>window.FDIP</code> API):</label>
    <textarea id="pluginCodeInput" rows="10" placeholder="// Paste plugin update code here and click Install & Apply Update..."></textarea>
    <div class="row">
      <span id="updaterStatus" class="hint">Installed plugins: none</span>
      <button id="installPluginBtn" class="success">Install &amp; Apply Update</button>
    </div>
  </div>
</div>

<!-- Dynamic Plugin Modal Container -->
<div id="pluginModalBackdrop" class="modal-backdrop">
  <div class="modal" id="pluginModalBody"></div>
</div>

<script>
const TAU = 2 * Math.PI;
const PHI = (1 + Math.sqrt(5)) / 2;

const PRESETS = {
  swirl: ["r_step * sqrt(n + offset)", "n * tau / (phi ** 2) + offset * tau"],
  branch: ["r_step * (1 + floor((n + offset) / 6))", "(n % 6) * (tau / 6) + 0.25 * floor(n / 6) + offset * tau"],
  wave: ["0.92 * r_step * sqrt(n) + 0.25 * r_step * sin(n * 0.7 + offset * tau)", "n * tau / (phi ** 2) + offset"],
  linear: ["r_step * (1 + floor(n / 8))", "(n % 8) * (tau / 8) + offset * tau"],
  log: ["r_step * exp(0.035 * (n + offset))", "n * 0.65 + offset * tau"],
  lava_lamp: ["0.95 * r_step * sqrt(n) * (1 + 0.15 * sin(n * 1.9 + offset * tau))", "n * 2.39996 + 0.4 * cos(n + offset)"]
};

const HARDWARE = {
  mobile: { batchSize: 6, delayMs: 22, maxSteps: 1200 },
  laptop: { batchSize: 18, delayMs: 10, maxSteps: 3500 },
  workstation: { batchSize: 60, delayMs: 2, maxSteps: 12000 }
};

let customPolygon = [];
let bgImage = null;
let sessions = [];
let checkpoints = [];
let running = false;
let timerId = null;
let leaderSessionId = null;
let nextAttemptIdx = 1;
let totalAttempts = 6;

// --- Public Plugin Extensibility API (window.FDIP) ---
const pluginHooks = { onSweepComplete: [] };
window.FDIP = {
  TAU, PHI, PRESETS,
  getSessions: () => sessions,
  getLeader: () => sessions[0] || null,
  getCheckpoints: () => checkpoints,
  // Rendering helpers shared with plugins (see renderLayout above).
  getContainerOutline: () => getContainerOutline(),
  renderLayout: (cvs, layout, opts) => renderLayout(cvs, layout, opts),
  fitCanvas: (cvs) => fitCanvasToCss(cvs),
  watchCanvas: (cvs, fn) => watchCanvas(cvs, fn),
  layoutPrefs: { showRTheo: false },   // shared view preferences (e.g. the optional R_theo ring)
  getConfig: () => ({
    R: parseFloat(document.getElementById("outerRNum").value) || 160,
    r0: parseFloat(document.getElementById("innerRNum").value) || 16,
    targetN: parseInt(document.getElementById("targetNNum").value) || 55,
    bounded: document.getElementById("enforceBoundaryCheck").checked,
    shape: document.getElementById("shapeSelect").value,
    rExpr: document.getElementById("rExprInput").value,
    thetaExpr: document.getElementById("thetaExprInput").value,
    customPolygon
  }),
  registerFormula: (key, label, rExpr, thetaExpr) => {
    PRESETS[key] = [rExpr, thetaExpr];
    const sel = document.getElementById("formulaPreset");
    if (![...sel.options].some(o => o.value === key)) {
      const opt = document.createElement("option");
      opt.value = key; opt.textContent = label;
      sel.appendChild(opt);
    }
  },
  addToolbarButton: (label, onClick, className = "") => {
    const btn = document.createElement("button");
    btn.textContent = label;
    btn.dataset.fdipLabel = label;
    if (className) btn.className = className;
    btn.addEventListener("click", onClick);
    const bar = document.getElementById("pluginToolbar");
    // Re-registering the same label (e.g. after a hot reload) replaces the old button.
    const old = Array.from(bar.children).find(b => b.dataset && b.dataset.fdipLabel === label);
    if (old) old.replaceWith(btn); else bar.appendChild(btn);
    return btn;
  },
  addCompletionAction: (label, onClick, className = "success") => {
    const btn = document.createElement("button");
    btn.textContent = label;
    if (className) btn.className = className;
    btn.dataset.fdipLabel = label;
    btn.addEventListener("click", onClick);
    const bar = document.getElementById("promptActions");
    const old = Array.from(bar.children).find(b => b.dataset && b.dataset.fdipLabel === label);
    if (old) old.replaceWith(btn); else bar.insertBefore(btn, document.getElementById("dismissPromptBtn"));
    return btn;
  },
  // `key` lets a plugin name its hook; by default the function's source is the key,
  // so a hot-reloaded plugin replaces its old hook instead of running twice.
  onSweepComplete: (fn, key) => {
    const k = key || String(fn);
    const list = pluginHooks.onSweepComplete;
    const i = list.findIndex(h => h._fdipKey === k);
    fn._fdipKey = k;
    if (i >= 0) list[i] = fn; else list.push(fn);
  },
  openPluginModal: (htmlContent) => {
    const body = document.getElementById("pluginModalBody");
    body.innerHTML = htmlContent;
    document.getElementById("pluginModalBackdrop").classList.add("open");
  },
  closePluginModal: () => {
    document.getElementById("pluginModalBackdrop").classList.remove("open");
  },
  theoreticalMinRadius: (N, r0) => r0 * (Math.sqrt(N / ((TAU / 2) / Math.sqrt(12))) + 0.5),
  // R_theo for a finished layout. Gen-1 interstitial units are much smaller than the primary units, so
  // counting every unit as full-size wildly overestimates the radius; use the area-equivalent count of
  // full-size units instead: N_eq = sum(r^2) / r_primary^2.
  theoreticalRadiusFor: (units) => {
    if (!units || !units.length) return 0;
    let r0 = 0;
    for (const u of units) r0 = Math.max(r0, u.r);
    if (r0 <= 0) return 0;
    let nEq = 0;
    for (const u of units) nEq += (u.r * u.r) / (r0 * r0);
    return FDIP.theoreticalMinRadius(nEq, r0);
  }
};

function bindAutoScale(numId, sliderId, isInt) {
  const numEl = document.getElementById(numId);
  const sldEl = document.getElementById(sliderId);
  numEl.addEventListener("input", () => {
    let v = parseFloat(numEl.value);
    if (isNaN(v) || v <= 0) return;
    if (isInt) v = Math.round(v);
    if (v > parseFloat(sldEl.max)) sldEl.max = isInt ? Math.ceil(v * 1.5) : (v * 1.5).toFixed(1);
    if (v < parseFloat(sldEl.min)) sldEl.min = isInt ? Math.max(1, Math.floor(v * 0.5)) : Math.max(0.5, v * 0.5).toFixed(1);
    sldEl.value = v;
    syncOverlapLimits();
    renderAllViewports();
  });
  sldEl.addEventListener("input", () => {
    let v = parseFloat(sldEl.value);
    numEl.value = isInt ? Math.round(v) : v;
    syncOverlapLimits();
    renderAllViewports();
  });
}

bindAutoScale("outerRNum", "outerRSlider", true);
bindAutoScale("innerRNum", "innerRSlider", false);
bindAutoScale("targetNNum", "targetNSlider", true);

function syncOverlapLimits() {
  const strict = document.getElementById("strictOverlap").checked;
  const modeEl = document.getElementById("overlapMode");
  const numEl = document.getElementById("overlapNum");
  const sldEl = document.getElementById("overlapSlider");
  const r0 = Math.max(0.5, parseFloat(document.getElementById("innerRNum").value) || 16);
  const minBound = modeEl.value === "ratio" ? -1.0 : -r0;
  const maxBound = modeEl.value === "ratio" ? 1.0 : r0;
  if (strict) {
    modeEl.disabled = true; numEl.disabled = true; sldEl.disabled = true;
    numEl.value = 0; sldEl.value = 0; return;
  }
  modeEl.disabled = false; numEl.disabled = false; sldEl.disabled = false;
  let cur = parseFloat(numEl.value);
  if (isNaN(cur)) cur = 0;
  if (cur > maxBound) cur = maxBound;
  if (cur < minBound * 2) cur = minBound * 2;
  sldEl.min = Math.min(minBound, cur);
  sldEl.max = maxBound;
  numEl.value = cur;
  sldEl.value = cur;
}

document.getElementById("strictOverlap").addEventListener("change", syncOverlapLimits);
document.getElementById("overlapMode").addEventListener("change", syncOverlapLimits);
document.getElementById("overlapNum").addEventListener("input", syncOverlapLimits);
document.getElementById("overlapSlider").addEventListener("input", () => {
  document.getElementById("overlapNum").value = document.getElementById("overlapSlider").value;
});

document.getElementById("formulaPreset").addEventListener("change", (e) => {
  const pair = PRESETS[e.target.value];
  if (pair) {
    document.getElementById("rExprInput").value = pair[0];
    document.getElementById("thetaExprInput").value = pair[1];
  }
});

document.getElementById("bgFileInput").addEventListener("change", (e) => {
  const file = e.target.files[0];
  if (!file) return;
  const reader = new FileReader();
  reader.onload = (ev) => {
    const img = new Image();
    img.onload = () => { bgImage = img; renderAllViewports(); };
    img.src = ev.target.result;
  };
  reader.readAsDataURL(file);
});

document.getElementById("bgOpacity").addEventListener("input", renderAllViewports);
document.getElementById("clearBgBtn").addEventListener("click", () => { bgImage = null; renderAllViewports(); });
document.getElementById("clearPolyBtn").addEventListener("click", () => { customPolygon = []; renderAllViewports(); });
document.getElementById("shapeSelect").addEventListener("change", renderAllViewports);
document.getElementById("enforceBoundaryCheck").addEventListener("change", renderAllViewports);
document.getElementById("viewportCountNum").addEventListener("change", () => { if (!running) buildIdleViewports(); });

function getAllowedOverlapUnits(r0) {
  if (document.getElementById("strictOverlap").checked) return 0;
  const mode = document.getElementById("overlapMode").value;
  const val = parseFloat(document.getElementById("overlapNum").value) || 0;
  return mode === "ratio" ? Math.max(-2.0, Math.min(1.0, val)) * r0 : Math.max(-2.0 * r0, Math.min(r0, val));
}

function getContainerVertices(shape, R) {
  if (shape === "custom" && customPolygon.length >= 3) return customPolygon;
  if (shape === "square") return [[-R, -R], [R, -R], [R, R], [-R, R]];
  if (shape === "hexagon") {
    const pts = [];
    for (let k = 0; k < 6; k++) pts.push([R * Math.cos(k * TAU / 6), R * Math.sin(k * TAU / 6)]);
    return pts;
  }
  return null;
}

function distToSegment(px, py, ax, ay, bx, by) {
  const vx = bx - ax, vy = by - ay, wx = px - ax, wy = py - ay;
  const c1 = vx * wx + vy * wy;
  if (c1 <= 0) return Math.hypot(px - ax, py - ay);
  const c2 = vx * vx + vy * vy;
  if (c2 <= c1) return Math.hypot(px - bx, py - by);
  const b = c1 / c2;
  return Math.hypot(px - (ax + b * vx), py - (ay + b * vy));
}

function containsCircle(x, y, unitR) {
  if (!document.getElementById("enforceBoundaryCheck").checked) return true;
  const shape = document.getElementById("shapeSelect").value;
  const R = parseFloat(document.getElementById("outerRNum").value) || 160;
  if (shape === "circle") return Math.hypot(x, y) + unitR <= R + 1e-6;
  if (shape === "square") return Math.abs(x) <= (R - unitR) + 1e-6 && Math.abs(y) <= (R - unitR) + 1e-6;
  const verts = getContainerVertices(shape, R);
  if (!verts || verts.length < 3) return Math.hypot(x, y) + unitR <= R;
  let inside = false;
  for (let i = 0, j = verts.length - 1; i < verts.length; j = i++) {
    const xi = verts[i][0], yi = verts[i][1], xj = verts[j][0], yj = verts[j][1];
    if (((yi > y) !== (yj > y)) && (x < (xj - xi) * (y - yi) / (yj - yi + 1e-12) + xi)) inside = !inside;
  }
  if (!inside) return false;
  for (let i = 0; i < verts.length; i++) {
    const a = verts[i], b = verts[(i + 1) % verts.length];
    if (distToSegment(x, y, a[0], a[1], b[0], b[1]) < unitR - 1e-6) return false;
  }
  return true;
}

function containerArea() {
  const shape = document.getElementById("shapeSelect").value;
  const R = parseFloat(document.getElementById("outerRNum").value) || 160;
  if (shape === "circle") return 0.5 * TAU * R * R;
  if (shape === "square") return 4 * R * R;
  const verts = getContainerVertices(shape, R);
  if (!verts || verts.length < 3) return 0.5 * TAU * R * R;
  let s = 0;
  for (let i = 0; i < verts.length; i++) {
    const a = verts[i], b = verts[(i + 1) % verts.length];
    s += a[0] * b[1] - b[0] * a[1];
  }
  return Math.abs(s) * 0.5;
}

function computeEnclosingRadius(units) {
  if (units.length === 0) return 0;
  let cx = 0, cy = 0;
  for (const u of units) { cx += u.x; cy += u.y; }
  cx /= units.length; cy /= units.length;
  let maxR = 0;
  for (const u of units) maxR = Math.max(maxR, Math.hypot(u.x - cx, u.y - cy) + u.r);
  return maxR;
}

function computeSessionEfficiency(units) {
  const bounded = document.getElementById("enforceBoundaryCheck").checked;
  let packed = 0;
  for (const u of units) packed += 0.5 * TAU * u.r * u.r;
  if (bounded) {
    const cArea = containerArea();
    return cArea > 0 ? packed / cArea : 0;
  }
  const rEff = computeEnclosingRadius(units);
  const hullArea = 0.5 * TAU * rEff * rEff;
  return hullArea > 0 ? packed / hullArea : 0;
}

function overlapsExisting(units, x, y, r, overlapUnits) {
  for (let i = 0; i < units.length; i++) {
    const u = units[i];
    if (Math.hypot(x - u.x, y - u.y) < (r + u.r) - overlapUnits - 1e-5) return true;
  }
  return false;
}

function findTopSeed(r0) {
  if (!document.getElementById("enforceBoundaryCheck").checked) return [0, 0];
  const R = parseFloat(document.getElementById("outerRNum").value) || 160;
  for (let y = R - r0; y >= -R + r0; y -= 1.0) {
    if (containsCircle(0, y, r0)) return [0, y];
    for (let dx = 1.0; dx <= R; dx += 1.0) {
      if (containsCircle(-dx, y, r0)) return [-dx, y];
      if (containsCircle(dx, y, r0)) return [dx, y];
    }
  }
  return null;
}

function snapToTangent(units, targetX, targetY, r0, overlapUnits) {
  if (units.length === 0) return null;
  const anchor = units[units.length - 1];
  const baseAng = Math.atan2(targetY - anchor.y, targetX - anchor.x);
  const pool = units.slice(-14).reverse();
  for (let p = 0; p < pool.length; p++) {
    const ref = pool[p];
    const touchDist = Math.max(0.5, (ref.r + r0) - overlapUnits);
    const candidates = [];
    for (let i = 0; i < 48; i++) {
      const sign = (i % 2 === 0) ? 1 : -1;
      const offset = Math.floor((i + 1) / 2) * (TAU / 48) * sign;
      const ang = baseAng + offset;
      const cx = ref.x + touchDist * Math.cos(ang);
      const cy = ref.y + touchDist * Math.sin(ang);
      if (!containsCircle(cx, cy, r0) || overlapsExisting(units, cx, cy, r0, overlapUnits)) continue;
      candidates.push({ score: Math.hypot(cx - targetX, cy - targetY) - cy * 0.2, cx, cy });
    }
    if (candidates.length > 0) {
      candidates.sort((a, b) => a.score - b.score);
      return [candidates[0].cx, candidates[0].cy];
    }
  }
  return null;
}

function evalCustomFormula(expr, n, rStep, r0, R, offset) {
  const fn = new Function(
    "n", "k", "r_step", "r0", "R", "offset", "tau", "pi", "phi", "sin", "cos", "tan", "sqrt", "log", "exp", "abs", "floor", "ceil",
    "return (" + expr + ");"
  );
  return fn(n, n, rStep, r0, R, offset, TAU, Math.PI, PHI, Math.sin, Math.cos, Math.tan, Math.sqrt, Math.log, Math.exp, Math.abs, Math.floor, Math.ceil);
}

function createAttemptSession(attemptIdx, offsetVal, r0) {
  let seed = [0, 0];
  const bounded = document.getElementById("enforceBoundaryCheck").checked;
  if (bounded && document.getElementById("topSeedCheck").checked) {
    const top = findTopSeed(r0);
    if (top) seed = top;
  }
  const units = [{ x: seed[0], y: seed[1], r: r0, gen: 0, step: 0 }];
  return {
    id: attemptIdx, offset: offsetVal, units, stepK: 1, done: false,
    eta: computeSessionEfficiency(units), rEff: r0, status: "testing", outcome: "Running...",
    rExpr: document.getElementById("rExprInput").value,
    thetaExpr: document.getElementById("thetaExprInput").value
  };
}

function updateLeaderPromotion() {
  if (sessions.length === 0) return;
  let best = sessions[0];
  for (const s of sessions) if (s.eta > best.eta) best = s;
  if (leaderSessionId !== null && leaderSessionId !== best.id) {
    const prev = sessions.find(s => s.id === leaderSessionId);
    if (prev) prev.status = "overtaken";
  }
  leaderSessionId = best.id;
  best.status = "leader";
  const idx = sessions.indexOf(best);
  if (idx > 0) { sessions.splice(idx, 1); sessions.unshift(best); }
}

// ---------------------------------------------------------------------------
// Rendering core. One renderer draws every layout (viewports, results, replay, plugins),
// so circles stay round everywhere and every container shape is drawn the same way.
// ---------------------------------------------------------------------------

// Size a canvas's pixel buffer to its on-screen (CSS) size, with sharp output on high-DPI screens.
// The canvas must have a CSS size (width/height or aspect-ratio); the buffer is made to match it.
function fitCanvasToCss(cvs) {
  const dpr = Math.max(1, Math.min(3, window.devicePixelRatio || 1));
  if (!cvs.style.width && !cvs.style.height && !cvs.style.aspectRatio && !cvs.className) {
    cvs.style.width = (cvs.clientWidth || cvs.width) + "px";      // unstyled canvas: freeze its size
    cvs.style.height = (cvs.clientHeight || cvs.height) + "px";   // so the buffer can never feed back
  }
  const w = Math.max(1, cvs.clientWidth || cvs.width);
  const h = Math.max(1, cvs.clientHeight || cvs.height);
  const pw = Math.round(w * dpr), ph = Math.round(h * dpr);
  if (cvs.width !== pw) cvs.width = pw;
  if (cvs.height !== ph) cvs.height = ph;
  return { w, h, dpr };
}

// Redraw a canvas whenever its on-screen size changes. The latest `fn` registered for a canvas
// wins (cvs._fdipRedraw), so a plugin can take over drawing of a canvas another plugin created.
function watchCanvas(cvs, fn) {
  cvs._fdipRedraw = fn;
  if (cvs._fdipRO || !window.ResizeObserver) { if (!window.ResizeObserver) fn(); return; }
  let last = "";
  cvs._fdipRO = new ResizeObserver(() => {
    if (!cvs.isConnected) { cvs._fdipRO.disconnect(); return; }
    const key = cvs.clientWidth + "x" + cvs.clientHeight + "@" + (window.devicePixelRatio || 1);
    if (key === last) return;
    last = key;
    try { if (cvs._fdipRedraw) cvs._fdipRedraw(); } catch (e) { console.error("Canvas redraw failed:", e); }
  });
  cvs._fdipRO.observe(cvs);
}

// Describes the container so plugins can draw it. Vertices are in math coordinates (y up).
function getContainerOutline() {
  const R = parseFloat(document.getElementById("outerRNum").value) || 160;
  const shapeValue = document.getElementById("shapeSelect").value;
  const verts = shapeValue === "circle" ? null : getContainerVertices(shapeValue, R);
  const polygon = !!(verts && verts.length >= 3);
  const extent = polygon ? verts.reduce((m, v) => Math.max(m, Math.hypot(v[0], v[1])), 0) : R;
  return {
    shape: polygon ? shapeValue : "circle",
    R: R,
    bounded: document.getElementById("enforceBoundaryCheck").checked,
    vertices: polygon ? verts.map(v => [v[0], v[1]]) : null,
    extent: extent,
    area: containerArea()
  };
}

// Draw a layout: container outline, optional reference rings, units. Returns the scale used.
// layout: { units, outline? }   opts: see the keys read below (all optional).
function renderLayout(cvs, layout, opts) {
  opts = opts || {};
  const fit = fitCanvasToCss(cvs);
  const w = fit.w, h = fit.h;
  const ctx = cvs.getContext("2d");
  ctx.setTransform(fit.dpr, 0, 0, fit.dpr, 0, 0);
  ctx.clearRect(0, 0, w, h);
  if (opts.background) { ctx.fillStyle = opts.background; ctx.fillRect(0, 0, w, h); }

  const outline = layout.outline || getContainerOutline();
  const units = layout.units || [];
  const extent = Math.max(1e-6, opts.extent || outline.extent);
  const scale = (Math.min(w, h) * (opts.fill || 0.43)) / extent;   // ONE scale for x and y: circles stay round
  const pal = Object.assign({
    gen0Fill: "rgba(34, 197, 94, 0.58)", gen0Stroke: "#e2e8f0",
    gen1Fill: "rgba(168, 85, 247, 0.78)", gen1Stroke: "#e2e8f0",
    activeFill: "rgba(245, 158, 11, 0.55)", activeStroke: "#fbbf24",
    ghostStroke: "rgba(100, 116, 139, 0.22)"
  }, opts.palette || {});

  ctx.save();
  ctx.translate(w / 2, h / 2);
  ctx.scale(scale, scale);
  if (opts.underlay) opts.underlay(ctx, scale);

  if (opts.showOutline !== false) {
    ctx.save();
    ctx.strokeStyle = outline.bounded ? "#38bdf8" : "#38bdf866";
    if (!outline.bounded) ctx.setLineDash([5 / scale, 5 / scale]);
    ctx.lineWidth = 2 / scale;
    ctx.beginPath();
    if (outline.vertices) {
      const v = outline.vertices;
      ctx.moveTo(v[0][0], -v[0][1]);
      for (let i = 1; i < v.length; i++) ctx.lineTo(v[i][0], -v[i][1]);
      ctx.closePath();
    } else {
      ctx.arc(0, 0, outline.R, 0, TAU);
    }
    ctx.stroke();
    ctx.restore();
  }
  if (opts.afterOutline) opts.afterOutline(ctx, scale);

  const rings = opts.rings || {};
  if (rings.rTheo > 0) {
    ctx.save(); ctx.setLineDash([6 / scale, 4 / scale]);
    ctx.strokeStyle = rings.rTheoColor || "#f59e0b"; ctx.lineWidth = 1.5 / scale;
    ctx.beginPath(); ctx.arc(0, 0, rings.rTheo, 0, TAU); ctx.stroke(); ctx.restore();
  }
  if (rings.rEff > 0) {
    ctx.strokeStyle = rings.rEffColor || "#22c55e"; ctx.lineWidth = (rings.rEffWidth || 2) / scale;
    ctx.beginPath(); ctx.arc(0, 0, rings.rEff, 0, TAU); ctx.stroke();
  }

  const count = opts.visibleCount == null ? units.length : opts.visibleCount;
  const minR = (opts.minRadiusPx || 0) / scale;
  const strokePx = (opts.unitStrokePx || 0.8) / scale;
  for (let i = 0; i < units.length; i++) {
    const u = units[i];
    const placed = i < count, active = i === opts.activeIndex;
    if (!placed && opts.showGhosts === false) continue;
    ctx.beginPath(); ctx.arc(u.x, -u.y, Math.max(u.r, minR), 0, TAU);
    if (active) {
      ctx.fillStyle = pal.activeFill; ctx.fill();
      ctx.strokeStyle = pal.activeStroke; ctx.lineWidth = 2.4 / scale; ctx.stroke();
      if (opts.guideLine) {
        ctx.save(); ctx.setLineDash([3 / scale, 3 / scale]);
        ctx.strokeStyle = pal.activeStroke; ctx.lineWidth = 1 / scale;
        ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(u.x, -u.y); ctx.stroke(); ctx.restore();
      }
    } else if (placed) {
      const g0 = (u.gen || 0) === 0;
      ctx.fillStyle = g0 ? pal.gen0Fill : pal.gen1Fill; ctx.fill();
      ctx.strokeStyle = g0 ? pal.gen0Stroke : pal.gen1Stroke; ctx.lineWidth = strokePx; ctx.stroke();
    } else {
      ctx.strokeStyle = pal.ghostStroke; ctx.lineWidth = 0.8 / scale; ctx.stroke();
    }
  }
  if (opts.overlay) opts.overlay(ctx, scale);
  ctx.restore();
  return { scale: scale, w: w, h: h, cx: w / 2, cy: h / 2 };
}

// --- Viewport cards (the main grid) ---------------------------------------
function layoutViewportCanvas(cvs) {
  // Square when there is room, never taller than ~60 % of the window, never shorter than 240 px.
  const cardW = cvs.parentElement ? cvs.parentElement.clientWidth : 340;
  const h = Math.round(Math.max(240, Math.min(cardW, window.innerHeight * 0.6)));
  if (cvs.style.height !== h + "px") cvs.style.height = h + "px";
}

let viewportResizeObserver = null;
function refreshViewportCanvases(grid, force) {
  grid.querySelectorAll("canvas.attempt-canvas").forEach(cvs => {
    layoutViewportCanvas(cvs);
    const key = cvs.clientWidth + "x" + cvs.clientHeight;
    if (!force && cvs._lastCss === key) return;      // unchanged: nothing to redraw (also prevents resize loops)
    cvs._lastCss = key;
    drawSingleViewport(cvs, cvs._sess);
  });
}
function watchViewportGrid(grid) {
  if (viewportResizeObserver || !window.ResizeObserver) return;
  viewportResizeObserver = new ResizeObserver(() => refreshViewportCanvases(grid, false));
  viewportResizeObserver.observe(grid);
}

function rebuildViewportDOM() {
  const grid = document.getElementById("viewportGrid");
  const maxViews = Math.max(1, parseInt(document.getElementById("viewportCountNum").value) || 1);
  const visible = sessions.slice(0, maxViews);
  grid.innerHTML = "";
  visible.forEach((sess) => {
    const card = document.createElement("div");
    card.className = "attempt-card " + (sess.status === "leader" ? "leader" : sess.status === "overtaken" ? "overtaken" : "");
    const badgeClass = sess.status === "leader" ? "badge-leader" : sess.status === "overtaken" ? "badge-overtaken" : "badge-testing";
    const badgeText = sess.status === "leader" ? "LEADER" : sess.status === "overtaken" ? "OVERTAKEN" : "TESTING";
    const header = document.createElement("div");
    header.className = "attempt-header";
    header.innerHTML = `<span><b>Attempt #${sess.id}</b> (off=${sess.offset.toFixed(2)}) &bull; \u03b7=${(sess.eta * 100).toFixed(2)}%</span><span class="attempt-badge ${badgeClass}">${badgeText}</span>`;
    const cvs = document.createElement("canvas");
    cvs.className = "attempt-canvas"; cvs._sess = sess;
    cvs.addEventListener("click", (e) => {
      if (!document.getElementById("drawToggle").checked || !cvs._viewScale) return;
      const rect = cvs.getBoundingClientRect();           // CSS pixels == drawing units after the DPR transform
      customPolygon.push([((e.clientX - rect.left) - rect.width / 2) / cvs._viewScale, (rect.height / 2 - (e.clientY - rect.top)) / cvs._viewScale]);
      document.getElementById("shapeSelect").value = "custom";
      renderAllViewports();
    });
    card.appendChild(header); card.appendChild(cvs); grid.appendChild(card);
  });
  // Cards only get their final width once ALL of them are in the grid, so size and draw in a second pass.
  refreshViewportCanvases(grid, true);
  watchViewportGrid(grid);
}

function drawSingleViewport(cvs, sess) {
  const outline = getContainerOutline();
  const R = outline.R;
  const shapeValue = document.getElementById("shapeSelect").value;
  const res = renderLayout(cvs, { units: sess && sess.units ? sess.units : [], outline: outline }, {
    // Never zoom below the nominal container size R: otherwise the view would jump while a custom polygon is being clicked out.
    extent: Math.max(outline.R, outline.extent, sess ? sess.rEff : 0, 80),
    showOutline: !(shapeValue === "custom" && customPolygon.length < 3),   // while still clicking out a polygon, show only the dots
    underlay: (ctx) => {
      if (!bgImage) return;
      ctx.save(); ctx.globalAlpha = parseFloat(document.getElementById("bgOpacity").value);
      const scale = Math.min((R * 2) / bgImage.width, (R * 2) / bgImage.height);
      ctx.drawImage(bgImage, -(bgImage.width * scale) / 2, -(bgImage.height * scale) / 2, bgImage.width * scale, bgImage.height * scale);
      ctx.restore();
    },
    afterOutline: (ctx, scale) => {
      if (customPolygon.length === 0) return;
      ctx.fillStyle = "#f59e0b";
      for (const pt of customPolygon) { ctx.beginPath(); ctx.arc(pt[0], -pt[1], 3.5 / scale, 0, TAU); ctx.fill(); }
    }
  });
  cvs._viewScale = res.scale;
}

function renderAllViewports() { rebuildViewportDOM(); }

function buildIdleViewports() {
  const nViews = Math.max(1, parseInt(document.getElementById("viewportCountNum").value) || 1);
  sessions = [];
  for (let i = 1; i <= nViews; i++) {
    sessions.push({ id: i, offset: 0, units: [], stepK: 0, done: true, eta: 0, rEff: 0, status: "testing", outcome: "Idle" });
  }
  rebuildViewportDOM();
}

function applyInterstitialStepDown(sess, r0, overlapUnits) {
  if (!document.getElementById("stepDownCheck").checked) return;
  const r1 = r0 * 0.154701;
  if (r1 < 1.5) return;
  const bounded = document.getElementById("enforceBoundaryCheck").checked;
  const scanR = bounded ? (parseFloat(document.getElementById("outerRNum").value) || 160) : computeEnclosingRadius(sess.units);
  const step = Math.max(r1 * 1.15, 2.5);
  for (let y = -scanR; y <= scanR; y += step) {
    for (let x = -scanR; x <= scanR; x += step) {
      if (containsCircle(x, y, r1) && !overlapsExisting(sess.units, x, y, r1, overlapUnits * 0.15)) {
        sess.units.push({ x, y, r: r1, gen: 1, step: sess.stepK });
      }
    }
  }
  sess.eta = computeSessionEfficiency(sess.units);
}

function stepSweep() {
  if (!running) return;
  const hw = HARDWARE[document.getElementById("hardwarePreset").value];
  const r0 = parseFloat(document.getElementById("innerRNum").value) || 16;
  const R = parseFloat(document.getElementById("outerRNum").value) || 160;
  const targetN = parseInt(document.getElementById("targetNNum").value) || 55;
  const overlapUnits = getAllowedOverlapUnits(r0);
  const mode = document.getElementById("placementMode").value;
  const bounded = document.getElementById("enforceBoundaryCheck").checked;
  const execMode = document.getElementById("execModeSelect").value;
  const nViews = Math.max(1, parseInt(document.getElementById("viewportCountNum").value) || 1);
  const jitter = parseFloat(document.getElementById("offsetStepNum").value) || 0.18;
  const rStep = Math.max(0.5, (2 * r0) - overlapUnits);
  const rExpr = document.getElementById("rExprInput").value;
  const tExpr = document.getElementById("thetaExprInput").value;

  const maxConcurrent = execMode === "parallel" ? nViews : 1;
  const activeCount = sessions.filter(s => !s.done).length;
  if (activeCount < maxConcurrent && nextAttemptIdx <= totalAttempts) {
    const toSpawn = Math.min(maxConcurrent - activeCount, totalAttempts - nextAttemptIdx + 1);
    for (let i = 0; i < toSpawn; i++) {
      const idx = nextAttemptIdx++;
      sessions.push(createAttemptSession(idx, (idx - 1) * jitter, r0));
    }
  }

  const activeSessions = sessions.filter(s => !s.done);
  if (activeSessions.length === 0 && nextAttemptIdx > totalAttempts) {
    running = false;
    updateLeaderPromotion();
    renderAllViewports();
    const btn = document.getElementById("toggleRunBtn");
    btn.textContent = "Start Sweep"; btn.classList.remove("running");
    const winner = sessions[0];
    const bestPct = winner ? (winner.eta * 100).toFixed(2) : "0.00";
    document.getElementById("statusBanner").textContent = "Sweep Complete! Leader: Attempt #" + (winner ? winner.id : 1) + " (" + bestPct + "%)";
    document.getElementById("promptSummaryText").textContent =
      "Leader: Attempt #" + (winner ? winner.id : 1) + " | Efficiency: " + bestPct + "% | Radius: " + (winner ? winner.rEff.toFixed(1) : "0.0");
    document.getElementById("completionPrompt").classList.add("show");
    pluginHooks.onSweepComplete.forEach(fn => { try { fn(winner, sessions); } catch (e) { console.error(e); } });
    return;
  }

  for (const sess of activeSessions) {
    for (let b = 0; b < hw.batchSize; b++) {
      if (sess.units.length >= targetN || sess.stepK > hw.maxSteps) {
        sess.done = true;
        sess.outcome = sess.units.length >= targetN ? "Target Reached" : "Step Cap Reached";
        applyInterstitialStepDown(sess, r0, overlapUnits);
        checkpoints.unshift({
          attempt: sess.id, offset: Number(sess.offset.toFixed(4)), placed: sess.units.length,
          r_eff: Number(sess.rEff.toFixed(2)), efficiency_pct: Number((sess.eta * 100).toFixed(2)), outcome: sess.outcome
        });
        document.getElementById("logContent").textContent = JSON.stringify(checkpoints, null, 2);
        break;
      }
      let rad, ang;
      try {
        rad = evalCustomFormula(rExpr, sess.stepK, rStep, r0, R, sess.offset);
        ang = evalCustomFormula(tExpr, sess.stepK, rStep, r0, R, sess.offset);
      } catch (err) {
        running = false;
        document.getElementById("statusBanner").textContent = "Auto-Halted: Formula Error - " + err.message;
        return;
      }
      const seed = sess.units[0] || { x: 0, y: 0 };
      const rawX = seed.x + rad * Math.cos(ang), rawY = seed.y + rad * Math.sin(ang);
      let cx = rawX, cy = rawY;
      if (mode === "tangent") {
        const snapped = snapToTangent(sess.units, rawX, rawY, r0, overlapUnits);
        if (!snapped) { sess.stepK++; continue; }
        cx = snapped[0]; cy = snapped[1];
      } else {
        if (bounded && !containsCircle(cx, cy, r0)) {
          if (Math.hypot(cx, cy) > R * 1.45) { sess.done = true; sess.outcome = "Outer Boundary Breach"; break; }
          sess.stepK++; continue;
        }
        if (overlapsExisting(sess.units, cx, cy, r0, overlapUnits)) { sess.stepK++; continue; }
      }
      sess.units.push({ x: cx, y: cy, r: r0, gen: 0, step: sess.stepK, rad, ang });
      sess.rEff = computeEnclosingRadius(sess.units);
      sess.eta = computeSessionEfficiency(sess.units);
      sess.stepK++;
    }
  }

  updateLeaderPromotion();
  renderAllViewports();
  const completedCount = sessions.filter(s => s.done).length;
  const bestPct = sessions.length > 0 ? (sessions[0].eta * 100).toFixed(2) : "0.00";
  document.getElementById("statusBanner").textContent = "Running (" + execMode + ")... Leader: Attempt #" + (sessions[0] ? sessions[0].id : 1);
  document.getElementById("metricsBanner").textContent = "Best \u03b7: " + bestPct + "% | Completed: " + completedCount + "/" + totalAttempts;
  timerId = setTimeout(stepSweep, hw.delayMs);
}

document.getElementById("toggleRunBtn").addEventListener("click", () => {
  if (running) {
    running = false; if (timerId) clearTimeout(timerId);
    const btn = document.getElementById("toggleRunBtn");
    btn.textContent = "Start Sweep"; btn.classList.remove("running");
    document.getElementById("statusBanner").textContent = "Stopped by User.";
    return;
  }
  document.getElementById("completionPrompt").classList.remove("show");
  totalAttempts = Math.max(1, parseInt(document.getElementById("maxAttemptsNum").value) || 6);
  sessions = []; leaderSessionId = null; nextAttemptIdx = 1; running = true;
  const btn = document.getElementById("toggleRunBtn");
  btn.textContent = "Stop Sweep"; btn.classList.add("running");
  stepSweep();
});

document.getElementById("dismissPromptBtn").addEventListener("click", () => document.getElementById("completionPrompt").classList.remove("show"));
document.getElementById("openLogBtn").addEventListener("click", () => document.getElementById("logModal").classList.add("open"));
document.getElementById("closeLogBtn").addEventListener("click", () => document.getElementById("logModal").classList.remove("open"));
document.getElementById("clearLogBtn").addEventListener("click", () => { checkpoints = []; document.getElementById("logContent").textContent = "Log cleared."; });

// --- Software Updater / Plugin Loader Logic ---
const loadedPluginNames = new Set();

async function fetchAndLoadPlugins() {
  try {
    const res = await fetch("/api/plugins");
    const list = await res.json();
    list.forEach(p => {
      if (!loadedPluginNames.has(p.name)) {
        try {
          new Function("FDIP", p.code)(window.FDIP);
          loadedPluginNames.add(p.name);
        } catch (err) {
          console.error("Plugin error in " + p.name, err);
        }
      }
    });
    document.getElementById("pluginCount").textContent = loadedPluginNames.size;
    document.getElementById("updaterStatus").textContent =
      loadedPluginNames.size > 0 ? "Active plugins: " + [...loadedPluginNames].join(", ") : "Installed plugins: none";
  } catch (e) {
    console.error("Failed to fetch plugins:", e);
  }
}

document.getElementById("openUpdaterBtn").addEventListener("click", () => document.getElementById("updaterModal").classList.add("open"));
document.getElementById("closeUpdaterBtn").addEventListener("click", () => document.getElementById("updaterModal").classList.remove("open"));
document.getElementById("reloadPluginsBtn").addEventListener("click", fetchAndLoadPlugins);

document.getElementById("installPluginBtn").addEventListener("click", async () => {
  const name = (document.getElementById("pluginNameInput").value || "custom_update").trim();
  const code = document.getElementById("pluginCodeInput").value.trim();
  if (!code) return;
  const res = await fetch("/api/install_plugin", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name, code })
  });
  const out = await res.json();
  if (out.ok) {
    document.getElementById("pluginCodeInput").value = "";
    await fetchAndLoadPlugins();
    document.getElementById("updaterStatus").textContent = "Installed & applied: " + out.saved;
  } else {
    document.getElementById("updaterStatus").textContent = "Error: " + out.error;
  }
});

syncOverlapLimits();
buildIdleViewports();
fetchAndLoadPlugins();
</script>
</body>
</html>
"""


# --- About dialog (license notice, source link, credits) --------------------------------------
# Shown from a small link in every FDIP web page. Deployers who run a modified version for others
# should point FDIP_SOURCE_URL at the repository that contains *their* modified source.
SOURCE_URL = os.environ.get("FDIP_SOURCE_URL", "https://github.com/Zeflrur/FDIP-Engine")

ABOUT_JS = r"""
(function () {
  const cfg = window.FDIP_ABOUT || {};
  function add(parent, tag, css, text) {
    const e = document.createElement(tag);
    if (css) e.style.cssText = css;
    if (text != null) e.textContent = text;
    parent.appendChild(e);
    return e;
  }
  function addLink(parent, label, href) {
    const a = add(parent, "a", "color:#38bdf8;", label);
    a.href = href; a.target = "_blank"; a.rel = "noopener noreferrer";
    return a;
  }
  function versionInfo() {
    const build = (document.title.match(/\((V1\.\d+)\)/) || [])[1];
    const lines = [cfg.app + " v" + cfg.version + (build ? " (build " + build + ")" : ""),
                   "License: AGPL-3.0-or-later", "Source: " + cfg.source,
                   "Browser: " + navigator.userAgent, "Screen: " + screen.width + "x" + screen.height + " @" + (window.devicePixelRatio || 1) + "x"];
    if (typeof loadedPluginNames !== "undefined" && loadedPluginNames.size !== undefined)
      lines.push("Plugins (" + loadedPluginNames.size + "): " + Array.from(loadedPluginNames).sort().join(", "));
    return lines.join("\n");
  }
  function close() {
    const m = document.getElementById("fdipAboutModal");
    if (m) m.remove();
    document.removeEventListener("keydown", onKey, true);
  }
  function onKey(e) { if (e.key === "Escape") { e.stopPropagation(); close(); } }
  function open() {
    close();
    const build = (document.title.match(/\((V1\.\d+)\)/) || [])[1];
    const wrap = add(document.body, "div", "position:fixed;inset:0;background:rgba(2,6,23,0.82);display:flex;align-items:center;justify-content:center;z-index:100000;padding:16px;");
    wrap.id = "fdipAboutModal";
    wrap.addEventListener("click", (e) => { if (e.target === wrap) close(); });
    const card = add(wrap, "div", "background:#1e293b;border:1px solid #475569;border-radius:10px;max-width:580px;width:100%;max-height:92vh;overflow:auto;padding:18px;color:#f8fafc;font:13px/1.5 system-ui,sans-serif;display:flex;flex-direction:column;gap:12px;");
    const head = add(card, "div", "display:flex;justify-content:space-between;align-items:flex-start;gap:10px;");
    const titles = add(head, "div");
    add(titles, "div", "font-size:17px;font-weight:700;color:#38bdf8;", "About FDIP Engine");
    add(titles, "div", "color:#94a3b8;", cfg.app + " \u00b7 version " + cfg.version + (build ? " \u00b7 build " + build : ""));
    const x = add(head, "button", "", "Close"); x.onclick = close;
    add(card, "div", "color:#cbd5e1;", "A zero-dependency, plugin-based engine for formula-driven layouts and packing (\u03c4 = 2\u03c0).");

    const lic = add(card, "div", "background:#0f172a;border:1px solid #334155;border-radius:8px;padding:10px;display:flex;flex-direction:column;gap:6px;");
    add(lic, "div", "font-size:11px;text-transform:uppercase;color:#94a3b8;", "License");
    add(lic, "div", "", "Copyright \u00a9 2026 Zeflrur. Free software under the GNU Affero General Public License, version 3 or (at your option) any later version.");
    add(lic, "div", "color:#fde68a;", "This program comes with ABSOLUTELY NO WARRANTY. You may redistribute and modify it under the terms of that license. If you run a modified version for other people over a network, the license requires you to offer them the corresponding source code.");
    const links = add(lic, "div", "display:flex;gap:14px;flex-wrap:wrap;");
    addLink(links, "Source code", cfg.source);
    addLink(links, "Report an issue", cfg.source.replace(/\/+$/, "") + "/issues");
    addLink(links, "License text", "https://www.gnu.org/licenses/agpl-3.0.html");

    const cr = add(card, "div", "background:#0f172a;border:1px solid #334155;border-radius:8px;padding:10px;display:flex;flex-direction:column;gap:4px;");
    add(cr, "div", "font-size:11px;text-transform:uppercase;color:#94a3b8;", "Credits");
    add(cr, "div", "", "Author & maintainer: Zeflrur");
    add(cr, "div", "", "Development assistance: Gemini (Google AI), session ref. FDIP-SANDBOX-PIPELINE-TAU; Claude (Anthropic)");
    add(cr, "div", "", "Roadmap and feature brainstorming: Claude (Anthropic)");
    add(cr, "div", "color:#94a3b8;font-size:12px;", "The AI systems were used as development tools. They are credited here for transparency and are not authors, owners or licensors of this project.");

    const row = add(card, "div", "display:flex;gap:8px;align-items:center;flex-wrap:wrap;");
    const copy = add(row, "button", "", "Copy version info");
    copy.onclick = () => {
      const text = versionInfo();
      const done = () => { copy.textContent = "Copied!"; setTimeout(() => { copy.textContent = "Copy version info"; }, 1800); };
      const fallback = () => {
        const t = add(document.body, "textarea", "position:fixed;opacity:0;", text);
        t.select(); try { document.execCommand("copy"); done(); } catch (err) { copy.textContent = "Copy not available"; }
        t.remove();
      };
      if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(text).then(done, fallback);
      else fallback();
    };
    add(row, "span", "color:#94a3b8;font-size:12px;", "Versions, browser and plugin list only. Nothing is sent anywhere.");
    document.addEventListener("keydown", onKey, true);
  }
  const link = document.getElementById("fdipAboutLink");
  if (link) {
    link.textContent = "v" + cfg.version + " \u00b7 AGPL-3.0+ \u00b7 About";
    link.href = "#about";
    link.title = "License, source code and credits";
    link.onclick = (e) => { e.preventDefault(); open(); };
  }
  window.fdipShowAbout = open;
})();
"""


def inject_about(page, app_name):
    cfg = json.dumps({"app": app_name, "version": VERSION, "source": SOURCE_URL}).replace("</", "<\\/")
    block = "<script>window.FDIP_ABOUT = " + cfg + ";</script>\n<script>" + ABOUT_JS + "</script>\n"
    return page.replace("</body>", block + "</body>", 1)


class ModularHandler(http.server.BaseHTTPRequestHandler):
    def _send_bytes(self, status, body, ctype):
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_json(self, payload, status=200):
        self._send_bytes(status, json.dumps(payload).encode("utf-8"), "application/json")

    def _read_json(self):
        ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        if ctype != "application/json":
            raise ValueError("Content-Type must be application/json")
        try:
            length = int(self.headers.get("Content-Length", 0))
        except ValueError:
            raise ValueError("Bad Content-Length")
        if length <= 0 or length > MAX_BODY_BYTES:
            raise ValueError("Request body missing or larger than 2 MB")
        data = json.loads(self.rfile.read(length).decode("utf-8"))
        if not isinstance(data, dict):
            raise ValueError("JSON object expected")
        return data

    def log_message(self, format, *args):
        pass

    def do_GET(self):
        if not request_is_local(self.headers):
            return self._send_json({"ok": False, "error": "Forbidden"}, 403)
        path = urlparse(self.path).path

        if path == "/api/plugins":
            plugins = []
            if not SAFE_MODE:
                os.makedirs(PLUGIN_DIR, exist_ok=True)
                for fname in sorted(os.listdir(PLUGIN_DIR)):
                    if fname.endswith(".js"):
                        with open(os.path.join(PLUGIN_DIR, fname), "r", encoding="utf-8") as f:
                            code = f.read()
                        if not is_tombstone(code):
                            plugins.append({"name": fname[:-3], "code": code})
            return self._send_json(plugins)

        if path.startswith("/api/"):
            return self._send_json({"ok": False, "error": "Unknown endpoint"}, 404)

        if path in ("/", "/index.html"):
            page = HTML_APP
            if SAFE_MODE:
                banner = ("<script>window.FDIP_SAFE_MODE=true;document.addEventListener('DOMContentLoaded',function(){"
                          "var b=document.createElement('div');b.textContent='SAFE MODE - plugins disabled';"
                          "b.style.cssText='position:fixed;top:0;left:50%;transform:translateX(-50%);z-index:99999;"
                          "background:#78350f;color:#fde68a;padding:2px 12px;font:700 11px system-ui;border-radius:0 0 6px 6px;';"
                          "document.body.appendChild(b);});</script>")
                page = page.replace("</head>", banner + "</head>", 1)
            page = inject_about(page, "FDIP Modular Host")
            return self._send_bytes(200, page.encode("utf-8"), "text/html; charset=utf-8")

        self._send_json({"ok": False, "error": "Not found"}, 404)

    def do_POST(self):
        if not request_is_local(self.headers):
            return self._send_json({"ok": False, "error": "Forbidden"}, 403)
        path = urlparse(self.path).path
        if path != "/api/install_plugin":
            return self._send_json({"ok": False, "error": "Unknown endpoint"}, 404)
        try:
            data = self._read_json()
            safe_name = safe_plugin_name(data.get("name"))
            code = data.get("code", "")
            if not isinstance(code, str):
                raise ValueError("'code' must be a string")
            os.makedirs(PLUGIN_DIR, exist_ok=True)
            with open(os.path.join(PLUGIN_DIR, f"{safe_name}.js"), "w", encoding="utf-8", newline="\n") as f:
                f.write(code)
            self._send_json({"ok": True, "saved": f"{safe_name}.js"})
        except Exception as exc:
            self._send_json({"ok": False, "error": str(exc)}, 400)


def main():
    os.makedirs(PLUGIN_DIR, exist_ok=True)
    port, explicit = 8765, False
    if len(sys.argv) > 1 and sys.argv[1].isdigit():
        port, explicit = int(sys.argv[1]), True

    try:
        httpd = socketserver.TCPServer(("127.0.0.1", port), ModularHandler)
    except OSError:
        if explicit:
            raise
        # Default port is busy (e.g. another host is already running): use any free port.
        httpd = socketserver.TCPServer(("127.0.0.1", 0), ModularHandler)

    with httpd:
        port = httpd.server_address[1]
        url = f"http://127.0.0.1:{port}"
        print(f"FDIP Modular Host v{VERSION} running at {url}")
        print(f"Plugin directory: {PLUGIN_DIR}")
        if SAFE_MODE:
            print("SAFE MODE: plugins are disabled.")
        if not os.environ.get("FDIP_NO_BROWSER"):
            threading.Timer(0.6, lambda: webbrowser.open(url)).start()
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nShutting down FDIP Modular Host.")


if __name__ == "__main__":
    main()
