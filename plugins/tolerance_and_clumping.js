// @visualTitle: Tolerance And Clumping
// Plugin: tolerance_and_clumping.js — Signed Overlap/Clearance & Rigid Gauss-Seidel Clumping
// Copyright (c) 2026 Zeflrur. SPDX-License-Identifier: AGPL-3.0-or-later
(function(FDIP) {
  const MODULE = {
    meta: {
      name: "tolerance_and_clumping",
      version: "1.1.1",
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
        clumpStrength: 0.65, // 0.0 (raw) to 1.0 (maximum inward compaction)
        pinSeed: true        // keep unit 0 (the formula's seed) fixed while the rest compacts around it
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

      // Rigid Gauss-Seidel projection: for every pair closer than its allowed distance, move the two
      // circles apart along the line between their centres, one pair after another (so later pairs
      // see earlier corrections). Neighbour lookup uses a uniform grid so large N stays fast.
      function projectOnce(units, pinned, scale, cell) {
        const grid = new Map();
        for (let i = 0; i < units.length; i++) {
          const key = Math.floor(units[i].x / cell) + "," + Math.floor(units[i].y / cell);
          const bucket = grid.get(key);
          if (bucket) bucket.push(i); else grid.set(key, [i]);
        }
        let worst = 0;
        for (let i = 0; i < units.length; i++) {
          const a = units[i];
          const cx = Math.floor(a.x / cell), cy = Math.floor(a.y / cell);
          for (let gx = cx - 1; gx <= cx + 1; gx++) {
            for (let gy = cy - 1; gy <= cy + 1; gy++) {
              const bucket = grid.get(gx + "," + gy);
              if (!bucket) continue;
              for (let k = 0; k < bucket.length; k++) {
                const j = bucket[k];
                if (j <= i) continue;
                const b = units[j];
                const target = (a.r + b.r) * scale;
                let dx = b.x - a.x, dy = b.y - a.y;
                let d = Math.hypot(dx, dy);
                if (d >= target) continue;
                if (d < 1e-9) { dx = 1e-6 * (j - i); dy = 0; d = Math.abs(dx); }
                const nx = dx / d, ny = dy / d;
                const gap = target - d;
                worst = Math.max(worst, gap);
                const aFixed = pinned && i === 0;
                if (aFixed) {
                  b.x += nx * gap; b.y += ny * gap;
                } else {
                  a.x -= nx * gap * 0.5; a.y -= ny * gap * 0.5;
                  b.x += nx * gap * 0.5; b.y += ny * gap * 0.5;
                }
              }
            }
          }
        }
        return worst;
      }

      // Largest overlap between any pair (read-only check, grid-accelerated).
      function maxViolation(units, scale, cell) {
        const grid = new Map();
        for (let i = 0; i < units.length; i++) {
          const key = Math.floor(units[i].x / cell) + "," + Math.floor(units[i].y / cell);
          const bucket = grid.get(key);
          if (bucket) bucket.push(i); else grid.set(key, [i]);
        }
        let worst = 0;
        for (let i = 0; i < units.length; i++) {
          const a = units[i];
          const cx = Math.floor(a.x / cell), cy = Math.floor(a.y / cell);
          for (let gx = cx - 1; gx <= cx + 1; gx++) {
            for (let gy = cy - 1; gy <= cy + 1; gy++) {
              const bucket = grid.get(gx + "," + gy);
              if (!bucket) continue;
              for (let k = 0; k < bucket.length; k++) {
                const j = bucket[k];
                if (j <= i) continue;
                const b = units[j];
                const gap = (a.r + b.r) * scale - Math.hypot(b.x - a.x, b.y - a.y);
                if (gap > worst) worst = gap;
              }
            }
          }
        }
        return worst;
      }

      // Inward "gravity" pass: each unit slides straight toward the target point, stopping the
      // instant it would come closer than its allowed distance to any neighbour. A valid layout
      // therefore stays valid by construction (no overlap can be created), even in jammed packings.
      function slideInward(units, pinned, scale, cell, tx, ty, maxStep, deadline) {
        const grid = new Map();
        const cellKey = (u) => Math.floor(u.x / cell) + "," + Math.floor(u.y / cell);
        for (let i = 0; i < units.length; i++) {
          const key = cellKey(units[i]);
          const bucket = grid.get(key);
          if (bucket) bucket.push(i); else grid.set(key, [i]);
        }
        const order = units.map((u, i) => i).filter(i => !(pinned && i === 0));
        order.sort((i, j) => Math.hypot(units[i].x - tx, units[i].y - ty) - Math.hypot(units[j].x - tx, units[j].y - ty));

        let moved = 0;
        for (let n = 0; n < order.length; n++) {
          if ((n & 63) === 0 && Date.now() > deadline) break;
          const i = order[n];
          const u = units[i];
          const toX = tx - u.x, toY = ty - u.y;
          const dist = Math.hypot(toX, toY);
          if (dist < 1e-9) continue;
          const dx = toX / dist, dy = toY / dist;
          let limit = Math.min(maxStep, dist);

          const cx = Math.floor(u.x / cell), cy = Math.floor(u.y / cell);
          const reach = Math.ceil(limit / cell);          // also look ahead along the path
          for (let gx = cx - 1 - reach; gx <= cx + 1 + reach; gx++) {
            for (let gy = cy - 1 - reach; gy <= cy + 1 + reach; gy++) {
              const bucket = grid.get(gx + "," + gy);
              if (!bucket) continue;
              for (let k = 0; k < bucket.length; k++) {
                const j = bucket[k];
                if (j === i) continue;
                const q = units[j];
                const wx = u.x - q.x, wy = u.y - q.y;
                const target = (u.r + q.r) * scale;
                const dw = dx * wx + dy * wy;                // < 0 means we are heading toward q
                if (dw >= 0) continue;
                const disc = dw * dw - (wx * wx + wy * wy - target * target);
                if (disc < 0) continue;                      // path never gets that close
                const t = -dw - Math.sqrt(disc);             // first contact along the ray
                if (t < limit) limit = Math.max(0, t);
              }
            }
          }
          if (limit <= 1e-9) continue;
          const oldKey = cellKey(u);
          u.x += dx * limit; u.y += dy * limit;
          moved += limit;
          const newKey = cellKey(u);
          if (newKey !== oldKey) {
            const ob = grid.get(oldKey);
            ob.splice(ob.indexOf(i), 1);
            const nb = grid.get(newKey);
            if (nb) nb.push(i); else grid.set(newKey, [i]);
          }
        }
        return moved;
      }

      function compactSession(session) {
        if (!session || !session.units || session.units.length < 2) return;
        const cfg = api.getConfig();
        const units = session.units;
        const r0 = units.at(0).r || cfg.r0 || 10;
        const minDist = getEffectiveSpacing(r0);
        const scale = minDist / (2 * r0);            // pair target = (ri + rj) * scale
        const passes = Math.round(state.clumpStrength * 35);
        if (passes <= 0 && Math.abs(state.tolerance) < 1e-6) return;

        // Snapshot so a failed compaction can never leave the user with a worse, invalid layout.
        const snapshot = units.map(u => ({ x: u.x, y: u.y }));
        const maxR = units.reduce((m, u) => Math.max(m, u.r), r0);
        const cell = Math.max(1e-6, 2 * maxR * Math.max(scale, 1));
        const pinned = state.pinSeed;
        const t0 = Date.now();
        const BUDGET_MS = 500;
        const tol = 2e-5 * r0;
        const revert = (why) => {
          units.forEach((u, i) => { u.x = snapshot[i].x; u.y = snapshot[i].y; });
          session.compaction = { reverted: true, reason: why, iterations: 0, residual: 0 };
        };

        // Step 1 - make the starting layout valid for the chosen tolerance (rigid Gauss-Seidel projection).
        let residual = maxViolation(units, scale, cell);
        let iters = 0;
        while (residual >= tol && iters < 150 && Date.now() - t0 < BUDGET_MS * 0.4) {
          residual = projectOnce(units, pinned, scale, cell);
          iters++;
        }
        if (residual >= tol) residual = maxViolation(units, scale, cell);
        if (residual >= tol * 50) return revert("could not reach a valid non-overlapping start");

        // Step 2 - inward radial clumping toward the seed (or centroid).
        let tx = 0, ty = 0;
        if (pinned) { tx = units[0].x; ty = units[0].y; }
        else { units.forEach(u => { tx += u.x; ty += u.y; }); tx /= units.length; ty /= units.length; }
        const maxStep = r0 * (0.2 + 0.8 * state.clumpStrength);
        let passCount = 0;
        for (let p = 0; p < passes && Date.now() - t0 < BUDGET_MS; p++) {
          const moved = slideInward(units, pinned, scale, cell, tx, ty, maxStep, t0 + BUDGET_MS);
          passCount++;
          if (moved < 1e-3 * r0) break;               // nothing left to gain
        }

        // Step 3 - verify. Sliding cannot create overlaps, but never trust, always check.
        residual = maxViolation(units, scale, cell);
        if (residual >= tol * 50) return revert("final overlap check failed");
        session.compaction = { reverted: false, residual: residual, iterations: iters + passCount, ms: Date.now() - t0 };

        // Recompute achieved enclosing radius & efficiency from the validated layout
        let outerR = 0;
        let areaSum = 0;
        units.forEach(u => {
          outerR = Math.max(outerR, Math.hypot(u.x, u.y) + u.r);
          areaSum += Math.PI * u.r * u.r;
        });
        session.rEff = outerR;
        const hullArea = Math.PI * outerR * outerR;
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
            <label style="display:flex;gap:8px;align-items:center;">
              <input id="tcPinSeed" type="checkbox" ${state.pinSeed ? "checked" : ""} />
              Pin seed anchor (keep the first unit fixed while the rest compacts around it)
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
          const pinBox = document.getElementById("tcPinSeed");
          if (pinBox) pinBox.onchange = () => { state.pinSeed = pinBox.checked; };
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