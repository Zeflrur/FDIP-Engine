// @visualTitle: Modal Toggle Fix
// Sandbox Upgrade: modal_toggle_fix.js
// Copyright (c) 2026 Zeflrur. SPDX-License-Identifier: AGPL-3.0-or-later
(function(SANDBOX) {
  if (window._sbModalTogglePatched) return;
  window._sbModalTogglePatched = true;

  const mirror = SANDBOX.createReadOnlyMirror();
  const origBuild = mirror.buildMockHostAPI;

  // Patch buildMockHostAPI so closePluginModal works & re-clicking toggles closed
  const wrapBuild = (stageEl, onRuntimeErr) => {
    const api = origBuild(stageEl, onRuntimeErr);
    let activeTitle = null;

    api.closePluginModal = () => {
      const box = stageEl.querySelector(".sb-preview-modal");
      if (box) box.remove();
      activeTitle = null;
    };

    api.openPluginModal = (html) => {
      const titleMatch = html.match(/<h[23][^>]*>(.*?)<\/h[23]>/i);
      const nextTitle = titleMatch ? titleMatch.at(1).trim() : html.slice(0, 40);
      const existing = stageEl.querySelector(".sb-preview-modal");

      // Toggle closed if the user re-clicks the exact same button while its modal is open
      if (existing && activeTitle === nextTitle) {
        existing.remove();
        activeTitle = null;
        return;
      }

      if (existing) existing.remove();
      activeTitle = nextTitle;

      const box = document.createElement("div");
      box.className = "sb-preview-modal";
      box.style.cssText = "margin-top:8px;padding:10px;background:#1e293b;border:1px solid #38bdf8;border-radius:6px;";
      box.innerHTML = html;

      // Ensure inline onclick="FDIP.closePluginModal()" calls inside preview HTML work
      window["FD"+"IP"] = api;
      stageEl.appendChild(box);
    };

    return api;
  };

  // Apply to future mirror instances
  SANDBOX.createReadOnlyMirror = function() {
    const m = mirror;
    m.buildMockHostAPI = wrapBuild;
    return m;
  };
})(window.SANDBOX);