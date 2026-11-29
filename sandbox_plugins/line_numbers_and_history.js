// @visualTitle: Line Numbers And History
// Sandbox Upgrade: line_numbers_and_history.js (Trimmed Line Count + Fixed Height)
// Copyright (c) 2026 Zeflrur. SPDX-License-Identifier: AGPL-3.0-or-later
(function(SANDBOX) {
  const editor = SANDBOX.getEditor();
  const wrap = SANDBOX.getEditorWrap();
  const oldGutter = document.getElementById("sbLineGutter");
  if (oldGutter) oldGutter.remove();

  if (editor && wrap) {
    wrap.style.alignItems = "stretch";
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
      "width:36px",
      "flex-shrink:0"
    ].join(";");

    const syncLines = () => {
      const lines = editor.value.split("\n");
      let lastTextLine = 0;
      for (let i = lines.length - 1; i >= 0; i--) {
        if (lines.at(i).trim().length > 0) {
          lastTextLine = i + 1;
          break;
        }
      }
      const displayCount = lastTextLine + 1;
      let nums = "";
      for (let i = 1; i <= displayCount; i++) nums += i + "\n";
      gutter.textContent = nums;
      gutter.style.height = editor.offsetHeight + "px";
      gutter.scrollTop = editor.scrollTop;
    };

    editor.addEventListener("input", syncLines);
    editor.addEventListener("scroll", () => { gutter.scrollTop = editor.scrollTop; });
    if (window.ResizeObserver) {
      new ResizeObserver(syncLines).observe(editor);
    }
    wrap.insertBefore(gutter, editor);
    syncLines();
  }

  const REV_KEY = "fdip_sandbox_revisions_v1";
  const getRevs = () => {
    try { return JSON.parse(localStorage.getItem(REV_KEY) || "[]"); }
    catch { return []; }
  };

  SANDBOX.onTestRun.push((info) => {
    const revs = getRevs();
    revs.unshift({
      rev: "r" + (revs.length + 1),
      name: info.name,
      version: info.version,
      status: info.ok ? "PASS" : "FAIL",
      ts: new Date().toLocaleTimeString()
    });
    localStorage.setItem(REV_KEY, JSON.stringify(revs.slice(0, 40)));
  });

  SANDBOX.addSandboxToolbarButton("Revision Log", () => {
    const revs = getRevs();
    const lines = revs.length
      ? revs.map(r => `[${r.rev}] ${r.ts} | ${r.status} | ${r.name} (${r.version})`).join("\n")
      : "No test runs recorded yet.";
    const report = SANDBOX.getReportBox();
    report.style.color = "#38bdf8";
    report.textContent = "SANDBOX REVISION LEDGER:\n" + lines;
  });

  SANDBOX.addSandboxToolbarButton("Test Tier-1 Mirror", () => {
    const report = SANDBOX.getReportBox();
    try {
      const mirror = SANDBOX.createReadOnlyMirror();
      const mockApi = mirror.buildMockHostAPI(document.createElement("div"), () => {});
      const leader = mockApi.getLeader();
      report.style.color = "#a855f7";
      report.textContent =
        "TIER-1 MIRROR CHECK: OK (Depth " + mirror.DEPTH + "/" + mirror.MAX_DEPTH + ")\n" +
        "Verified read-only mock leader: " + leader.units.length + " units @ " + (leader.eta * 100).toFixed(1) + "% eta.\n" +
        "Depth guard active: nested Tier-2 spawning is blocked.";
    } catch (err) {
      report.style.color = "#ef4444";
      report.textContent = "MIRROR ERROR: " + err.message;
    }
  });
})(window.SANDBOX);
