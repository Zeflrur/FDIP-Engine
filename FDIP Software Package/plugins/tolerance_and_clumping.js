// @visualTitle: Tolerance And Clumping
// Plugin: tolerance_and_clumping.js — Signed Overlap/Clearance & Formula-Preserving Clumping
(function(FDIP) {
  const MODULE = {
    meta: {
      name: "tolerance_and_clumping",
      version: "1.0.0",
      requires: ["getSessions", "getConfig", "addToolbarButton", "onSweepComplete"]
    },

    validate(api) {
      const missing = this.meta.requires.filter(fn => typeof api[fn] !== "function");
      return { ok: missing.length === 0, missing };
    },

    dryRun(mockCtx) {
      const s = mockCtx.getSessions();
      if (!s || !s.length) return { ok: false, reason: "No sessions available to compact." };
      return { ok: true, preview: "Signed tolerance & inward clumping pass ready." };
    },

    mount(api) {
      const state = {
        mode: "ratio",       // "ratio" (-1.0 to +1.0 of r0) or "units" (-r0 to +r0)
        tolerance: 0.0,      // > 0 interlocking overlap, 0 tangent, < 0 clearance gap
        clumpStrength: 0.65  // 0.0 (raw) to 1.0 (maximum inward compaction)
      };

      function getEffectiveSpacing(r0) {
        let overlapUnits = 0;
        if (state.mode === "ratio") {
          const clamped = Math.max(-2.0, Math.min(1.0, state.tolerance));
          overlapUnits = clamped * r0;
        } else {
          overlapUnits = Math.max(-r0 * 2.0, Math.min(r0, state.tolerance));
        }
        return Math.max(0.5, (2 * r0) - overlapUnits);
      }

      function compactSession(session) {
        if (!session || !session.units || session.units.length < 2) return;
        const cfg = api.getConfig();
        const r0 = session.units.at(0).r || cfg.r0 || 10;
        const minDist = getEffectiveSpacing(r0);
        const passes = Math.round(state.clumpStrength * 35);
        if (passes <= 0 && Math.abs(state.tolerance) < 1e-6) return;

        // Compute cluster centroid as attraction target
        let cx = 0, cy = 0;
        session.units.forEach(u => { cx += u.x; cy += u.y; });
        cx /= session.units.length;
        cy /= session.units.length;

        // Iterative inward pull + pairwise contact resolution
        for (let p = 0; p < Math.max(1, passes); p++) {
          const pull = 0.04 * state.clumpStrength;
          for (let i = 1; i < session.units.length; i++) {
            const u = session.units.at(i);
            u.x += (cx - u.x) * pull;
            u.y += (cy - u.y) * pull;
          }
          for (let i = 0; i < session.units.length; i++) {
            for (let j = i + 1; j < session.units.length; j++) {
              const a = session.units.at(i);
              const b = session.units.at(j);
              const targetD = ((a.r + b.r) / (2 * r0)) * minDist;
              const dx = b.x - a.x;
              const dy = b.y - a.y;
              const d = Math.hypot(dx, dy) || 1e-4;
              if (d < targetD) {
                const push = (targetD - d) * 0.52;
                const nx = dx / d, ny = dy / d;
                if (i > 0) { a.x -= nx * push; a.y -= ny * push; }
                b.x += nx * push;
                b.y += ny * push;
              }
            }
          }
        }

        // Recompute achieved enclosing radius & efficiency after compaction
        let maxR = 0;
        let areaSum = 0;
        session.units.forEach(u => {
          maxR = Math.max(maxR, Math.hypot(u.x, u.y) + u.r);
          areaSum += Math.PI * u.r * u.r;
        });
        session.rEff = maxR;
        const hullArea = Math.PI * maxR * maxR;
        session.eta = hullArea > 0 ? Math.min(0.999, areaSum / hullArea) : session.eta;
      }

      api.onSweepComplete((winner, allSessions) => {
        (allSessions || []).forEach(compactSession);
      });

      api.addToolbarButton("Tolerance & Clumping", () => {
        const cfg = api.getConfig();
        const r0 = cfg.r0 || 10;
        const maxBound = state.mode === "ratio" ? 1.0 : r0;
        const minBound = state.mode === "ratio" ? -1.0 : -r0;

        api.openPluginModal(`
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
            <h3 style="margin:0;color:#38bdf8;font-size:15px;">Signed Tolerance &amp; Clumping Controls</h3>
            <button onclick="FDIP.closePluginModal()">Close</button>
          </div>
          <div style="display:flex;flex-direction:column;gap:10px;font-size:12px;">
            <label>Tolerance Unit Mode:
              <select id="tcModeSel">
                <option value="ratio" ${state.mode === "ratio" ? "selected" : ""}>Portion of Inner Unit (-1.0 to +1.0)</option>
                <option value="units" ${state.mode === "units" ? "selected" : ""}>Absolute Units (-r0 to +r0)</option>
              </select>
            </label>
            <label>Signed Tolerance (+ Overlap / 0 Tangent / - Clearance Gap): <b id="tcTolVal">${state.tolerance.toFixed(2)}</b>
              <input id="tcTolRange" type="range" min="${minBound}" max="${maxBound}" step="0.05" value="${state.tolerance}" style="width:100%;" />
            </label>
            <label>Inward Clumping / Compaction Strength: <b id="tcClumpVal">${Math.round(state.clumpStrength * 100)}%</b>
              <input id="tcClumpRange" type="range" min="0" max="1" step="0.05" value="${state.clumpStrength}" style="width:100%;" />
            </label>
            <div style="color:#94a3b8;font-size:11px;">
              Applies automatically at the end of every sweep to pack units snugly without altering your formula's growth curve.
            </div>
          </div>
        `);

        setTimeout(() => {
          const modeSel = document.getElementById("tcModeSel");
          const tolRange = document.getElementById("tcTolRange");
          const tolVal = document.getElementById("tcTolVal");
          const clumpRange = document.getElementById("tcClumpRange");
          const clumpVal = document.getElementById("tcClumpVal");
          if (!modeSel) return;

          modeSel.onchange = () => {
            state.mode = modeSel.value;
            const lim = state.mode === "ratio" ? 1.0 : (api.getConfig().r0 || 10);
            tolRange.min = -lim;
            tolRange.max = lim;
            state.tolerance = Math.max(-lim, Math.min(lim, state.tolerance));
            tolRange.value = state.tolerance;
            tolVal.textContent = state.tolerance.toFixed(2);
          };
          tolRange.oninput = () => {
            state.tolerance = parseFloat(tolRange.value);
            tolVal.textContent = state.tolerance.toFixed(2);
          };
          clumpRange.oninput = () => {
            state.clumpStrength = parseFloat(clumpRange.value);
            clumpVal.textContent = Math.round(state.clumpStrength * 100) + "%";
          };
        }, 20);
      });
    }
  };

   const api = FDIP || window.FDIP;
  if (!api) return;
  if (api.registerSkeleton) api.registerSkeleton(MODULE);
  else if (MODULE.validate(api).ok) MODULE.mount(api);
})(typeof FDIP !== "undefined" ? FDIP : window.FDIP);