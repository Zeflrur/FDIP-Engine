// Sandbox Upgrade: unified_sandbox_ui.js (Part 1 of 2)
// Copyright (c) 2026 Zeflrur. SPDX-License-Identifier: AGPL-3.0-or-later
(function(SANDBOX) {
  // 1. Hide redundant old Sandbox Updater drawer/button & Test Tier-1 Mirror button
  const oldUpdaterBtn = document.getElementById("toggleUpdaterBtn");
  const oldDrawer = document.getElementById("updaterDrawer");
  if (oldUpdaterBtn) oldUpdaterBtn.style.display = "none";
  if (oldDrawer) oldDrawer.style.display = "none";
  document.querySelectorAll("#sandboxToolbar button").forEach(btn => {
    if (btn.textContent.includes("Tier-1 Mirror")) btn.style.display = "none";
  });

  // 2. Update editor label & placeholder to clarify FDIP Host or Lite Sandbox modules
  const editor = SANDBOX.getEditor();
  const report = SANDBOX.getReportBox();
  const testBtn = document.getElementById("testBtn");
  const oldPromoteBtn = document.getElementById("promoteBtn");
  if (!editor || !report || !testBtn || !oldPromoteBtn) return;

  const headerLabel = editor.closest(".card").querySelector("span");
  if (headerLabel) {
    headerLabel.textContent = "FDIP Host Plugin (window.FDIP) and/or FDIP Lite Sandbox Upgrade (window.SANDBOX):";
  }
  editor.placeholder =
    "Paste an FDIP Host plugin (window.FDIP) OR an FDIP Lite Sandbox upgrade (window.SANDBOX) here...\n" +
    "Click 'Skeleton Format' above to copy a clean starter template.";

  // 3. Create separate muted destination buttons: Promote to Sandbox & Push to FDIP Host
  oldPromoteBtn.style.display = "none";
  const btnRow = testBtn.parentElement;

  const pushFdipBtn = document.createElement("button");
  pushFdipBtn.id = "pushFdipHostBtn";
  pushFdipBtn.className = "success";
  pushFdipBtn.textContent = "Push to FDIP Host (./plugins/)";
  pushFdipBtn.disabled = true;

  const promoteSbBtn = document.createElement("button");
  promoteSbBtn.id = "promoteSandboxBtn";
  promoteSbBtn.className = "amber";
  promoteSbBtn.textContent = "Promote to Sandbox (./sandbox_plugins/)";
  promoteSbBtn.disabled = true;

  btnRow.appendChild(pushFdipBtn);
  btnRow.appendChild(promoteSbBtn);

  let verifiedPayload = null;

  function muteAllTargets() {
    verifiedPayload = null;
    pushFdipBtn.disabled = true;
    promoteSbBtn.disabled = true;
  }
  editor.addEventListener("input", muteAllTargets);

  // 4. Add "Skeleton Format" copyable modal button to top toolbar
  SANDBOX.addSandboxToolbarButton("Skeleton Format", () => {
    const existing = document.getElementById("skeletonModal");
    if (existing) existing.remove();

    const fdipTemplate = [
      "// FDIP Host Plugin Skeleton (Target: window.FDIP)",
      "(function(FDIP) {",
      "  const MODULE = {",
      "    meta: { name: \"my_fdip_feature\", version: \"1.0.0\", requires: [\"getLeader\", \"openPluginModal\", \"addCompletionAction\"] },",
      "    validate(api) {",
      "      const missing = this.meta.requires.filter(fn => typeof api[fn] !== \"function\");",
      "      return { ok: missing.length === 0, missing };",
      "    },",
      "    dryRun(mockCtx) {",
      "      const w = mockCtx.getLeader();",
      "      return (w && w.units && w.units.length) ? { ok: true } : { ok: false, reason: \"No leader units\" };",
      "    },",
      "    mount(api) {",
      "      api.addCompletionAction(\"Run My Feature\", () => {",
      "        const w = api.getLeader();",
      "        api.openPluginModal(`<h3>${this.meta.name}</h3><p>Winner Eta: ${(w.eta * 100).toFixed(2)}%</p><button onclick=\"FDIP.closePluginModal()\">Close</button>`);",
      "      });",
      "    }",
      "  };",
      "  if (FDIP.registerSkeleton) FDIP.registerSkeleton(MODULE);",
      "  else if (MODULE.validate(FDIP).ok) MODULE.mount(FDIP);",
      "})(window.FDIP);"
    ].join("\n");

    const sbTemplate = [
      "// FDIP Lite Sandbox Upgrade Skeleton (Target: window.SANDBOX)",
      "(function(SANDBOX) {",
      "  // Tested automatically in Tier-1 Read-Only Mirror before promoting",
      "  SANDBOX.addSandboxToolbarButton(\"Custom Tool\", () => {",
      "    const box = SANDBOX.getReportBox();",
      "    box.style.color = \"#38bdf8\";",
      "    box.textContent = \"Sandbox tool executed at Depth \" + SANDBOX.DEPTH;",
      "  });",
      "})(window.SANDBOX);"
    ].join("\n");

    const modal = document.createElement("div");
    modal.id = "skeletonModal";
    modal.style.cssText = "position:fixed;inset:0;background:rgba(2,6,23,0.82);display:flex;align-items:center;justify-content:center;z-index:9999;padding:16px;";
    modal.innerHTML = `
      <div style="background:#1e293b;border:1px solid #475569;border-radius:10px;max-width:760px;width:100%;padding:14px;display:flex;flex-direction:column;gap:10px;">
        <div style="display:flex;justify-content:space-between;align-items:center;">
          <strong style="color:#38bdf8;font-size:14px;">Standard Module Skeleton Templates (Copyable)</strong>
          <button id="closeSkelBtn">Close</button>
        </div>
        <div style="font-size:12px;color:#94a3b8;">1. FDIP Host Plugin Skeleton (Pushes to <code>./plugins/</code>):</div>
        <textarea id="skelFdipText" readonly style="height:175px;font-size:11px;">${fdipTemplate}</textarea>
        <div style="display:flex;gap:8px;">
          <button class="primary" id="copyFdipSkelBtn">Copy Host Skeleton</button>
          <button id="loadFdipSkelBtn">Load into Editor</button>
        </div>
        <div style="font-size:12px;color:#94a3b8;margin-top:4px;">2. FDIP Lite Sandbox Upgrade Skeleton (Promotes to <code>./sandbox_plugins/</code>):</div>
        <textarea id="skelSbText" readonly style="height:115px;font-size:11px;">${sbTemplate}</textarea>
        <div style="display:flex;gap:8px;">
          <button class="amber" id="copySbSkelBtn">Copy Sandbox Skeleton</button>
          <button id="loadSbSkelBtn">Load into Editor</button>
        </div>
      </div>
    `;
    document.body.appendChild(modal);

    document.getElementById("closeSkelBtn").onclick = () => modal.remove();
    document.getElementById("copyFdipSkelBtn").onclick = () => {
      navigator.clipboard.writeText(fdipTemplate);
      document.getElementById("copyFdipSkelBtn").textContent = "Copied!";
    };
    document.getElementById("copySbSkelBtn").onclick = () => {
      navigator.clipboard.writeText(sbTemplate);
      document.getElementById("copySbSkelBtn").textContent = "Copied!";
    };
    document.getElementById("loadFdipSkelBtn").onclick = () => {
      editor.value = fdipTemplate;
      editor.dispatchEvent(new Event("input"));
      modal.remove();
    };
    document.getElementById("loadSbSkelBtn").onclick = () => {
      editor.value = sbTemplate;
      editor.dispatchEvent(new Event("input"));
      modal.remove();
    };
  });
 // 5. Bracket & Detailed Line-Offset Error Diagnostics + Auto-Routing
  function findBracketMismatch(src) {
    const stack = [];
    const pairs = { "{": "}", "(": ")", "[": "]" };
    const lines = src.split("\n");
    for (let r = 0; r < lines.length; r++) {
      const line = lines.at(r);
      for (let c = 0; c < line.length; c++) {
        const ch = line.at(c);
        if (pairs[ch]) stack.push({ ch, line: r + 1 });
        else if (ch === "}" || ch === ")" || ch === "]") {
          const top = stack.pop();
          if (!top || pairs[top.ch] !== ch) return `Unmatched '${ch}' on line ${r + 1}`;
        }
      }
    }
    if (stack.length > 0) {
      const last = stack.at(stack.length - 1);
      return `Unclosed '${last.ch}' opened on line ${last.line}`;
    }
    return null;
  }

  function formatDetailedError(err, code) {
    const msg = err && err.message ? err.message : String(err);
    const stack = (err && err.stack) || "";
    const match = stack.match(/<anonymous>:(\d+):(\d+)/) || stack.match(/Function:(\d+):(\d+)/);
    const lines = code.split("\n");
    let detail = `ERROR: ${msg}`;
    if (match) {
      const userLine = Math.max(1, parseInt(match.at(1), 10) - 2);
      const snippet = lines.at(userLine - 1);
      detail += `\nLocation: Line ${userLine}, Col ${match.at(2)}`;
      if (snippet !== undefined) detail += `\n>>> ${userLine} | ${snippet.trim()}`;
    }
    const bracketIssue = findBracketMismatch(code);
    if (bracketIssue) detail += `\nStructure Hint: ${bracketIssue}`;
    return detail;
  }

  testBtn.addEventListener("click", (ev) => {
    ev.stopImmediatePropagation();
    muteAllTargets();
    const code = editor.value.trim();
    if (!code) return;

    const bracketIssue = findBracketMismatch(code);
    if (bracketIssue) {
      report.style.color = "#ef4444";
      report.textContent = `SYNTAX PRE-CHECK FAILED:\n${bracketIssue}`;
      return;
    }

    const isSandboxTarget = code.includes("window.SANDBOX") && !code.includes("window.FDIP");

    if (isSandboxTarget) {
      try {
        const mirror = SANDBOX.createReadOnlyMirror();
        const dummyStage = document.createElement("div");
        const mirrorAPI = {
          ...mirror,
          getEditor: () => document.createElement("textarea"),
          getEditorWrap: () => dummyStage,
          getReportBox: () => dummyStage,
          addSandboxToolbarButton: () => {},
          onTestRun: []
        };
        new Function("SANDBOX", code)(mirrorAPI);
        const nameMatch = code.match(/Sandbox Upgrade:\s*([a-zA-Z0-9_-]+)/) || code.match(/name:\s*["']([a-zA-Z0-9_-]+)["']/);
        const modName = nameMatch ? nameMatch.at(1) : "sandbox_upgrade";

        report.style.color = "#a855f7";
        report.textContent =
          `PASS [Tier-1 Mirror Verified: ${modName}]\n` +
          `Target: FDIP Lite Sandbox (./sandbox_plugins/${modName}.js)\n` +
          `'Promote to Sandbox' is now unlocked. 'Push to FDIP Host' remains muted.`;

        verifiedPayload = { target: "sandbox", name: modName, code };
        promoteSbBtn.disabled = false;
        SANDBOX.onTestRun.forEach(fn => { try { fn({ name: modName, version: "sb-tier1", ok: true }); } catch (e) {} });
      } catch (err) {
        report.style.color = "#ef4444";
        report.textContent = "TIER-1 MIRROR " + formatDetailedError(err, code);
        SANDBOX.onTestRun.forEach(fn => { try { fn({ name: "sb-error", version: "-", ok: false }); } catch (e) {} });
      }
    } else {
      const stage = document.getElementById("mountStage");
      const fail = (err) => {
        muteAllTargets();
        report.style.color = "#ef4444";
        report.textContent = "HOST PLUGIN " + formatDetailedError(err, code);
      };
      const api = SANDBOX.createReadOnlyMirror().buildMockHostAPI(stage, fail);
      try {
        new Function("FDIP", code)(api);
        const mod = api._captured;
        let modName = "custom_plugin";
        let modVer = "1.0.0";
        if (mod && mod.meta) {
          modName = mod.meta.name || modName;
          modVer = mod.meta.version || modVer;
          if (typeof mod.validate === "function") {
            const v = mod.validate(api);
            if (!v.ok) return fail(new Error("Missing API hooks: " + v.missing.join(", ")));
          }
          if (typeof mod.dryRun === "function") {
            const d = mod.dryRun(api);
            if (!d.ok) return fail(new Error("Dry-run rejected: " + d.reason));
          }
          if (typeof mod.mount === "function") mod.mount(api);
        }

        report.style.color = "#22c55e";
        report.textContent =
          `PASS [FDIP Host Verified: ${modName} v${modVer}]\n` +
          `Target: FDIP Main Host (./plugins/${modName}.js)\n` +
          `'Push to FDIP Host' is now unlocked. 'Promote to Sandbox' remains muted.`;

        verifiedPayload = { target: "host", name: modName, code };
        pushFdipBtn.disabled = false;
        SANDBOX.onTestRun.forEach(fn => { try { fn({ name: modName, version: modVer, ok: true }); } catch (e) {} });
      } catch (err) {
        fail(err);
        SANDBOX.onTestRun.forEach(fn => { try { fn({ name: "host-error", version: "-", ok: false }); } catch (e) {} });
      }
    }
  }, true);

  pushFdipBtn.addEventListener("click", async () => {
    if (!verifiedPayload || verifiedPayload.target !== "host") return;
    const res = await fetch("/api/promote", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name: verifiedPayload.name, code: verifiedPayload.code })
    });
    const out = await res.json();
    report.textContent += `\n\nPUSHED TO HOST -> Saved to ${out.saved}`;
  });

  promoteSbBtn.addEventListener("click", async () => {
    if (!verifiedPayload || verifiedPayload.target !== "sandbox") return;
    const res = await fetch("/api/install_sandbox_plugin", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name: verifiedPayload.name, code: verifiedPayload.code })
    });
    await res.json();
    report.textContent += `\n\nPROMOTED TO SANDBOX -> Saved to sandbox_plugins/${verifiedPayload.name}.js (Reloading...)`;
    setTimeout(() => location.reload(), 600);
  });
})(window.SANDBOX);