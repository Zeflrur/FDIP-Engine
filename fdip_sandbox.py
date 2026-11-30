# Copyright (c) 2026 Zeflrur. Licensed under the GNU Affero General Public License v3.0 or later (see LICENSE).
# SPDX-License-Identifier: AGPL-3.0-or-later
import http.server
import json
import os
import re
import socketserver
import threading
import webbrowser
from urllib.parse import urlparse

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
HOST_PLUGIN_DIR = os.path.join(BASE_DIR, "plugins")
SANDBOX_PLUGIN_DIR = os.path.join(BASE_DIR, "sandbox_plugins")
VERSION = "0.3.0"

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


HTML_PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<title>FDIP Lite Sandbox &amp; Updater</title>
<style>
  * { box-sizing: border-box; }
  body { margin: 0; background: #0f172a; color: #f8fafc; font-family: system-ui, sans-serif; padding: 14px; display: flex; flex-direction: column; gap: 12px; }
  .topbar { display: flex; justify-content: space-between; align-items: center; background: #1e293b; padding: 10px 14px; border-radius: 8px; border: 1px solid #334155; }
  h2 { margin: 0; font-size: 15px; color: #38bdf8; }
  .grid { display: grid; grid-template-columns: 1.15fr 1fr; gap: 12px; }
  .card { background: #1e293b; border: 1px solid #334155; border-radius: 8px; padding: 12px; display: flex; flex-direction: column; gap: 8px; }
  textarea { width: 100%; height: 250px; background: #090d16; color: #e2e8f0; border: 1px solid #334155; border-radius: 6px; padding: 10px; font-family: monospace; font-size: 12px; line-height: 1.45; resize: vertical; }
  input { background: #090d16; color: #f8fafc; border: 1px solid #475569; border-radius: 6px; padding: 6px 8px; font-size: 12px; }
  button { background: #334155; color: #fff; border: 1px solid #475569; border-radius: 6px; padding: 7px 12px; font-size: 12px; font-weight: 600; cursor: pointer; }
  button:disabled { opacity: 0.45; cursor: not-allowed; }
  button.primary { background: #38bdf8; color: #0f172a; border: none; }
  button.success { background: #22c55e; color: #052e16; border: none; }
  button.amber { background: #f59e0b; color: #0f172a; border: none; }
  .row { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
  #reportBox { background: #090d16; border: 1px solid #334155; border-radius: 6px; padding: 10px; font-family: monospace; font-size: 12px; min-height: 85px; white-space: pre-wrap; }
  #mountStage { background: #090d16; border: 1px dashed #475569; border-radius: 6px; padding: 10px; min-height: 120px; }
  .badge { font-size: 11px; padding: 3px 8px; border-radius: 999px; background: #334155; color: #e2e8f0; }
</style>
</head>
<body>
  <div class="topbar">
    <div class="row">
      <h2>FDIP Lite Sandbox</h2>
      <span id="depthBadge" class="badge">Tier 0 (Max Depth: 1)</span>
      <span id="gateBadge" class="badge">Status: Untested</span>
    </div>
    <div class="row" id="sandboxToolbar">
      <button class="amber" id="toggleUpdaterBtn">Sandbox Updater (<span id="sbCount">0</span>)</button>
    </div>
  </div>

  <div id="updaterDrawer" class="card" style="display:none; border-color:#f59e0b;">
    <div class="row" style="justify-content:space-between;">
      <strong style="color:#f59e0b; font-size:13px;">Sandbox Self-Updater (Installs to ./sandbox_plugins/)</strong>
      <button onclick="document.getElementById('updaterDrawer').style.display='none'">Close</button>
    </div>
    <div class="row">
      <input id="sbModName" placeholder="Upgrade name (e.g. line_numbers_and_version)" style="flex:1;" />
      <button class="amber" id="installSbBtn">Install Sandbox Upgrade</button>
    </div>
    <textarea id="sbModCode" style="height:120px;" placeholder="Paste sandbox upgrade plugin (function(SANDBOX){ ... })(window.SANDBOX)"></textarea>
  </div>

  <div class="grid">
    <div class="card" id="editorCard">
      <div class="row" style="justify-content:space-between;">
        <span style="font-size:12px; color:#94a3b8;">Host Plugin Code Under Test:</span>
        <span id="metaReadout" style="font-size:11px; color:#38bdf8;">No module parsed</span>
      </div>
      <div id="editorWrap" style="display:flex; width:100%;">
        <textarea id="codeArea" placeholder="Paste FDIP host plugin skeleton here..."></textarea>
      </div>
      <div class="row">
        <button class="primary" id="testBtn">Run / Retry Validation</button>
        <button class="success" id="promoteBtn" disabled>Promote to ./plugins/</button>
      </div>
    </div>

    <div class="card">
      <span style="font-size:12px; color:#94a3b8;">Verification &amp; Runtime Feedback:</span>
      <div id="reportBox">Waiting for code input...</div>
      <span style="font-size:12px; color:#94a3b8;">Live Mounted Preview Stage:</span>
      <div id="mountStage"></div>
    </div>
  </div>
<script>
const TAU = 2 * Math.PI;
let isVerified = false;
let verifiedName = "custom_plugin";
let verifiedCode = "";

const MOCK_UNITS = Array.from({ length: 36 }, (_, i) => ({
  x: Math.cos(i * 2.39996) * Math.sqrt(i) * 18,
  y: Math.sin(i * 2.39996) * Math.sqrt(i) * 18,
  r: 14, gen: i < 30 ? 0 : 1, step: i
}));

const MOCK_SESSIONS = Array.of(
  { id: 2, offset: 0.15, units: MOCK_UNITS, eta: 0.835, rEff: 138.0, status: "leader", rExpr: "r_step * sqrt(n + offset)", thetaExpr: "n * tau / (phi ** 2)" },
  { id: 1, offset: 0.00, units: MOCK_UNITS.slice(0, 28), eta: 0.742, rEff: 146.0, status: "overtaken", rExpr: "r_step * sqrt(n + offset)", thetaExpr: "n * tau / (phi ** 2)" }
);

function lockPromotion(reason) {
  isVerified = false;
  document.getElementById("promoteBtn").disabled = true;
  const badge = document.getElementById("gateBadge");
  badge.textContent = "Status: " + reason;
  badge.style.background = "#78350f";
  badge.style.color = "#fde68a";
}

function unlockPromotion(name, code) {
  isVerified = true;
  verifiedName = name;
  verifiedCode = code;
  document.getElementById("promoteBtn").disabled = false;
  const badge = document.getElementById("gateBadge");
  badge.textContent = "Status: PASS (Ready to Promote)";
  badge.style.background = "#14532d";
  badge.style.color = "#86efac";
}

function buildMockHostAPI(stageEl, onRuntimeErr) {
  stageEl.innerHTML = "";
  const api = {
    TAU, PHI: (1 + Math.sqrt(5)) / 2, PRESETS: {},
    getSessions: () => MOCK_SESSIONS,
    getLeader: () => MOCK_SESSIONS.at(0),
    getCheckpoints: () => Array.of({ attempt: 2, offset: 0.15, placed: 36, r_eff: 138.0, efficiency_pct: 83.5, outcome: "Target Reached" }),
    getConfig: () => ({ R: 150, r0: 14, targetN: 36, bounded: true, shape: "circle", rExpr: MOCK_SESSIONS.at(0).rExpr, thetaExpr: MOCK_SESSIONS.at(0).thetaExpr }),
    theoreticalMinRadius: (N, r0) => r0 * (Math.sqrt(N / ((TAU / 2) / Math.sqrt(12))) + 0.5),
    theoreticalRadiusFor: (units) => api.theoreticalMinRadius((units || []).length, ((units || [])[0] || { r: 10 }).r),
    registerFormula: (k, label) => { const d = document.createElement("div"); d.textContent = "+ Formula: " + label; stageEl.appendChild(d); },
    addToolbarButton: (label, fn) => {
      const b = document.createElement("button"); b.textContent = "[Toolbar] " + label;
      b.onclick = () => { try { fn(); } catch (e) { onRuntimeErr(e); } };
      stageEl.appendChild(b);
    },
    addCompletionAction: (label, fn) => {
      const b = document.createElement("button"); b.textContent = "[Action] " + label; b.className = "primary";
      b.onclick = () => { try { fn(); } catch (e) { onRuntimeErr(e); } };
      stageEl.appendChild(b);
    },
    onSweepComplete: (fn) => { try { fn(MOCK_SESSIONS.at(0), MOCK_SESSIONS); } catch (e) { onRuntimeErr(e); } },
    openPluginModal: (html) => {
      const box = document.createElement("div");
      box.style.cssText = "margin-top:8px;padding:8px;background:#1e293b;border:1px solid #38bdf8;border-radius:6px;";
      box.innerHTML = html;
      stageEl.appendChild(box);
    },
    closePluginModal: () => {},
    // Rendering helpers (simplified for the mock host; the real host draws the actual layout)
    layoutPrefs: { showRTheo: false },
    getContainerOutline: () => ({ shape: "circle", R: 150, bounded: true, vertices: null, extent: 150, area: Math.PI * 150 * 150 }),
    fitCanvas: (cvs) => ({ w: cvs.width, h: cvs.height, dpr: 1 }),
    watchCanvas: (cvs, fn) => { cvs._fdipRedraw = fn; try { fn(); } catch (e) { onRuntimeErr(e); } },
    renderLayout: (cvs) => {
      const ctx = cvs.getContext("2d");
      ctx.fillStyle = "#090d16"; ctx.fillRect(0, 0, cvs.width, cvs.height);
      return { scale: 1, w: cvs.width, h: cvs.height, cx: cvs.width / 2, cy: cvs.height / 2 };
    },
    registerSkeleton: (mod) => { api._captured = mod; }
  };
  return api;
}

window.SANDBOX = {
  DEPTH: 0,
  MAX_DEPTH: 1,
  getEditor: () => document.getElementById("codeArea"),
  getEditorWrap: () => document.getElementById("editorWrap"),
  getReportBox: () => document.getElementById("reportBox"),
  addSandboxToolbarButton: (label, fn) => {
    const b = document.createElement("button");
    b.textContent = label;
    b.onclick = fn;
    document.getElementById("sandboxToolbar").appendChild(b);
  },
  onTestRun: [],
  createReadOnlyMirror: () => {
    if (window.SANDBOX.DEPTH >= window.SANDBOX.MAX_DEPTH) {
      throw new Error("Depth Guard: Cannot nest beyond Tier 1 Mirror.");
    }
    return {
      DEPTH: 1,
      MAX_DEPTH: 1,
      MOCK_SESSIONS,
      buildMockHostAPI
    };
  }
};

window.addEventListener("error", (ev) => {
  const msg = ev.message || "Uncaught script error";
  document.getElementById("reportBox").style.color = "#ef4444";
  document.getElementById("reportBox").textContent = "RUNTIME ERROR (Promotion Locked):\n" + msg;
  lockPromotion("Runtime Error");
});

document.getElementById("codeArea").addEventListener("input", () => {
  lockPromotion("Modified - Retry Required");
});

document.getElementById("testBtn").addEventListener("click", () => {
  const code = document.getElementById("codeArea").value.trim();
  const report = document.getElementById("reportBox");
  const stage = document.getElementById("mountStage");
  if (!code) return;

  const fail = (err) => {
    report.style.color = "#ef4444";
    report.textContent = "FAILED:\n" + (err.stack || err.message || err);
    lockPromotion("Error Found");
  };

  const api = buildMockHostAPI(stage, fail);
  try {
    new Function("FDIP", code)(api);
    const mod = api._captured;
    let modName = "custom_plugin";
    let modVer = "unversioned";

    if (mod && mod.meta) {
      modName = mod.meta.name || modName;
      modVer = mod.meta.version || modVer;
      document.getElementById("metaReadout").textContent = modName + " v" + modVer;
      if (typeof mod.validate === "function") {
        const v = mod.validate(api);
        if (!v.ok) return fail("Missing API hooks: " + v.missing.join(", "));
      }
      if (typeof mod.dryRun === "function") {
        const d = mod.dryRun(api);
        if (!d.ok) return fail("Dry-run rejected: " + d.reason);
      }
      if (typeof mod.mount === "function") {
        mod.mount(api);
      }
    }

    report.style.color = "#22c55e";
    report.textContent = "PASS [" + modName + " (" + modVer + ")]\nAll checks succeeded. Click preview buttons below or Promote.";
    unlockPromotion(modName, code);
    window.SANDBOX.onTestRun.forEach(fn => { try { fn({ name: modName, version: modVer, ok: true }); } catch (e) {} });
  } catch (err) {
    fail(err);
    window.SANDBOX.onTestRun.forEach(fn => { try { fn({ name: "error", version: "-", ok: false }); } catch (e) {} });
  }
});

document.getElementById("promoteBtn").addEventListener("click", async () => {
  if (!isVerified || !verifiedCode) return;
  const res = await fetch("/api/promote", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name: verifiedName, code: verifiedCode })
  });
  const data = await res.json();
  document.getElementById("reportBox").textContent += "\n\nPROMOTED -> Saved to " + data.saved;
});

document.getElementById("toggleUpdaterBtn").addEventListener("click", () => {
  const d = document.getElementById("updaterDrawer");
  d.style.display = d.style.display === "none" ? "flex" : "none";
});

async function loadSandboxPlugins() {
  const res = await fetch("/api/sandbox_plugins");
  const list = await res.json();
  document.getElementById("sbCount").textContent = list.length;
  list.forEach(p => {
    try { new Function("SANDBOX", p.code)(window.SANDBOX); }
    catch (e) { console.error("Sandbox plugin error:", p.name, e); }
  });
}

document.getElementById("installSbBtn").addEventListener("click", async () => {
  const name = (document.getElementById("sbModName").value || "sb_upgrade").trim();
  const code = document.getElementById("sbModCode").value.trim();
  if (!code) return;
  await fetch("/api/install_sandbox_plugin", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name, code })
  });
  location.reload();
});

loadSandboxPlugins();
</script>
</body>
</html>
"""

class SandboxHandler(http.server.BaseHTTPRequestHandler):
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

        if path == "/api/sandbox_plugins":
            os.makedirs(SANDBOX_PLUGIN_DIR, exist_ok=True)
            items = []
            for fname in sorted(os.listdir(SANDBOX_PLUGIN_DIR)):
                if fname.endswith(".js"):
                    with open(os.path.join(SANDBOX_PLUGIN_DIR, fname), "r", encoding="utf-8") as f:
                        code = f.read()
                    # Tombstones stay listed: the Manage Loose Plugins UI filters them itself.
                    items.append({"name": fname[:-3], "code": code})
            return self._send_json(items)

        if path.startswith("/api/"):
            return self._send_json({"ok": False, "error": "Unknown endpoint"}, 404)

        if path in ("/", "/index.html"):
            return self._send_bytes(200, HTML_PAGE.encode("utf-8"), "text/html; charset=utf-8")

        self._send_json({"ok": False, "error": "Not found"}, 404)

    def do_POST(self):
        if not request_is_local(self.headers):
            return self._send_json({"ok": False, "error": "Forbidden"}, 403)
        path = urlparse(self.path).path
        if path not in ("/api/install_sandbox_plugin", "/api/promote"):
            return self._send_json({"ok": False, "error": "Unknown endpoint"}, 404)
        try:
            data = self._read_json()
            safe = safe_plugin_name(data.get("name"))
            code = data.get("code", "")
            if not isinstance(code, str):
                raise ValueError("'code' must be a string")
            if path == "/api/install_sandbox_plugin":
                folder, label = SANDBOX_PLUGIN_DIR, f"sandbox_plugins/{safe}.js"
            else:
                folder, label = HOST_PLUGIN_DIR, f"plugins/{safe}.js"
            os.makedirs(folder, exist_ok=True)
            with open(os.path.join(folder, f"{safe}.js"), "w", encoding="utf-8", newline="\n") as f:
                f.write(code)
            self._send_json({"ok": True, "saved": label})
        except Exception as exc:
            self._send_json({"ok": False, "error": str(exc)}, 400)


def main():
    os.makedirs(SANDBOX_PLUGIN_DIR, exist_ok=True)
    with socketserver.TCPServer(("127.0.0.1", 0), SandboxHandler) as httpd:
        port = httpd.server_address[1]
        url = f"http://127.0.0.1:{port}"
        print(f"FDIP Lite Sandbox v{VERSION} running at {url}")
        if not os.environ.get("FDIP_NO_BROWSER"):
            threading.Timer(0.4, lambda: webbrowser.open(url)).start()
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nShutting down FDIP Lite Sandbox.")

if __name__ == "__main__":
    main()


