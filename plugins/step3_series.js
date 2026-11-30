// @visualTitle: Step3 Series
// Plugin: step3_series.js — Blueprint Storage & Comparative Series Benchmark
// Copyright (c) 2026 Zeflrur. SPDX-License-Identifier: AGPL-3.0-or-later
(function(FDIP) {
  const MODULE = {
    meta: {
      name: "step3_series",
      version: "1.0.1",
      requires: new Array("getLeader", "getConfig", "theoreticalMinRadius", "theoreticalRadiusFor", "addToolbarButton", "openPluginModal")
    },

    validate(api) {
      const missing = this.meta.requires.filter(fn => typeof api[fn] !== "function");
      return { ok: missing.length === 0, missing };
    },

    dryRun(mockCtx) {
      const w = mockCtx.getLeader();
      if (!w || !w.units || !w.units.length) {
        return { ok: false, reason: "No leader layout available to store or benchmark." };
      }
      return { ok: true, preview: "Blueprint storage & series comparator ready." };
    },

    mount(api) {
      const STORE_KEY = "fdip_saved_blueprints_v1";
      const getSaved = () => {
        try { return JSON.parse(localStorage.getItem(STORE_KEY) || "[]"); }
        catch { return new Array(); }
      };

      const SERIES_METHODS = new Array(
        { name: "Golden Swirl", rExpr: "r_step * sqrt(n + offset)", thetaExpr: "n * tau / (phi ** 2)" },
        { name: "Phyllotaxis Tight", rExpr: "r_step * sqrt(n + 0.5 + offset)", thetaExpr: "n * 2.39996323" },
        { name: "Branching Tree", rExpr: "r_step * (1 + floor(n / 6) + offset)", thetaExpr: "(n % 6) * (tau / 6) + floor(n / 6) * 0.25" },
        { name: "Harmonic Wave", rExpr: "r_step * sqrt(n + offset) * (1 + 0.12 * sin(n))", thetaExpr: "n * tau / (phi ** 2)" },
        { name: "Logarithmic Vortex", rExpr: "r_step * log(n + 2 + offset) * 2.1", thetaExpr: "n * 0.6180339 * tau" }
      );

      function evaluateMethodQuick(rExpr, thetaExpr, cfg, offsetVal) {
        const r0 = cfg.r0 || 10;
        const R = cfg.R || 150;
        const targetN = cfg.targetN || 36;
        const bounded = cfg.bounded !== false;
        const r_step = 2 * r0;
        const tau = Math.PI * 2;
        const phi = (1 + Math.sqrt(5)) / 2;

        const rFn = new Function("n", "offset", "r0", "R", "r_step", "tau", "phi", "with(Math){ return (" + rExpr + "); }");
        const tFn = new Function("n", "offset", "r0", "R", "r_step", "tau", "phi", "with(Math){ return (" + thetaExpr + "); }");

        const placed = new Array();
        let maxR = 0;
        for (let k = 0; k < targetN * 4 && placed.length < targetN; k++) {
          let rad = 0, ang = 0;
          try {
            rad = Number(rFn(k, offsetVal, r0, R, r_step, tau, phi));
            ang = Number(tFn(k, offsetVal, r0, R, r_step, tau, phi));
          } catch (e) { break; }
          if (!Number.isFinite(rad) || !Number.isFinite(ang)) continue;

          const x = rad * Math.cos(ang);
          const y = rad * Math.sin(ang);
          if (bounded && Math.hypot(x, y) + r0 > R + 1e-6) continue;

          let overlap = false;
          for (let i = 0; i < placed.length; i++) {
            const u = placed.at(i);
            if (Math.hypot(x - u.x, y - u.y) < (2 * r0) - 1e-5) { overlap = true; break; }
          }
          if (!overlap) {
            placed.push({ x, y, r: r0 });
            maxR = Math.max(maxR, Math.hypot(x, y) + r0);
          }
        }
        const refR = bounded ? R : Math.max(maxR, r0);
        const eta = refR > 0 ? (placed.length * r0 * r0) / (refR * refR) : 0;
        return { placedCount: placed.length, rEff: maxR, eta };
      }

      function saveCurrentBlueprint(downloadJson) {
        const w = api.getLeader();
        const cfg = api.getConfig();
        if (!w || !w.units || !w.units.length) return null;

        const r0 = w.units.at(0).r || cfg.r0 || 10;
        const bp = {
          id: "BP-" + Date.now().toString(36).toUpperCase(),
          savedAt: new Date().toLocaleString(),
          rExpr: w.rExpr || cfg.rExpr,
          thetaExpr: w.thetaExpr || cfg.thetaExpr,
          offset: Number(w.offset || 0),
          unitCount: w.units.length,
          etaPct: Number(((w.eta || 0) * 100).toFixed(2)),
          rEff: Number((w.rEff || 0).toFixed(2)),
          rTheo: Number(api.theoreticalRadiusFor(w.units).toFixed(2)),
          config: cfg,
          units: w.units
        };

        const list = getSaved();
        list.unshift(bp);
        localStorage.setItem(STORE_KEY, JSON.stringify(list.slice(0, 25)));

        if (downloadJson) {
          const blob = new Blob([JSON.stringify(bp, null, 2)], { type: "application/json" });
          const a = document.createElement("a");
          a.href = URL.createObjectURL(blob);
          a.download = `fdip_blueprint_${bp.id}.json`;
          a.click();
        }
        return bp;
      }

      function openSeriesBenchmarkModal() {
        const w = api.getLeader();
        const cfg = api.getConfig();
        if (!w || !w.units || !w.units.length) return;

        const offVal = Number(w.offset || 0);
        const results = new Array({
          name: "Current Winner (Active)",
          rExpr: w.rExpr || cfg.rExpr,
          thetaExpr: w.thetaExpr || cfg.thetaExpr,
          placedCount: w.units.length,
          rEff: w.rEff,
          eta: w.eta,
          isCurrent: true
        });

        SERIES_METHODS.forEach(m => {
          const sim = evaluateMethodQuick(m.rExpr, m.thetaExpr, cfg, offVal);
          results.push({ ...m, ...sim, isCurrent: false });
        });

        results.sort((a, b) => (b.eta || 0) - (a.eta || 0));

        const rowsHtml = results.map((r, idx) => {
          const badge = r.isCurrent
            ? `<span style="background:#14532d;color:#86efac;padding:2px 6px;border-radius:4px;font-size:10px;">ACTIVE WINNER</span>`
            : `<span style="color:#64748b;font-size:10px;">Preset</span>`;
          return `
            <tr style="border-bottom:1px solid #334155;background:${r.isCurrent ? "rgba(34,197,94,0.1)" : "transparent"};">
              <td style="padding:6px;">#${idx + 1}</td>
              <td style="padding:6px;"><b>${r.name}</b> ${badge}<br/><code style="font-size:10px;color:#94a3b8;">r=${r.rExpr}</code></td>
              <td style="padding:6px;text-align:right;">${r.placedCount}</td>
              <td style="padding:6px;text-align:right;">${Number(r.rEff || 0).toFixed(1)}</td>
              <td style="padding:6px;text-align:right;color:${idx === 0 ? "#22c55e" : "#f8fafc"};font-weight:700;">${((r.eta || 0) * 100).toFixed(2)}%</td>
            </tr>
          `;
        }).join("");

        api.openPluginModal(`
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
            <h3 style="margin:0;color:#38bdf8;font-size:15px;">Step 3 &mdash; Multi-Formula Comparative Series Benchmark</h3>
            <button onclick="FDIP.closePluginModal()">Close</button>
          </div>
          <div style="font-size:11px;color:#94a3b8;margin-bottom:8px;">
            Comparing your active winning method against standard &tau;=2&pi; presets under identical container &amp; offset (${offVal.toFixed(3)}) parameters:
          </div>
          <table style="width:100%;border-collapse:collapse;font-size:12px;text-align:left;">
            <thead>
              <tr style="border-bottom:1px solid #475569;color:#94a3b8;font-size:11px;">
                <th style="padding:6px;">Rank</th>
                <th style="padding:6px;">Growth Method &amp; Formula</th>
                <th style="padding:6px;text-align:right;">Units</th>
                <th style="padding:6px;text-align:right;">R_eff</th>
                <th style="padding:6px;text-align:right;">Efficiency (&eta;)</th>
              </tr>
            </thead>
            <tbody>${rowsHtml}</tbody>
          </table>
        `);
      }

      // Auto-dock post-results prompt bar at the bottom of Step 2A's Results Modal
      const observer = new MutationObserver(() => {
        const grid = document.getElementById("step2aLayoutGrid");
        if (grid && !document.getElementById("step3PromptBar")) {
          const bar = document.createElement("div");
          bar.id = "step3PromptBar";
          bar.style.cssText = "margin-top:12px;padding:10px 12px;background:#0f172a;border:1px solid #38bdf8;border-radius:8px;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;";
          bar.innerHTML = `
            <span style="font-size:12px;color:#e2e8f0;">
              <strong style="color:#38bdf8;">Next Step:</strong> Would you like to store this winning blueprint or run a comparative series test against other formulas?
            </span>
            <div style="display:flex;gap:8px;flex-wrap:wrap;">
              <button id="step3SaveLocalBtn" style="background:#0369a1;color:#fff;border:none;padding:6px 10px;font-size:11px;">Store Blueprint</button>
              <button id="step3ExportJsonBtn" style="background:#15803d;color:#fff;border:none;padding:6px 10px;font-size:11px;">Export .JSON</button>
              <button id="step3RunSeriesBtn" style="background:#d97706;color:#fff;border:none;padding:6px 10px;font-size:11px;">Run Series Comparison</button>
            </div>
          `;
          grid.parentElement.appendChild(bar);

          document.getElementById("step3SaveLocalBtn").onclick = (ev) => {
            const bp = saveCurrentBlueprint(false);
            if (bp) ev.target.textContent = `Stored (${bp.id})!`;
          };
          document.getElementById("step3ExportJsonBtn").onclick = () => saveCurrentBlueprint(true);
          document.getElementById("step3RunSeriesBtn").onclick = openSeriesBenchmarkModal;
        }
      });
      observer.observe(document.body, { childList: true, subtree: true });

      api.addToolbarButton("Series & Blueprints", openSeriesBenchmarkModal);
    }
  };

  const api = FDIP || window.FDIP;
  if (!api) return;
  if (api.registerSkeleton) api.registerSkeleton(MODULE);
  else if (MODULE.validate(api).ok) MODULE.mount(api);
})(typeof FDIP !== "undefined" ? FDIP : window.FDIP);