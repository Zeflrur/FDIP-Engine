// @visualTitle: Step2b Graph
// Plugin: step2b_graph.js — FDIP Ideal, Sawtooth Median & Sweep Attempt Efficiency Graph
// Copyright (c) 2026 Zeflrur. SPDX-License-Identifier: AGPL-3.0-or-later
(function(FDIP) {
  const MODULE = {
    meta: {
      name: "step2b_graph",
      version: "1.1.0",
      requires: new Array("getSessions", "getLeader", "getConfig", "addToolbarButton", "openPluginModal", "fitCanvas", "watchCanvas")
    },

    validate(api) {
      const missing = this.meta.requires.filter(fn => typeof api[fn] !== "function");
      return { ok: missing.length === 0, missing };
    },

    dryRun(mockCtx) {
      const sessions = mockCtx.getSessions();
      if (!sessions || !sessions.length) {
        return { ok: false, reason: "No sweep sessions available to plot." };
      }
      return {
        ok: true,
        preview: `Ready to plot ${sessions.length} attempt(s) against FDIP ideal (90.69%) & median floor.`
      };
    },

    mount(api) {
      const IDEAL_2D = ((Math.PI) / Math.sqrt(12)) * 100; // ~90.69%

      // Sawtooth-acknowledged median efficiency curve as a function of unit count N
      function sawtoothMedianPct(N) {
        const nSafe = Math.max(1, N);
        const boundaryDrag = 18.5 / Math.sqrt(nSafe + 1.2);
        const sawtoothRipple = 2.4 * Math.sin(Math.sqrt(nSafe) * Math.PI);
        return Math.max(45.0, Math.min(IDEAL_2D - 1.5, IDEAL_2D - boundaryDrag + sawtoothRipple));
      }

      function renderChartCanvas(canvasId) {
        const cvs = document.getElementById(canvasId);
        if (!cvs) return;
        const ctx = cvs.getContext("2d");
        const sessions = (api.getSessions() || []).slice().sort((a, b) => (a.id || 0) - (b.id || 0));
        const leader = api.getLeader();
        if (!sessions.length) return;

        const fit = api.fitCanvas(cvs);               // buffer matches the on-screen size: no stretched text or dots
        const W = fit.w, H = fit.h;
        ctx.setTransform(fit.dpr, 0, 0, fit.dpr, 0, 0);
        const padL = 44, padR = 18, padT = 22, padB = 30;
        const plotW = W - padL - padR;
        const plotH = H - padT - padB;

        const etas = sessions.map(s => (s.eta || 0) * 100);
        const medians = sessions.map(s => sawtoothMedianPct((s.units && s.units.length) || 1));
        const minY = Math.max(0, Math.floor((Math.min(...etas, ...medians) - 8) / 5) * 5);
        const maxY = 100;

        const xForIdx = (i) => {
          if (sessions.length === 1) return padL + plotW / 2;
          return padL + (i / (sessions.length - 1)) * plotW;
        };
        const yForPct = (pct) => padT + plotH - ((pct - minY) / (maxY - minY)) * plotH;

        ctx.fillStyle = "#090d16";
        ctx.fillRect(0, 0, W, H);

        // Horizontal grid & Y-axis labels
        ctx.strokeStyle = "#1e293b";
        ctx.lineWidth = 1;
        ctx.font = "10px system-ui, sans-serif";
        ctx.fillStyle = "#64748b";
        for (let pct = minY; pct <= maxY; pct += 10) {
          const y = yForPct(pct);
          ctx.beginPath();
          ctx.moveTo(padL, y);
          ctx.lineTo(W - padR, y);
          ctx.stroke();
          ctx.fillText(pct + "%", 8, y + 3);
        }

        // 1. FDIP Ideal Top Envelope (Dashed Amber)
        const yIdeal = yForPct(IDEAL_2D);
        ctx.save();
        ctx.setLineDash(new Array(6, 4));
        ctx.strokeStyle = "#f59e0b";
        ctx.lineWidth = 1.6;
        ctx.beginPath();
        ctx.moveTo(padL, yIdeal);
        ctx.lineTo(W - padR, yIdeal);
        ctx.stroke();
        ctx.restore();
        ctx.fillStyle = "#fbbf24";
        ctx.fillText("FDIP Ideal (90.69%)", padL + 6, yIdeal - 5);

        // 2. Sawtooth-Acknowledged Median Curve (Dashed Cyan)
        ctx.save();
        ctx.setLineDash(new Array(4, 3));
        ctx.strokeStyle = "#38bdf8";
        ctx.lineWidth = 1.5;
        ctx.beginPath();
        sessions.forEach((s, i) => {
          const x = xForIdx(i);
          const y = yForPct(medians.at(i));
          if (i === 0) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        });
        ctx.stroke();
        ctx.restore();

        // 3. Attempt Efficiency Trajectory Line
        ctx.strokeStyle = "rgba(148, 163, 184, 0.55)";
        ctx.lineWidth = 1.5;
        ctx.beginPath();
        sessions.forEach((s, i) => {
          const x = xForIdx(i);
          const y = yForPct(etas.at(i));
          if (i === 0) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        });
        ctx.stroke();

        // 4. Plot Attempt Nodes & Highlight Winner in Glowing Green
        sessions.forEach((s, i) => {
          const x = xForIdx(i);
          const pct = etas.at(i);
          const y = yForPct(pct);
          const isWinner = leader && s.id === leader.id;

          ctx.beginPath();
          ctx.arc(x, y, isWinner ? 6 : 3.8, 0, Math.PI * 2);
          ctx.fillStyle = isWinner ? "#22c55e" : "#ef4444";
          ctx.fill();
          ctx.strokeStyle = isWinner ? "#bbf7d0" : "#fecaca";
          ctx.lineWidth = isWinner ? 2 : 1;
          ctx.stroke();

          ctx.fillStyle = "#64748b";
          ctx.fillText("#" + (s.id || i + 1), x - 6, H - 10);

          if (isWinner) {
            ctx.fillStyle = "#86efac";
            ctx.font = "bold 11px system-ui, sans-serif";
            const label = `Winner: ${pct.toFixed(1)}% (off=${Number(s.offset || 0).toFixed(2)})`;
            const textX = Math.min(W - padR - 135, Math.max(padL + 4, x - 45));
            ctx.fillText(label, textX, Math.max(padT + 12, y - 10));
            ctx.font = "10px system-ui, sans-serif";
          }
        });
      }

      function drawChart(canvasId) {
        const el = document.getElementById(canvasId);
        if (!el) return;
        api.watchCanvas(el, () => renderChartCanvas(canvasId));
        renderChartCanvas(canvasId);
      }

      function buildGraphCardHtml(canvasId) {
        return `
          <div id="step2bGraphCard" style="background:#0f172a;border:1px solid #334155;border-radius:8px;padding:10px;">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
              <span style="color:#38bdf8;font-size:11px;font-weight:700;text-transform:uppercase;">Sweep Efficiency vs. FDIP Ideal &amp; Median</span>
              <span style="font-size:10px;color:#94a3b8;">
                <span style="color:#f59e0b;">-- Ideal</span> &nbsp;
                <span style="color:#38bdf8;">-- Median</span> &nbsp;
                <span style="color:#22c55e;">&#9679; Winner</span>
              </span>
            </div>
            <canvas id="${canvasId}" style="width:100%;aspect-ratio:360/190;display:block;border-radius:6px;"></canvas>
          </div>
        `;
      }

      // Automatically dock into Step 2A's Results Modal whenever it opens
      const observer = new MutationObserver(() => {
        const metricsCol = document.getElementById("step2aMetricsCol");
        if (metricsCol && !document.getElementById("step2bGraphCard")) {
          metricsCol.insertAdjacentHTML("beforeend", buildGraphCardHtml("step2bModalCanvas"));
          drawChart("step2bModalCanvas");
        }
      });
      observer.observe(document.body, { childList: true, subtree: true });

      // Also expose a direct toolbar button to inspect the chart anytime
      api.addToolbarButton("Efficiency Graph", () => {
        api.openPluginModal(`
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
            <h3 style="margin:0;color:#38bdf8;font-size:15px;">Step 2B &mdash; Sweep Efficiency Comparison</h3>
            <button onclick="FDIP.closePluginModal()">Close</button>
          </div>
          ${buildGraphCardHtml("step2bStandaloneCanvas")}
        `);
        setTimeout(() => drawChart("step2bStandaloneCanvas"), 20);
      });
    }
  };

  const api = FDIP || window.FDIP;
  if (!api) return;
  if (api.registerSkeleton) api.registerSkeleton(MODULE);
  else if (MODULE.validate(api).ok) MODULE.mount(api);
})(typeof FDIP !== "undefined" ? FDIP : window.FDIP);