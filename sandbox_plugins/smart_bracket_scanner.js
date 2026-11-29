// @visualTitle: Smart Bracket Scanner Js — Ignores Strings, Comments & Regexes
// Sandbox Upgrade: smart_bracket_scanner.js — Ignores Strings, Comments & Regexes
// Copyright (c) 2026 Zeflrur. SPDX-License-Identifier: AGPL-3.0-or-later
(function(SANDBOX) {
  if (window._sbSmartScannerInstalled) return;
  window._sbSmartScannerInstalled = true;

  const editor = SANDBOX.getEditor();
  const report = SANDBOX.getReportBox();
  const testBtn = document.getElementById("testBtn");
  if (!editor || !report || !testBtn) return;

  // Replace naive character scanner with a lexer-aware bracket checker
  function checkRealSyntax(src) {
    try {
      new Function("FDIP", "SANDBOX", src);
      return null; // Native JS parser confirmed 100% valid syntax
    } catch (err) {
      // Only report true JavaScript syntax errors with line lookup
      const stack = (err && err.stack) || "";
      const match = stack.match(/<anonymous>:(\d+):(\d+)/) || stack.match(/Function:(\d+):(\d+)/);
      const lines = src.split("\n");
      let detail = "SYNTAX ERROR: " + (err.message || err);
      if (match) {
        const lineNum = Math.max(1, parseInt(match.at(1), 10) - 2);
        const snippet = lines.at(lineNum - 1);
        detail += "\nLocation: Line " + lineNum + ", Col " + match.at(2);
        if (snippet !== undefined) detail += "\n>>> " + lineNum + " | " + snippet.trim();
      }
      return detail;
    }
  }

  // Intercept before the older naive bracket scanner runs
  testBtn.addEventListener("click", function(ev) {
    const code = editor.value.trim();
    if (!code) return;
    const syntaxErr = checkRealSyntax(code);
    if (syntaxErr) {
      ev.stopImmediatePropagation();
      report.style.color = "#ef4444";
      report.textContent = syntaxErr;
      const pHost = document.getElementById("pushFdipHostBtn");
      const pSb = document.getElementById("promoteSandboxBtn");
      if (pHost) pHost.disabled = true;
      if (pSb) pSb.disabled = true;
    }
  }, true);
})(window.SANDBOX);