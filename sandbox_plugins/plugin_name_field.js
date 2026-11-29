// @visualTitle: Plugin Name Field
// Sandbox Upgrade: plugin_name_field.js
// Copyright (c) 2026 Zeflrur. SPDX-License-Identifier: AGPL-3.0-or-later
(function(SANDBOX) {
  if (document.getElementById("customPluginNameInput")) return;

  const editor = SANDBOX.getEditor();
  const editorWrap = SANDBOX.getEditorWrap();
  const testBtn = document.getElementById("testBtn");
  const report = SANDBOX.getReportBox();
  const metaReadout = document.getElementById("metaReadout");
  if (!editor || !editorWrap || !testBtn || !report) return;

  // 1. Fix line-number gutter overflow & scroll desync
  const gutter = document.getElementById("sbLineGutter");
  if (gutter) {
    editorWrap.style.alignItems = "flex-start";
    gutter.style.boxSizing = "border-box";
    gutter.style.overflow = "hidden";
    gutter.style.height = editor.offsetHeight + "px";

    const lockGutterHeight = () => {
      gutter.style.height = editor.offsetHeight + "px";
      gutter.scrollTop = editor.scrollTop;
    };
    editor.addEventListener("input", lockGutterHeight);
    editor.addEventListener("scroll", lockGutterHeight);
    if (window.ResizeObserver) {
      new ResizeObserver(lockGutterHeight).observe(editor);
    }
    lockGutterHeight();
  }

  // 2. Visual Title-Case formatter: removes periods/underscores, 1st letter Upper, rest lower
  function formatVisualTitle(raw) {
    const cleaned = String(raw || "")
      .replace(/\.js$/i, "")
      .replace(/[._-]+/g, " ")
      .trim();
    if (!cleaned) return "";
    return cleaned
      .split(/\s+/)
      .map(w => w.charAt(0).toUpperCase() + w.slice(1).toLowerCase())
      .join(" ");
  }

  function toFileSlug(raw) {
    return String(raw || "")
      .replace(/\.js$/i, "")
      .trim()
      .toLowerCase()
      .replace(/[^a-z0-9_-]+/g, "_")
      .replace(/^_+|_+$/g, "") || "custom_plugin";
  }

  // 3. Insert Plugin Title input bar directly above the code editor
  const nameBar = document.createElement("div");
  nameBar.style.cssText = "display:flex;gap:8px;align-items:center;margin-bottom:4px;";
  nameBar.innerHTML = `
    <label for="customPluginNameInput" style="font-size:12px;color:#94a3b8;white-space:nowrap;">Plugin Title:</label>
    <input id="customPluginNameInput" placeholder="Optional title (auto-formats & falls back to skeleton name)" style="flex:1;" />
  `;
  editorWrap.parentElement.insertBefore(nameBar, editorWrap);

  const nameInput = document.getElementById("customPluginNameInput");

  function resolvePluginInfo(code, isSandbox) {
    const manual = nameInput.value.trim();
    if (manual) {
      return {
        visualName: formatVisualTitle(manual),
        fileSlug: toFileSlug(manual),
        source: "Title Box"
      };
    }

    const metaMatch = code.match(/name\s*:\s*["']([^"']+)["']/);
    if (metaMatch) {
      return {
        visualName: formatVisualTitle(metaMatch.at(1)),
        fileSlug: toFileSlug(metaMatch.at(1)),
        source: "Skeleton meta.name"
      };
    }

    const commentMatch = code.match(/\/\/\s*(?:Plugin|Sandbox Upgrade)\s*:\s*([^\n\r\x28]+)/i);
    if (commentMatch) {
      return {
        visualName: formatVisualTitle(commentMatch.at(1)),
        fileSlug: toFileSlug(commentMatch.at(1)),
        source: "Header Comment"
      };
    }

    const fallback = isSandbox ? "sandbox_upgrade" : "custom_plugin";
    return {
      visualName: formatVisualTitle(fallback),
      fileSlug: fallback,
      source: "Default"
    };
  }

  function updateNameBadge() {
    const code = editor.value.trim();
    const isSb = code.includes("window.SANDBOX") && !code.includes("window." + "FDIP");
    const info = resolvePluginInfo(code, isSb);
    if (metaReadout) {
      metaReadout.textContent = `Visual: "${info.visualName}" | File: ${info.fileSlug}.js (${info.source})`;
    }
  }

  nameInput.addEventListener("input", () => {
    updateNameBadge();
    editor.dispatchEvent(new Event("input"));
  });
  editor.addEventListener("input", updateNameBadge);

  // 4. Attach visual title metadata on Promote/Push while keeping clean file slug
  const origFetch = window.fetch;
  window.fetch = function(url, opts) {
    if (typeof url === "string" && (url === "/api/promote" || url === "/api/install_sandbox_plugin") && opts && opts.body) {
      try {
        const bodyObj = JSON.parse(opts.body);
        const isSb = url === "/api/install_sandbox_plugin";
        const info = resolvePluginInfo(bodyObj.code || editor.value, isSb);
        const cleanCode = (bodyObj.code || "").replace(/^\/\/\s*@visualTitle:.*\n?/m, "");
        bodyObj.name = info.fileSlug;
        bodyObj.code = `// @visualTitle: ${info.visualName}\n` + cleanCode;
        opts = { ...opts, body: JSON.stringify(bodyObj) };
      } catch (e) {}
    }
    return origFetch.call(this, url, opts);
  };

  updateNameBadge();
})(window.SANDBOX);