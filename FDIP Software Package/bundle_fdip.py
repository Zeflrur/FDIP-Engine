import base64
import json
import os
import re

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

def format_visual_title(raw):
    cleaned = re.sub(r"\.js$", "", str(raw or ""), flags=re.IGNORECASE)
    cleaned = re.sub(r"[._-]+", " ", cleaned).strip()
    if not cleaned:
        return "Custom Plugin"
    return " ".join(w[0].upper() + w[1:].lower() for w in cleaned.split())

def extract_meta(fname, code):
    title_m = re.search(r'^\s*//\s*@visualTitle:\s*(.+)', code, flags=re.MULTILINE)
    name_m = re.search(r'name\s*:\s*["\']([^"\']+)["\']', code)
    ver_m = re.search(r'version\s*:\s*["\']([^"\']+)["\']', code)
    doc_m = re.search(r'^\s*//\s*(?!@visualTitle)(.+)', code, flags=re.MULTILINE)
    raw_name = title_m.group(1).strip() if title_m else (name_m.group(1) if name_m else fname[:-3])
    return {
        "name": format_visual_title(raw_name),
        "file_slug": fname[:-3],
        "version": ver_m.group(1) if ver_m else "1.0.0",
        "lines": len(code.splitlines()),
        "summary": doc_m.group(1).strip() if doc_m else "Bundled FDIP module",
        "code": code,
    }

def build_loader_js(b64_payload, api_arg):
    return f"""
const BUNDLED_MODS = JSON.parse(decodeURIComponent(escape(atob("{b64_payload}"))));
(function() {{
  const db = document.getElementById("depthBadge");
  if (db) db.style.display = "none";

  const BUNDLED_SLUGS = new Set(BUNDLED_MODS.map(m => m.file_slug));
  BUNDLED_MODS.forEach(p => {{
    try {{
      new Function("{api_arg}", p.code)(window.{api_arg});
      if (typeof loadedPluginNames !== "undefined") loadedPluginNames.add(p.file_slug);
    }} catch (e) {{ console.error("Bundled module error:", p.name, e); }}
  }});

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
    const rows = BUNDLED_MODS.map((m, i) =>
      '<div style="display:flex;justify-content:space-between;align-items:center;padding:8px 0;border-bottom:1px solid #334155;gap:10px;">' +
      '<div><strong style="color:#38bdf8;">' + m.name + '</strong> <span style="color:#86efac;font-size:11px;">v' + m.version + '</span>' +
      '<div style="color:#94a3b8;font-size:11px;">' + m.summary + '</div></div>' +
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

def bundle_target(src_name, plugin_folder, out_name, hook_call, api_arg, versioned_prefix=None):
    src_path = os.path.join(BASE_DIR, src_name)
    if not os.path.exists(src_path):
        return
    with open(src_path, "r", encoding="utf-8") as f:
        src = f.read()

    p_dir = os.path.join(BASE_DIR, plugin_folder)
    plugins = []
    if os.path.isdir(p_dir):
        for fname in sorted(os.listdir(p_dir)):
            if fname.endswith(".js"):
                with open(os.path.join(p_dir, fname), "r", encoding="utf-8") as pf:
                    code = pf.read()
                    if not code.lstrip().startswith("// Deleted"):
                        plugins.append(extract_meta(fname, code))

    if hook_call not in src:
        raise RuntimeError(f"Hook '{hook_call}' not found in {src_name}")

    n_mods = len(plugins)
    version_tag = f"V1.{n_mods:02d}"

    # Update visible version text inside the HTML header automatically
    src = re.sub(r"\bV1\.\d+\b", version_tag, src)

    b64_str = base64.b64encode(json.dumps(plugins).encode("utf-8")).decode("ascii")
    version_banner_js = (
        f'document.title = document.title.replace(/\\s*\\(V1\\.\\d+\\)/, "") + " ({version_tag})";\n'
        f'const _hdrTitle = document.querySelector("h1, h2");\n'
        f'if (_hdrTitle && !_hdrTitle.textContent.includes("{version_tag}")) {{\n'
        f'  _hdrTitle.textContent += " [{version_tag}]";\n'
        f'}}\n'
    )
    injected = version_banner_js + build_loader_js(b64_str, api_arg) + "\n" + hook_call

    parts = src.rsplit(hook_call, 1)
    bundled_src = injected.join(parts)

    out_path = os.path.join(BASE_DIR, out_name)
    with open(out_path, "w", encoding="utf-8") as out:
        out.write(bundled_src)
    print(f"Created {out_name} ({version_tag}) with {n_mods} bundled plugin(s).")

    if versioned_prefix:
        ver_filename = f"{versioned_prefix}_{version_tag}.py"
        ver_path = os.path.join(BASE_DIR, ver_filename)
        with open(ver_path, "w", encoding="utf-8") as vout:
            vout.write(bundled_src)
        print(f"Exported versioned milestone: {ver_filename}")

if __name__ == "__main__":
    bundle_target(
        "fdip_host.py",
        "plugins",
        "fdip_standalone.py",
        "fetchAndLoadPlugins();",
        "FDIP",
        versioned_prefix="fdip_host",
    )
    bundle_target(
        "fdip_sandbox.py",
        "sandbox_plugins",
        "fdip_sandbox_standalone.py",
        "loadSandboxPlugins();",
        "SANDBOX",
        versioned_prefix="fdip_sandbox",
    )
