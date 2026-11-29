#!/usr/bin/env python3
# Copyright (c) 2026 Zeflrur. Licensed under the GNU Affero General Public License v3.0 or later (see LICENSE).
# SPDX-License-Identifier: AGPL-3.0-or-later
"""
FDIP release bundler (bundle_fdip.py)
-------------------------------------
Bakes ./plugins/*.js into fdip_host.py and ./sandbox_plugins/*.js into
fdip_sandbox.py, producing single-file standalone builds:

    fdip_standalone.py          fdip_host_V1.0N.py
    fdip_sandbox_standalone.py  fdip_sandbox_V1.0N.py      (N = number of bundled plugins)

Usage:  python3 bundle_fdip.py [--root DIR]
Zero dependencies. If `node` happens to be installed, each plugin is also
syntax-checked and broken files are skipped (with a warning) instead of
being baked into a release.
"""
import argparse
import base64
import json
import os
import re
import shutil
import subprocess
import tempfile

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
VERSION_TOKEN = "__FDIP_VERSION__"   # optional: replaced inside the source if present


def format_visual_title(raw):
    cleaned = re.sub(r"\.js$", "", str(raw or ""), flags=re.IGNORECASE)
    cleaned = re.sub(r"[._-]+", " ", cleaned).strip()
    if not cleaned:
        return "Custom Plugin"
    return " ".join(w[0].upper() + w[1:].lower() for w in cleaned.split())


def is_tombstone(code):
    """Files the UI 'deletes' by overwriting them with a marker comment."""
    head = (code or "").lstrip()[:40]
    return head.startswith("// Deleted") or head.startswith("// removed")


def extract_meta(fname, code):
    title_m = re.search(r'^\s*//\s*@visualTitle:\s*(.+)', code, flags=re.MULTILINE)
    name_m = re.search(r'name\s*:\s*["\']([^"\']+)["\']', code)
    ver_m = re.search(r'version\s*:\s*["\']([^"\']+)["\']', code)
    doc_m = re.search(r'^[ \t]*//[ \t]*(?![ \t]|@visualTitle|Copyright|SPDX)(.+)', code, flags=re.MULTILINE)
    raw_name = title_m.group(1).strip() if title_m else (name_m.group(1) if name_m else fname[:-3])
    return {
        "name": format_visual_title(raw_name),
        "file_slug": fname[:-3],
        "version": ver_m.group(1) if ver_m else "1.0.0",
        "lines": len(code.splitlines()),
        "summary": doc_m.group(1).strip() if doc_m else "Bundled FDIP module",
        "code": code,
    }


def node_syntax_error(code):
    """Return an error string if node says the code is invalid, else None (also None if node is missing)."""
    node = shutil.which("node")
    if not node:
        return None
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as tmp:
        tmp.write(code)
        path = tmp.name
    try:
        res = subprocess.run([node, "--check", path], capture_output=True, text=True, timeout=20)
        return (res.stderr or "syntax error").strip().splitlines()[0] if res.returncode else None
    except Exception:
        return None
    finally:
        os.unlink(path)


def collect_plugins(folder):
    """Return (plugins, warnings) for a plugin folder, skipping anything unsafe to bake in."""
    plugins, warnings = [], []
    if not os.path.isdir(folder):
        return plugins, warnings
    seen = {}
    for fname in sorted(os.listdir(folder)):
        if not fname.endswith(".js"):
            continue
        key = fname.lower()
        if key in seen:
            warnings.append(f"SKIPPED {fname}: differs from {seen[key]} only by letter case (clashes on Windows/macOS).")
            continue
        seen[key] = fname
        with open(os.path.join(folder, fname), "r", encoding="utf-8") as f:
            code = f.read()
        if not code.strip() or is_tombstone(code):
            continue
        if re.search(r"^\s*//\s*@failedAutoDetect", code, flags=re.MULTILINE):
            warnings.append(f"SKIPPED {fname}: tagged @failedAutoDetect (re-validate it in the sandbox first).")
            continue
        err = node_syntax_error(code)
        if err:
            warnings.append(f"SKIPPED {fname}: syntax error ({err}).")
            continue
        plugins.append(extract_meta(fname, code))
    return plugins, warnings


def build_loader_js(b64_payload, api_arg):
    return f"""
const BUNDLED_MODS = JSON.parse(decodeURIComponent(escape(atob("{b64_payload}"))));
(function() {{
  const db = document.getElementById("depthBadge");
  if (db) db.style.display = "none";

  const BUNDLED_SLUGS = new Set(BUNDLED_MODS.map(m => m.file_slug));
  if (!window.FDIP_SAFE_MODE) {{
    BUNDLED_MODS.forEach(p => {{
      try {{
        new Function("{api_arg}", p.code)(window.{api_arg});
        if (typeof loadedPluginNames !== "undefined") loadedPluginNames.add(p.file_slug);
      }} catch (e) {{ console.error("Bundled module error:", p.name, e); }}
    }});
  }}

  const _origFetchBundle = window.fetch;
  window.fetch = async function(url, opts) {{
    const res = await _origFetchBundle.apply(this, arguments);
    if (typeof url === "string" && url === "/api/sandbox_plugins") {{
      const list = await res.json();
      const filtered = list.filter(item => !BUNDLED_SLUGS.has(item.name));
      return new Response(JSON.stringify(filtered), {{
        status: 200,
        headers: {{ "Content-Type": "application/json" }}
      }});
    }}
    return res;
  }};

  window._dlBundledMod = function(idx) {{
    const m = BUNDLED_MODS[idx];
    if (!m) return;
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([m.code], {{ type: "application/javascript" }}));
    a.download = (m.file_slug || "plugin") + ".js";
    a.click();
  }};

  function openBundledManifest() {{
    const old = document.getElementById("bundledManifestModal");
    if (old) old.remove();
    const esc = s => String(s).replace(/[&<>"]/g, c => ({{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}}[c]));
    const rows = BUNDLED_MODS.map((m, i) =>
      '<div style="display:flex;justify-content:space-between;align-items:center;padding:8px 0;border-bottom:1px solid #334155;gap:10px;">' +
      '<div><strong style="color:#38bdf8;">' + esc(m.name) + '</strong> <span style="color:#86efac;font-size:11px;">v' + esc(m.version) + '</span>' +
      '<div style="color:#94a3b8;font-size:11px;">' + esc(m.summary) + '</div></div>' +
      '<button onclick="window._dlBundledMod(' + i + ')">Download .js</button></div>'
    ).join("") || '<div style="color:#94a3b8;">No plugins bundled.</div>';

    const modal = document.createElement("div");
    modal.id = "bundledManifestModal";
    modal.style.cssText = "position:fixed;inset:0;background:rgba(2,6,23,0.82);display:flex;align-items:center;justify-content:center;z-index:9999;padding:16px;";
    modal.innerHTML =
      '<div style="background:#1e293b;border:1px solid #475569;border-radius:10px;max-width:600px;width:100%;padding:14px;color:#f8fafc;font-family:system-ui,sans-serif;">' +
      '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">' +
      '<strong style="color:#38bdf8;">Bundled Plugins (' + BUNDLED_MODS.length + ')</strong>' +
      '<button onclick="document.getElementById(\\'bundledManifestModal\\').remove()">Close</button></div>' +
      '<div style="max-height:320px;overflow-y:auto;">' + rows + '</div></div>';
    document.body.appendChild(modal);
  }}

  const label = "Bundled Plugins (" + BUNDLED_MODS.length + ")";
  if (window.FDIP && typeof FDIP.addToolbarButton === "function") {{
    FDIP.addToolbarButton(label, openBundledManifest);
  }} else if (window.SANDBOX && typeof SANDBOX.addSandboxToolbarButton === "function") {{
    SANDBOX.addSandboxToolbarButton(label, openBundledManifest);
  }}
}})();
"""


def bundle_target(root, src_name, plugin_folder, out_name, hook_call, api_arg, versioned_prefix=None):
    """Build one standalone file. Returns {"files": [...], "version": "V1.0N", "plugins": [...], "warnings": [...]}."""
    src_path = os.path.join(root, src_name)
    if not os.path.exists(src_path):
        return {"files": [], "version": None, "plugins": [], "warnings": [f"{src_name} not found"]}
    with open(src_path, "r", encoding="utf-8") as f:
        src = f.read()

    plugins, warnings = collect_plugins(os.path.join(root, plugin_folder))

    if hook_call not in src:
        raise RuntimeError(f"Hook '{hook_call}' not found in {src_name}")

    n_mods = len(plugins)
    version_tag = f"V1.{n_mods:02d}"
    src = src.replace(VERSION_TOKEN, version_tag)

    b64_str = base64.b64encode(json.dumps(plugins).encode("utf-8")).decode("ascii")
    version_banner_js = (
        f'document.title = document.title.replace(/\\s*\\(V1\\.\\d+\\)/, "") + " ({version_tag})";\n'
        f'const _hdrTitle = document.querySelector("h1, h2");\n'
        f'if (_hdrTitle && !_hdrTitle.textContent.includes("{version_tag}")) {{\n'
        f'  _hdrTitle.textContent += " [{version_tag}]";\n'
        f'}}\n'
    )
    injected = version_banner_js + build_loader_js(b64_str, api_arg) + "\n" + hook_call

    head, tail = src.rsplit(hook_call, 1)
    bundled_src = head + injected + tail

    files = []
    out_path = os.path.join(root, out_name)
    with open(out_path, "w", encoding="utf-8", newline="\n") as out:
        out.write(bundled_src)
    files.append(out_name)

    if versioned_prefix:
        ver_filename = f"{versioned_prefix}_{version_tag}.py"
        with open(os.path.join(root, ver_filename), "w", encoding="utf-8", newline="\n") as vout:
            vout.write(bundled_src)
        files.append(ver_filename)

    return {"files": files, "version": version_tag, "plugins": [p["file_slug"] for p in plugins], "warnings": warnings}


TARGETS = (
    ("fdip_host.py", "plugins", "fdip_standalone.py", "fetchAndLoadPlugins();", "FDIP", "fdip_host"),
    ("fdip_sandbox.py", "sandbox_plugins", "fdip_sandbox_standalone.py", "loadSandboxPlugins();", "SANDBOX", "fdip_sandbox"),
)


def main():
    ap = argparse.ArgumentParser(description="Bundle FDIP plugins into standalone single-file builds.")
    ap.add_argument("--root", default=SCRIPT_DIR, help="project folder (default: this script's folder)")
    args = ap.parse_args()
    root = os.path.abspath(args.root)
    for target in TARGETS:
        result = bundle_target(root, *target)
        for w in result["warnings"]:
            print("WARNING:", w)
        if result["files"]:
            print(f"Created {result['files'][0]} ({result['version']}) with {len(result['plugins'])} bundled plugin(s).")
            for extra in result["files"][1:]:
                print(f"Exported versioned milestone: {extra}")


if __name__ == "__main__":
    main()
