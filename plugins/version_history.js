// Plugin: version_history.js — Compressed Change Ledger & Module Health Inspector
// Copyright (c) 2026 Zeflrur. SPDX-License-Identifier: AGPL-3.0-or-later
(function(FDIP) {
  const STORE_KEY = "fdip_compressed_history_v1";
  const STATE_KEY = "fdip_disabled_modules_v1";
  FDIP.healthRegistry = FDIP.healthRegistry || {};

  function getHistory() {
    try { return JSON.parse(localStorage.getItem(STORE_KEY) || "[]"); } catch { return []; }
  }
  function saveHistory(list) {
    localStorage.setItem(STORE_KEY, JSON.stringify(list.slice(0, 60)));
  }
  function getDisabled() {
    try { return new Set(JSON.parse(localStorage.getItem(STATE_KEY) || "[]")); } catch { return new Set(); }
  }
  function saveDisabled(set) {
    localStorage.setItem(STATE_KEY, JSON.stringify([...set]));
  }

  function compressSummary(code) {
    const clean = code.replace(/\/\/.*|\/\*[\s\S]*?\*\//g, "").replace(/\s+/g, " ").trim();
    const hooks = ["registerFormula", "addToolbarButton", "addCompletionAction", "onSweepComplete", "openPluginModal"]
      .filter(h => clean.includes(h));
    return (hooks.length ? "[" + hooks.join("+") + "] " : "[custom] ") + clean.slice(0, 88) + (clean.length > 88 ? "..." : "");
  }

  // Wrap FDIP hooks to monitor runtime health of future modules
  ["registerFormula", "addToolbarButton", "addCompletionAction", "onSweepComplete"].forEach(hook => {
    const orig = FDIP[hook];
    if (typeof orig !== "function" || orig._wrapped) return;
    FDIP[hook] = function(...args) {
      const modTag = (args[0] && typeof args[0] === "string") ? args[0] : hook;
      try {
        const res = orig.apply(this, args);
        FDIP.healthRegistry[modTag] = { status: "OK", hook, ts: new Date().toLocaleTimeString() };
        return res;
      } catch (err) {
        FDIP.healthRegistry[modTag] = { status: "ERROR", hook, error: err.message, ts: new Date().toLocaleTimeString() };
        throw err;
      }
    };
    FDIP[hook]._wrapped = true;
  });

  // Intercept Software Updater installs to log compressed history automatically
  const installBtn = document.getElementById("installPluginBtn");
  if (installBtn && !installBtn._histBound) {
    installBtn.addEventListener("click", () => {
      const name = (document.getElementById("pluginNameInput").value || "custom_update").trim();
      const code = document.getElementById("pluginCodeInput").value.trim();
      if (!code) return;
      const hist = getHistory();
      hist.unshift({
        id: "v" + (hist.length + 1),
        name,
        ts: new Date().toLocaleString(),
        summary: compressSummary(code),
        code
      });
      saveHistory(hist);
      FDIP.healthRegistry[name] = { status: "OK", hook: "install", ts: new Date().toLocaleTimeString() };
    }, true);
    installBtn._histBound = true;
  }

  async function renderHistoryModal() {
    const res = await fetch("/api/plugins");
    const installed = await res.json();
    const disabled = getDisabled();
    const hist = getHistory();

    const modRows = installed.map(m => {
      const isOff = disabled.has(m.name);
      const h = FDIP.healthRegistry[m.name] || { status: "OK" };
      const badge = h.status === "OK"
        ? `<span style="color:#86efac;font-weight:700;">[OK]</span>`
        : `<span style="color:#fca5a5;font-weight:700;">[ERR: ${h.error}]</span>`;
      return `<div style="display:flex;justify-content:space-between;align-items:center;padding:5px 0;border-bottom:1px solid #334155;">
        <span>${badge} <b>${m.name}</b> <small style="color:#94a3b8;">(${isOff ? "Disabled" : "Active"})</small></span>
        <div style="display:flex;gap:6px;">
          <button onclick="window._fdipToggleMod('${m.name}')">${isOff ? "Enable" : "Disable"}</button>
          <button style="background:#7f1d1d;" onclick="window._fdipRemoveMod('${m.name}')">Remove</button>
        </div>
      </div>`;
    }).join("") || "<div class='hint'>No external modules found.</div>";

    const logRows = hist.map(item =>
      `<div style="padding:4px 0;border-bottom:1px solid #1e293b;font-size:11px;">
        <b style="color:#38bdf8;">${item.id} &bull; ${item.name}</b> <span style="color:#94a3b8;">(${item.ts})</span><br/>
        <code>${item.summary}</code>
      </div>`
    ).join("") || "<div class='hint'>No version changes recorded yet.</div>";

    FDIP.openPluginModal(`
      <div class="row">
        <h2 style="margin:0;font-size:15px;color:#38bdf8;">Compressed Version History &amp; Module Health</h2>
        <button onclick="FDIP.closePluginModal()">Close</button>
      </div>
      <div class="card"><div class="card-title">Installed Modules &amp; Live Health Feedback</div>${modRows}</div>
      <div class="card"><div class="card-title">Compressed Change Log</div><div style="max-height:210px;overflow-y:auto;">${logRows}</div></div>
    `);
  }

  window._fdipToggleMod = function(name) {
    const dis = getDisabled();
    if (dis.has(name)) dis.delete(name); else dis.add(name);
    saveDisabled(dis);
    const hist = getHistory();
    hist.unshift({ id: "v" + (hist.length + 1), name, ts: new Date().toLocaleString(), summary: dis.has(name) ? "[disabled module]" : "[re-enabled module]" });
    saveHistory(hist);
    renderHistoryModal();
  };

  window._fdipRemoveMod = async function(name) {
    await fetch("/api/install_plugin", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, code: "// removed" })
    });
    const hist = getHistory();
    hist.unshift({ id: "v" + (hist.length + 1), name, ts: new Date().toLocaleString(), summary: "[removed module]" });
    saveHistory(hist);
    renderHistoryModal();
  };

  FDIP.addToolbarButton("History & Health", renderHistoryModal);
})(window.FDIP);