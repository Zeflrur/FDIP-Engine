// Sandbox Upgrade: line_numbers_and_history.js
(function(SANDBOX) {
  // 1. Add Synchronized Line-Number Gutter
  const editor = SANDBOX.getEditor();
  const wrap = SANDBOX.getEditorWrap();
  if (editor && wrap && !document.getElementById("sbLineGutter")) {
    const gutter = document.createElement("pre");
    gutter.id = "sbLineGutter";
    gutter.style.cssText = [
      "margin:0",
      "padding:10px 8px",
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
      "min-width:34px"
    ].join(";");
    editor.style.borderRadius = "0 6px 6px 0";

    const syncLines = () => {
      const count = editor.value.split("\n").length || 1;
      let nums = "";
      for (let i = 1; i <= count; i++) nums += i + "\n";
      gutter.textContent = nums;
    };

    editor.addEventListener("input", syncLines);
    editor.addEventListener("scroll", () => { gutter.scrollTop = editor.scrollTop; });
    wrap.insertBefore(gutter, editor);
    syncLines();
  }

  // 2. Live Version & Revision History Ledger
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

  // 3. Toolbar Actions: Revision History & Tier-1 Mirror Test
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