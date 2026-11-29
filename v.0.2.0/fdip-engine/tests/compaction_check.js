// Loads plugins/tolerance_and_clumping.js with a mock FDIP api, runs its post-sweep
// compaction on synthetic layouts at tolerance 0, and reports the worst overlap.
// Prints one JSON line; the Python test decides pass/fail.
const fs = require("fs");
const path = require("path");
const code = fs.readFileSync(path.join(__dirname, "..", "plugins", "tolerance_and_clumping.js"), "utf8");

let sweepHook = null;
const api = {
  getSessions: () => [],
  getConfig: () => ({ r0: 10 }),
  addToolbarButton() {},
  onSweepComplete(fn) { sweepHook = fn; }
};
new Function("FDIP", code)(api);
if (!sweepHook) { console.log(JSON.stringify({ error: "plugin did not register onSweepComplete" })); process.exit(0); }

function hexDisc(rings, r) {
  const pts = [];
  for (let q = -rings; q <= rings; q++) {
    for (let p = -rings; p <= rings; p++) {
      if (Math.abs(q + p) > rings) continue;
      pts.push({ x: 2 * r * (q + p / 2), y: 2 * r * (Math.sqrt(3) / 2) * p, r, gen: 0, step: pts.length });
    }
  }
  // Like a real FDIP layout, unit 0 (the seed) sits at the centre.
  pts.sort((a, b) => Math.hypot(a.x, a.y) - Math.hypot(b.x, b.y));
  pts.forEach((u, i) => { u.step = i; });
  return pts;
}
function phyllotaxis(n, r, spread) {
  const pts = [];
  for (let i = 0; i < n; i++) {
    const rad = spread * r * Math.sqrt(i + 0.5);
    const ang = i * 2.39996323;
    pts.push({ x: rad * Math.cos(ang), y: rad * Math.sin(ang), r, gen: 0, step: i });
  }
  return pts;
}
function worstOverlap(units) {
  let worst = 0, pairs = 0;
  for (let i = 0; i < units.length; i++)
    for (let j = i + 1; j < units.length; j++) {
      const d = Math.hypot(units[i].x - units[j].x, units[i].y - units[j].y);
      const gap = units[i].r + units[j].r - d;       // > 0 means the circles overlap
      if (gap > 1e-6) pairs++;
      worst = Math.max(worst, gap);
    }
  return { worst, pairs };
}

const out = {};
for (const [name, units] of [["hex37_tangent", hexDisc(3, 10)], ["phyllotaxis60_loose", phyllotaxis(60, 10, 2.0)], ["phyllotaxis400_loose", phyllotaxis(400, 10, 2.0)]]) {
  const s = { units, eta: 0.5, rEff: 0 };
  const t0 = Date.now();
  sweepHook(s, [s]);
  const ms = Date.now() - t0;
  const o = worstOverlap(s.units);
  out[name] = { worstOverlapUnits: +o.worst.toFixed(5), worstOverlapPctOfR: +(o.worst / 10 * 100).toFixed(3), overlappingPairs: o.pairs,
                eta: +s.eta.toFixed(4), ms, reverted: !!(s.compaction && s.compaction.reverted) };
}
console.log(JSON.stringify(out));
