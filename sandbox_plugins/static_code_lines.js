// @visualTitle: Static Code Lines
// Sandbox Upgrade: static_code_lines.js
// Copyright (c) 2026 Zeflrur. SPDX-License-Identifier: AGPL-3.0-or-later
(function(SANDBOX) {
  const editor = SANDBOX.getEditor();
  const gutter = document.getElementById("sbLineGutter");
  if (!editor) return;


  // Prevent soft line-wrapping so 1 line in editor == 1 line number at any window size
  editor.setAttribute("wrap", "off");
  editor.style.whiteSpace = "pre";
  editor.style.overflowX = "auto";
  editor.style.overflowY = "scroll";


  if (gutter) {
    gutter.style.whiteSpace = "pre";
    gutter.style.overflow = "hidden";
    const syncExact = () => {
      gutter.style.height = editor.clientHeight + "px";
      gutter.scrollTop = editor.scrollTop;
    };
    editor.addEventListener("scroll", syncExact);
    editor.addEventListener("input", syncExact);
    window.addEventListener("resize", syncExact);
    syncExact();
  }
})(window.SANDBOX);
