 FDIP Engine — Microkernel & Security Architecture Roadmap

Goal: Build a frozen, assumption-free core engine that accepts any geometry, solver strategy, or physical constraint without core rewrites, executes untrusted community code inside strict capability boundaries, and emits a single, complete mathematical solution record.
Size Key: S = small patch, M = a few hundred lines, L = core architectural shift.

Phase 1: The Shape-Blind Microkernel (v0.4.0)

Strip hardcoded circle math, fixed-N loops, and DOM assumptions out of fdip_host.py so the core acts strictly as a pure state runner.

#	Item	Size	Deliverable & Architectural Guarantee
K1.1	Pure Data Pipeline (runPipeline)	M	Replace imperative mutation loops with a deterministic stage runner: Seed → Propose → Adjust (Forces) → Validate (Constraints) → Finalize. Plugins never mutate live state directly; they return state patches.
K1.2	Signed Distance & Clearance Contract (registerGeometry)	M	Remove all circle-specific math (r_a + r_b) from the core loop. The kernel asks the active geometry provider only two questions: clearance(unitA, unitB) and containerClearance(unit, container). Defaults to default_circle_geometry.
K1.3	Pluggable Solver Driver (registerSolverMode)	M	Replace the hardcoded for (n = 0; n < N) loop with a strategy interface (shouldContinue, adjustTarget, selectWinner). Unlocks Fill Mode, Fit Mode, and evolutionary search without touching the core.
K1.4	Read-Only vs. Write Phase Isolation	S	Deep-freeze (Object.freeze) state objects passed to read hooks (analytics, graphs, replay) so UI/chart plugins cannot accidentally corrupt solver coordinates.
K1.5	Auto-Generated API_SURFACE.md	S	A lightweight Python script run during unittest that extracts window.FDIP hook signatures and JSDoc comments into a <60-line file, giving any AI assistant an exact, zero-drift contract.


Phase 2: The "End-All" Distilled Solution Engine (v0.4.5)

Ensure the engine never outputs a half-baked intermediate formula, and instead produces a single, reproducible mathematical artifact containing all applied constraints.

#	Item	Size	Deliverable & Architectural Guarantee
K2.1	Distilled Solution Blueprint (schemaVersion: 1)	M	Standardize the final output object emitted by every run: { seedExpression, constraintStack, finalUnits, effectivePolarFit, metrics, engineHash }. Replay, exports, and A/B diffs all consume this single artifact.
K2.2	Post-Settlement Effective Fit Analyzer	M	After forces, boundary snaps, and clumping finish, compute the actual resulting radial/angular distribution \(r_{\text{actual}}(n), \theta_{\text{actual}}(n)\) and attach it alongside the seed formula so users see the true solved distribution.
K2.3	Unified Constraint Energy Interface (registerConstraintTerm)	L	Optional simultaneous solver mode where plugins register scalar energy/gradient functions (\(E_{\text{overlap}} + E_{\text{boundary}} + E_{\text{forces}} + E_{\text{formula}}\)). Minimizes all constraints together into one equilibrium state rather than sequential patches.
K2.4	Deterministic Event Stream Decoupling	M	Record every run as a pure JSON event log (seed, steps, events) completely detached from HTML5 Canvas rendering, enabling headless CLI sweeps, time-travel replay, and standalone HTML exports from one data source.


Phase 3: Alien Plugin Stress-Testing & Contract Probes (v0.5.0)

Automate architectural enforcement so neither human contributors nor AI assistants can accidentally re-introduce assumptions into the kernel.

#	Item	Size	Deliverable & Architectural Guarantee
K3.1	"Alien Plugin" Regression Suite (tests/test_kernel_contract.py)	M	Headless unit tests that mount synthetic, non-circular stress plugins (e.g., square units, custom stopping rules, multi-force stacks) on every commit. Fails immediately if core assumptions sneak back in.
K3.2	Hot-Reload Leak & Idempotency Guard	S	Automated test harness that mounts, hot-reloads 5 times, and unmounts every module while asserting zero duplicate DOM nodes, zero orphaned timers, and zero leaked MutationObserver instances.
K3.3	One-Time Legacy Plugin Migration	M	Migrate existing host plugins (step2a, step2b, step2c, tolerance_and_clumping, core_ui_layout) onto the frozen K1/K2 contracts, then lock fdip_host.py against feature additions.


Phase 4: Zero-Trust Runtime & Anti-Evasion Verification (v0.6.0)

Make bypassing static checks structurally useless at runtime while preventing malicious plugins from fingerprinting the test environment.

#	Item	Size	Deliverable & Architectural Guarantee
K4.1	Capability-Isolated Worker / Sandboxed <iframe> Runner	L	Execute untrusted community plugins inside a locked Web Worker or iframe sandbox="allow-scripts" (no allow-same-origin) communicating strictly via structured postMessage JSON—physically blocking access to localStorage, DOM, cookies, or 127.0.0.1 server endpoints.
K4.2	AST Static Allowlister (CI Gate)	M	Parse submitted plugin JS into an Abstract Syntax Tree (AST) rather than using regex. Automatically reject eval, new Function, fetch, global window/self access, and dynamic bracket property lookups (obj[var]) used to obfuscate payloads.
K4.3	Determinism & Fingerprint-Resistance Probe	M	In the throwaway CI VM, execute every plugin twice with identical seeds while randomizing environment properties (screen size, timezone, user-agent, execution timing). Reject any plugin whose output varies across runs.
K4.4	Randomized Input Fuzzing & Clock-Warp Harness	M	Subject plugins in the disposable VM to extreme edge inputs (\(N=0\), \(N=5000\), negative tolerances, NaN coordinates) and fast-forward virtual timers (setTimeout, Date.now) to trigger dormant time-bombs before human review.


Suggested Execution Order

1. Lock K1.1–K1.5 & K2.1 first so fdip_host.py has its permanent interfaces and output schema.
2. Build K3.1–K3.3 immediately afterward to verify the kernel with Alien Plugins and migrate your existing 0.3.0 plugins once.
3. Freeze fdip_host.py, then build K2.2–K2.4 and your feature roadmap (2.1 Solve Mode, 3.1 Interior Shapes, 3.2 Forces) purely as modular plugins.
4. Implement K4.1–K4.4 before opening the public community plugin hub (Tier 4).

