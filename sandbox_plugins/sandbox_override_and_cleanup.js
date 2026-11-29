// @visualTitle: Sandbox Override And Cleanup
// Sandbox Upgrade: sandbox_override_and_cleanup.js
// Copyright (c) 2026 Zeflrur. SPDX-License-Identifier: AGPL-3.0-or-later
(function(SANDBOX) {
  // Plugins load alphabetically and this one needs buttons that unified_sandbox_ui creates later,
  // so it retries until they exist instead of silently giving up.
  function init() {
  const oldOverride = document.getElementById("forceSbOverrideBtn");
  if (oldOverride) oldOverride.remove();

  const editor = SANDBOX.getEditor();
  const report = SANDBOX.getReportBox();
  const promoteSbBtn = document.getElementById("promoteSandboxBtn");
  const pushFdipBtn = document.getElementById("pushFdipHostBtn");
  const testBtn = document.getElementById("testBtn");
  if (!editor || !report || !promoteSbBtn || !pushFdipBtn || !testBtn) return false;

  // 1. Add Force Sandbox Override button beside the target buttons
  const overrideBtn = document.createElement("button");
  overrideBtn.id = "forceSbOverrideBtn";
  overrideBtn.textContent = "Force Sandbox Override";
  overrideBtn.style.cssText = "background:#581c87;color:#f3e8ff;border:1px solid #7e22ce;font-size:11px;";
  overrideBtn.disabled = true;
  promoteSbBtn.parentElement.appendChild(overrideBtn);

  let lastTestHadErrors = false;
  let lastAutoDetectedHost = false;

  editor.addEventListener("input", () => {
    overrideBtn.disabled = true;
    lastTestHadErrors = false;
    lastAutoDetectedHost = false;
  });

  testBtn.addEventListener("click", () => {
    setTimeout(() => {
      const txt = report.textContent || "";
      lastTestHadErrors = txt.includes("ERROR") || txt.includes("FAILED") || txt.includes("SYNTAX PRE-CHECK");
      lastAutoDetectedHost = !pushFdipBtn.disabled && promoteSbBtn.disabled;
      // Unlock override whenever code is non-empty after a test run (whether misrouted or errored)
      overrideBtn.disabled = !editor.value.trim();
    }, 40);
  });

  overrideBtn.addEventListener("click", () => {
    const code = editor.value.trim();
    if (!code) return;

    const old = document.getElementById("sbOverrideModal");
    if (old) old.remove();

    const needsAutoDetectTag = lastTestHadErrors || lastAutoDetectedHost;
    const tagNotice = needsAutoDetectTag
      ? `<div style="background:#450a0a;border:1px solid #dc2626;border-radius:6px;padding:8px;font-size:11px;color:#fecaca;">
           <strong>Tag Notice:</strong> Because this module ${lastTestHadErrors ? "had validation errors" : "was auto-detected as a Host plugin"}, it will be tagged <b>[FAILED AUTO-DETECT]</b> in <i>Manage Loose Plugins</i> with a reference guide on preventing false identifications.
         </div>`
      : "";

    const modal = document.createElement("div");
    modal.id = "sbOverrideModal";
    modal.style.cssText = "position:fixed;inset:0;background:rgba(2,6,23,0.84);display:flex;align-items:center;justify-content:center;z-index:9999;padding:16px;";
    modal.innerHTML = `
      <div style="background:#1e293b;border:1px solid #a855f7;border-radius:10px;max-width:460px;width:100%;padding:16px;color:#f8fafc;font-family:system-ui,sans-serif;display:flex;flex-direction:column;gap:10px;">
        <strong style="color:#d8b4fe;font-size:14px;">Override Target &amp; Push to Sandbox Plugins?</strong>
        <p style="margin:0;font-size:12px;color:#cbd5e1;line-height:1.45;">
          Are you sure you want to force-install this module into <code>./sandbox_plugins/</code>?
        </p>
        ${tagNotice}
        <div style="background:#0f172a;border:1px solid #334155;border-radius:6px;padding:8px;font-size:11px;color:#fde68a;">
          <strong>Recovery Note:</strong> If this plugin causes a UI issue after reloading, open <b>Manage Loose Plugins</b> in the top toolbar to edit or delete newly installed loose files without affecting your baked-in bundled plugins.
        </div>
        <div style="display:flex;justify-content:flex-end;gap:8px;margin-top:4px;">
          <button id="cancelOverrideBtn">Cancel</button>
          <button id="confirmOverrideBtn" style="background:#9333ea;color:#fff;border:none;">Yes, Push to Sandbox</button>
        </div>
      </div>
    `;
    document.body.appendChild(modal);

    document.getElementById("cancelOverrideBtn").onclick = () => modal.remove();
    document.getElementById("confirmOverrideBtn").onclick = async () => {
      const nameMatch = code.match(/name\s*:\s*["']([^"']+)["']/);
      const rawName = (document.getElementById("customPluginNameInput")?.value || (nameMatch ? nameMatch.at(1) : "sandbox_override")).trim();
      const slug = rawName.toLowerCase().replace(/[^a-z0-9_-]+/g, "_") || "sandbox_override";

      const cleanCode = code.replace(/^\/\/\s*@failedAutoDetect.*\n?/m, "");
      const taggedCode = needsAutoDetectTag
        ? `// @failedAutoDetect: true\n${cleanCode}`
        : cleanCode;

      await fetch("/api/install_sandbox_plugin", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name: slug, code: taggedCode })
      });
      modal.remove();
      report.style.color = "#d8b4fe";
      report.textContent = `OVERRIDE INSTALLED -> Saved to sandbox_plugins/${slug}.js (Reloading...)`;
      setTimeout(() => location.reload(), 600);
    };
  });

  // 2. Replace/Add "Manage Loose Plugins" button with Tag Bubble + Edit in Editor
  document.querySelectorAll("#sandboxToolbar button").forEach(b => {
    if (b.textContent === "Manage Loose Plugins") b.remove();
  });

  SANDBOX.addSandboxToolbarButton("Manage Loose Plugins", async () => {
    const res = await fetch("/api/sandbox_plugins");
    const looseList = await res.json();
    const bundledSet = new Set(typeof BUNDLED_MODS !== "undefined" ? BUNDLED_MODS.map(m => m.file_slug) : []);
    const removable = looseList.filter(item => !bundledSet.has(item.name) && !item.code.startsWith("// Deleted loose plugin"));

    const old = document.getElementById("loosePluginsModal");
    if (old) old.remove();

    const rows = removable.map((item, idx) => {
      const failedTag = item.code.includes("@failedAutoDetect: true");
      const badgeHtml = failedTag
        ? `<div style="margin-top:4px;"><span data-help-idx="${idx}" title="Click for false-identification prevention guide" style="display:inline-block;white-space:nowrap;cursor:pointer;background:#7f1d1d;color:#fecaca;border:1px solid #ef4444;border-radius:999px;padding:2px 8px;font-size:10px;font-weight:700;">FAILED AUTO-DETECT &#9432;</span></div>`
        : "";
      return `
        <div style="display:flex;justify-content:space-between;align-items:center;padding:8px 0;border-bottom:1px solid #334155;gap:8px;">
          <div>
            <strong style="color:#f8fafc;font-size:12px;">${item.name}.js</strong>
            ${badgeHtml}
            <div style="color:#94a3b8;font-size:11px;margin-top:3px;">Loose disk plugin (safe to edit or remove)</div>
          </div>
          <div style="display:flex;gap:6px;flex-shrink:0;">
            <button data-edit-idx="${idx}" style="background:#0369a1;color:#e0f2fe;border:1px solid #0284c7;">Edit in Editor</button>
            <button data-del-slug="${item.name}" style="background:#991b1b;color:#fecaca;border:1px solid #b91c1c;">Delete</button>
          </div>
        </div>
      `;
    }).join("") || `<div style="color:#94a3b8;font-size:12px;padding:8px 0;">No active loose non-bundled plugins found in <code>./sandbox_plugins/</code>. Bundled plugins remain protected.</div>`;


    const modal = document.createElement("div");
    modal.id = "loosePluginsModal";
    modal.style.cssText = "position:fixed;inset:0;background:rgba(2,6,23,0.84);display:flex;align-items:center;justify-content:center;z-index:9999;padding:16px;";
    modal.innerHTML = `
      <div style="background:#1e293b;border:1px solid #475569;border-radius:10px;max-width:540px;width:100%;padding:16px;color:#f8fafc;font-family:system-ui,sans-serif;display:flex;flex-direction:column;gap:8px;">
        <div style="display:flex;justify-content:space-between;align-items:center;">
          <strong style="color:#38bdf8;font-size:14px;">Manage Loose Sandbox Plugins</strong>
          <button id="closeLooseBtn">Close</button>
        </div>
        <div style="font-size:11px;color:#94a3b8;">
          Only unbundled files in <code>./sandbox_plugins/</code> appear below. Baked-in bundled modules cannot be deleted here.
        </div>
        <div id="autoDetectHelpBubble" style="display:none;background:#0f172a;border:1px solid #f59e0b;border-radius:8px;padding:10px;font-size:11px;color:#fde68a;line-height:1.45;">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:4px;">
            <strong style="color:#fbbf24;">How to Prevent False Auto-Detections:</strong>
            <button onclick="document.getElementById('autoDetectHelpBubble').style.display='none'" style="padding:2px 6px;font-size:10px;">Hide</button>
          </div>
          <ul style="margin:4px 0 0 16px;padding:0;">
            <li><b>Avoid literal <code>window&#46;FDIP</code> strings</b> inside Sandbox upgrades—split them (e.g., <code>"window." + "FDIP"</code>) so the router does not classify the file as a Host plugin.</li>
            <li><b>Wrap Sandbox code in</b> <code>(function(SANDBOX) { ... })(window.SANDBOX);</code> so <code>window.SANDBOX</code> is detected unambiguously.</li>
            <li><b>Run Validation cleanly before promoting</b> so syntax or missing-hook errors are resolved prior to installation.</li>
          </ul>
        </div>
        <div style="max-height:260px;overflow-y:auto;">${rows}</div>
      </div>
    `;
    document.body.appendChild(modal);

    document.getElementById("closeLooseBtn").onclick = () => modal.remove();

    // Toggle reference bubble when clicking FAILED AUTO-DETECT badge
    modal.querySelectorAll("[data-help-idx]").forEach(badge => {
      badge.onclick = () => {
        const bubble = document.getElementById("autoDetectHelpBubble");
        if (bubble) bubble.style.display = bubble.style.display === "none" ? "block" : "none";
      };
    });

      // Load loose plugin code back into editor and close modal
    modal.querySelectorAll("button[data-edit-idx]").forEach(btn => {
      btn.onclick = () => {
        const idx = parseInt(btn.getAttribute("data-edit-idx"), 10);
        const item = removable.at(idx);
        if (!item) return;
        const cleaned = item.code.replace(/^\/\/\s*@failedAutoDetect.*\n?/m, "");
        editor.value = cleaned;
        const titleInput = document.getElementById("customPluginNameInput");
        if (titleInput) titleInput.value = item.name;
        modal.remove();
        editor.dispatchEvent(new Event("input"));
        report.style.color = "#38bdf8";
        report.textContent = `Loaded '${item.name}.js' into editor. Fix any issues and click Run / Retry Validation.`;
      };
    });

    // Delete loose plugin file
    modal.querySelectorAll("button[data-del-slug]").forEach(btn => {
      btn.onclick = async () => {
        const slug = btn.getAttribute("data-del-slug");
        await fetch("/api/install_sandbox_plugin", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ name: slug, code: "// Deleted loose plugin\n" })
        });
        btn.textContent = "Cleared (Reloading...)";
        btn.disabled = true;
        setTimeout(() => location.reload(), 500);
      };
    });
  });
  return true;
  }

  if (!init()) {
    let tries = 0;
    const timer = setInterval(function() {
      if (init() || ++tries > 50) clearInterval(timer);
    }, 100);
  }
})(window.SANDBOX);
