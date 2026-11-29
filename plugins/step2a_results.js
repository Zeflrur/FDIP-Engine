// @visualTitle: Step2a Results
// Plugin: step2a_results.js — Enlarged Winner Geometry & Highlighted Formula Modal
// Copyright (c) 2026 Zeflrur. SPDX-License-Identifier: AGPL-3.0-or-later
(function(FDIP) {
  const MODULE = {
    meta: {
      name: "step2a_results",
      version: "1.0.3",
      requires: new Array("getLeader", "getConfig", "theoreticalMinRadius", "openPluginModal", "addCompletionAction")
    },

    validate(api) {
      const missing = this.meta.requires.filter(fn => typeof api[fn] !== "function");
      return { ok: missing.length === 0, missing };
    },

    dryRun(mockCtx) {
      const w = mockCtx.getLeader();
      if (!w || !w.units || w.units.length === 0) {
        return { ok: false, reason: "Winner session contains zero placed units." };
      }
      const firstUnit = w.units.at(0) || { r: 10 };
      const rTheo = mockCtx.theoreticalMinRadius(w.units.length, firstUnit.r || 10);
      return {
        ok: true,
        preview: `Rendered ${w.units.length} units | Eta: ${(w.eta * 100).toFixed(2)}% | R_theo: ${rTheo.toFixed(1)}`
      };
    },

    mount(api) {
      api.addCompletionAction("View Test Results & Analysis", () => {
        const w = api.getLeader();
        const cfg = api.getConfig();
        if (!w || !w.units || !w.units.length) return;

        const firstUnit = w.units.at(0) || {};
        const r0 = firstUnit.r || cfg.r0 || 10;
        const rTheo = api.theoreticalMinRadius(w.units.length, r0);
        const gen0Count = w.units.filter(u => (u.gen || 0) === 0).length;
        const gen1Count = w.units.length - gen0Count;
        const scaleRatio = rTheo > 0 ? (w.rEff / rTheo).toFixed(3) : "N/A";

        api.openPluginModal(`
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
            <h2 style="margin:0;font-size:16px;color:#22c55e;">Step 2A &mdash; Winning Geometry &amp; Formula Analysis</h2>
            <button onclick="FDIP.closePluginModal()">Close</button>
          </div>
          <div id="step2aLayoutGrid" style="display:grid;grid-template-columns:1.3fr 1fr;gap:14px;align-items:start;">
            <div style="background:#090d16;border:1px solid #334155;border-radius:8px;padding:10px;text-align:center;">
              <canvas id="step2aCanvas" width="380" height="380" style="max-width:100%;border-radius:6px;"></canvas>
              <div style="font-size:11px;color:#94a3b8;margin-top:6px;">
                <span style="color:#38bdf8;">&#9679; Primary (Gen 0)</span> &nbsp;|&nbsp;
                <span style="color:#a855f7;">&#9679; Interstitial (Gen 1)</span> &nbsp;|&nbsp;
                <span style="color:#f59e0b;">-- FDIP R_theo</span> &nbsp;|&nbsp;
                <span style="color:#22c55e;">&#9675; Achieved R_eff</span>
              </div>
            </div>
            <div id="step2aMetricsCol" style="display:flex;flex-direction:column;gap:10px;font-size:12px;">
              <div style="background:#0f172a;border:1px solid #334155;border-radius:8px;padding:10px;">
                <div style="color:#94a3b8;font-size:11px;text-transform:uppercase;margin-bottom:6px;">Achieved Packing Metrics</div>
                <div><b>Packing Efficiency (&eta;):</b> <span style="color:#22c55e;font-size:14px;">${(w.eta * 100).toFixed(2)}%</span></div>
                <div><b>Achieved Radius (R_eff):</b> ${w.rEff.toFixed(2)} units</div>
                <div><b>FDIP Theoretical Min (R_theo):</b> ${rTheo.toFixed(2)} units</div>
                <div><b>Actual / Theoretical Ratio:</b> ${scaleRatio}x</div>
                <div><b>Units Placed:</b> ${w.units.length} total (${gen0Count} primary, ${gen1Count} Gen-1)</div>
                <div><b>Winning Sweep Offset:</b> ${Number(w.offset || 0).toFixed(4)}</div>
              </div>
              <div style="background:#052e16;border:1px solid #22c55e;border-radius:8px;padding:10px;">
                <div style="color:#86efac;font-size:11px;text-transform:uppercase;margin-bottom:6px;">Highlighted Winning Formula</div>
                <div style="font-family:monospace;color:#f8fafc;margin-bottom:4px;"><b>r(n) =</b> ${w.rExpr || cfg.rExpr}</div>
                <div style="font-family:monospace;color:#f8fafc;"><b>&theta;(n) =</b> ${w.thetaExpr || cfg.thetaExpr}</div>
              </div>
            </div>
          </div>
        `);

        setTimeout(() => {
          const cvs = document.getElementById("step2aCanvas");
          if (!cvs) return;
          const ctx = cvs.getContext("2d");
          const W = cvs.width, H = cvs.height, cx = W / 2, cy = H / 2;
          const maxR = Math.max(w.rEff, rTheo, cfg.R || 100) * 1.12;
          const scale = (W * 0.44) / maxR;

          ctx.fillStyle = "#090d16";
          ctx.fillRect(0, 0, W, H);

          // FDIP Theoretical Radius Ring (Dashed Amber)
          ctx.save();
          ctx.setLineDash(new Array(6, 4));
          ctx.strokeStyle = "#f59e0b";
          ctx.lineWidth = 1.5;
          ctx.beginPath();
          ctx.arc(cx, cy, rTheo * scale, 0, Math.PI * 2);
          ctx.stroke();
          ctx.restore();

          // Achieved Enclosing Radius Ring (Solid Green)
          ctx.strokeStyle = "#22c55e";
          ctx.lineWidth = 2;
          ctx.beginPath();
          ctx.arc(cx, cy, w.rEff * scale, 0, Math.PI * 2);
          ctx.stroke();

          // Placed Units
          w.units.forEach(u => {
            const px = cx + u.x * scale;
            const py = cy - u.y * scale;
            const pr = Math.max(1.5, u.r * scale);
            ctx.beginPath();
            ctx.arc(px, py, pr, 0, Math.PI * 2);
            ctx.fillStyle = (u.gen || 0) === 0 ? "rgba(56, 189, 248, 0.32)" : "rgba(168, 85, 247, 0.45)";
            ctx.fill();
            ctx.strokeStyle = (u.gen || 0) === 0 ? "#38bdf8" : "#c084fc";
            ctx.lineWidth = 1.2;
            ctx.stroke();
          });
        }, 20);
      });
    }
  };

  const api = FDIP || window.FDIP;
  if (!api) return;
  if (api.registerSkeleton) api.registerSkeleton(MODULE);
  else if (MODULE.validate(api).ok) MODULE.mount(api);
})(typeof FDIP !== "undefined" ? FDIP : window.FDIP);