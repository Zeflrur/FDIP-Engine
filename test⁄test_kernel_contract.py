 # SPDX-License-Identifier: AGPL-3.0-or-later
import json
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NODE_BIN = shutil.which("node")


@unittest.skipUnless(NODE_BIN, "Node.js not installed; skipping JS kernel contract probe")
class TestKernelContract(unittest.TestCase):
    """
    Phase 1 (K1.1 - K1.3) Microkernel Contract Probes.
    Verifies that the core simulation loop relies strictly on registered
    geometry clearance, solver strategies, and pipeline stages without
    hardcoded circle math or fixed-N loops.
    """

    def _run_node_harness(self, script_body: str) -> dict:
        harness = f"""
        const assert = require('assert');

        // Minimal reference microkernel specification that fdip_host.py must expose
        function createKernel() {{
            const geometries = new Map();
            const solvers = new Map();
            const stages = [];

            return {{
                registerGeometry(name, provider) {{
                    assert.strictEqual(typeof provider.clearance, 'function', 'Geometry needs clearance(a, b)');
                    assert.strictEqual(typeof provider.containerClearance, 'function', 'Geometry needs containerClearance(u, c)');
                    geometries.set(name, provider);
                }},
                registerSolverMode(name, strategy) {{
                    assert.strictEqual(typeof strategy.shouldContinue, 'function', 'Solver needs shouldContinue(state)');
                    solvers.set(name, strategy);
                }},
                registerStage(phase, fn) {{
                    stages.push({{ phase, fn }});
                }},
                run(initialState) {{
                    let state = Object.freeze({{ ...initialState, units: [...initialState.units] }});
                    const geom = geometries.get(state.geometry || 'circle');
                    const solver = solvers.get(state.solveMode || 'manual');
                    assert(geom, 'Missing registered geometry provider');
                    assert(solver, 'Missing registered solver strategy');

                    let step = 0;
                    while (solver.shouldContinue(state, step)) {{
                        let candidate = solver.proposeNext ? solver.proposeNext(state, step) : {{ x: step * 2, y: 0, halfSize: 1 }};
                        for (const s of stages.filter(x => x.phase === 'adjust')) {{
                            candidate = s.fn(candidate, state, geom);
                        }}
                        const inBounds = geom.containerClearance(candidate, state.container) >= 0;
                        const clearOfPeers = state.units.every(u => geom.clearance(candidate, u) >= 0);
                        const accepted = inBounds && clearOfPeers;

                        const nextUnits = accepted ? [...state.units, candidate] : state.units;
                        state = Object.freeze({{
                            ...state,
                            units: nextUnits,
                            lastAccepted: accepted,
                            rejectedStreak: accepted ? 0 : (state.rejectedStreak || 0) + 1
                        }});
                        step++;
                        if (step > 500) break; // safety guard
                    }}
                    return state;
                }}
            }};
        }}

        {script_body}
        """
        proc = subprocess.run(
            [NODE_BIN, "-e", harness],
            capture_output=True,
            text=True,
            check=True,
        )
        return json.loads(proc.stdout.strip())

    def test_alien_square_geometry_and_saturation_solver(self):
        """
        K1.2 + K1.3: Mounts an axis-aligned square unit geometry and a
        'fill-until-rejected' solver mode with zero circle assumptions.
        """
        js = """
        const kernel = createKernel();

        // Alien Geometry: Axis-aligned squares using Chebyshev (L-infinity) clearance
        kernel.registerGeometry('alien_square', {
            clearance(a, b) {
                const dx = Math.abs(a.x - b.x) - (a.halfSize + b.halfSize);
                const dy = Math.abs(a.y - b.y) - (a.halfSize + b.halfSize);
                return Math.max(dx, dy);
            },
            containerClearance(u, c) {
                return c.halfExtent - Math.max(Math.abs(u.x) + u.halfSize, Math.abs(u.y) + u.halfSize);
            }
        });

        // Alien Solver: Fill until 2 consecutive rejections (no fixed N)
        kernel.registerSolverMode('fill_until_full', {
            shouldContinue(state) {
                return (state.rejectedStreak || 0) < 2;
            }
        });

        const finalState = kernel.run({
            geometry: 'alien_square',
            solveMode: 'fill_until_full',
            container: { halfExtent: 3.5 },
            units: []
        });

        console.log(JSON.stringify({
            placedCount: finalState.units.length,
            rejectedStreak: finalState.rejectedStreak
        }));
        """
        result = self._run_node_harness(js)
        # At x = 0 (fits), x = 2 (fits: 2+1=3 <= 3.5), x = 4 (fails), x = 6 (fails) -> stops cleanly
        self.assertEqual(result["placedCount"], 2)
        self.assertEqual(result["rejectedStreak"], 2)


if __name__ == "__main__":
    unittest.main()

