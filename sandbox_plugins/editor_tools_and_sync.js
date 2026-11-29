// @visualTitle: Editor Tools And Sync
// Sandbox Upgrade: editor_tools_and_sync.js
// Copyright (c) 2026 Zeflrur. SPDX-License-Identifier: AGPL-3.0-or-later
(function(SANDBOX) {
  if (document.getElementById("clearEditorCodeBtn")) return;

  const editor = SANDBOX.getEditor();
  const wrap = SANDBOX.getEditorWrap();
  const testBtn = document.getElementById("testBtn");
  const report = SANDBOX.getReportBox();
  if (!editor || !wrap || !testBtn || !report) return;

  // 1. Rebuild synchronized line-number gutter (fixes lag/cutoff past line 135)
  const oldGutter = document.getElementById("sbLineGutter");
  if (oldGutter) oldGutter.remove();

  wrap.style.display = "flex";
  wrap.style.alignItems = "flex-start";
  editor.style.flex = "1";
  editor.style.minWidth = "0";
  editor.style.borderRadius = "0 6px 6px 0";

  const gutter = document.createElement("pre");
  gutter.id = "sbLineGutter";
  gutter.style.cssText = [
    "margin:0",
    "padding:10px 6px",
    "background:#0f172a",
    "color:#64748b",
    "border:1px solid #334155",
    "border-right:none",
    "border-radius:6px 0 0 6px",
    "font-family:monospace",
    "font-size:12px",
    "line-height:1.45",
    "text-align:right",
    "user-select:none",
    "overflow:hidden",
    "width:42px",
    "flex-shrink:0",
    "box-sizing:border-box"
  ].join(";");

  let cachedLineCount = -1;
  const syncGutter = () => {
    const lines = editor.value.split("\n");
    let lastTextLine = 0;
    for (let i = lines.length - 1; i >= 0; i--) {
      if (lines.at(i).trim().length > 0) {
        lastTextLine = i + 1;
        break;
      }
    }
    const targetCount = lastTextLine + 1;
    if (targetCount !== cachedLineCount) {
      const arr = new Array(targetCount);
      for (let i = 0; i < targetCount; i++) arr[i] = i + 1;
      gutter.textContent = arr.join("\n") + "\n";
      cachedLineCount = targetCount;
    }
    gutter.style.height = editor.offsetHeight + "px";
    gutter.scrollTop = editor.scrollTop;
  };

  editor.addEventListener("input", syncGutter);
  editor.addEventListener("scroll", () => { gutter.scrollTop = editor.scrollTop; });
  if (window.ResizeObserver) {
    new ResizeObserver(syncGutter).observe(editor);
  }
  wrap.insertBefore(gutter, editor);
  syncGutter();

  // 2. Add "Clear Code" button with confirmation popup
  const clearBtn = document.createElement("button");
  clearBtn.id = "clearEditorCodeBtn";
  clearBtn.textContent = "Clear Code";
  clearBtn.style.cssText = "background:#7f1d1d;color:#fecaca;border:1px solid #991b1b;";

  clearBtn.addEventListener("click", () => {
    if (!editor.value.trim()) return;
    const oldModal = document.getElementById("clearConfirmModal");
    if (oldModal) oldModal.remove();

    const modal = document.createElement("div");
    modal.id = "clearConfirmModal";
    modal.style.cssText = "position:fixed;inset:0;background:rgba(2,6,23,0.8);display:flex;align-items:center;justify-content:center;z-index:9999;padding:16px;";
    modal.innerHTML = `
      <div style="background:#1e293b;border:1px solid #475569;border-radius:10px;max-width:360px;width:100%;padding:16px;color:#f8fafc;font-family:system-ui,sans-serif;display:flex;flex-direction:column;gap:12px;">
        <strong style="color:#fca5a5;font-size:14px;">Clear All Editor Code?</strong>
        <span style="font-size:12px;color:#cbd5e1;">Are you sure you want to wipe the current code and reset the Plugin Title box?</span>
        <div style="display:flex;justify-content:flex-end;gap:8px;">
          <button id="cancelClearBtn">Cancel</button>
          <button id="confirmClearBtn" style="background:#dc2626;color:#fff;border:none;">Yes, Clear All</button>
        </div>
      </div>
    `;
    document.body.appendChild(modal);

    document.getElementById("cancelClearBtn").onclick = () => modal.remove();
    document.getElementById("confirmClearBtn").onclick = () => {
      editor.value = "";
      const titleInput = document.getElementById("customPluginNameInput");
      if (titleInput) titleInput.value = "";
      editor.dispatchEvent(new Event("input"));
      report.style.color = "#94a3b8";
      report.textContent = "Editor cleared. Ready for new code.";
      modal.remove();
    };
  });

  testBtn.parentElement.appendChild(clearBtn);
})(window.SANDBOX);