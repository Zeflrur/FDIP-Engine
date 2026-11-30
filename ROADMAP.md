# FDIP Engine - Roadmap

**Author & Maintainer:** Zeflrur. Updated 2026-11-29 (v0.2.2). License: AGPL-3.0-or-later.

**Vision:** a general, formula-driven layout engine: any unit shape, any container, any growth algorithm, extensible by small plugins, running anywhere with nothing to install, with a community that can share work safely.

**Idea credits.** Every item without a mark comes from Zeflrur's own goals, requests and design decisions. Items marked **✦** were brainstormed by **Claude (Anthropic)** on 2026-11-29 (full list with reasoning in [IDEAS.md](IDEAS.md)) and adopted by the maintainer. Where the maintainer shaped a brainstormed idea, the notes say so.

Size key: **S** = one small patch, **M** = a few hundred lines, **L** = touches the core, delivered in phases. Every item ships with a test or a browser check where possible.

## Tester feedback log (2026-11-29)

| Note | Where it went |
|---|---|
| Sidebar tab showed through the Results popup | **Fixed in 0.2.1** (regression test added) |
| Replay only works with circle containers | **1.2** |
| Choose either "container size -> fit as many units as possible" or "number of units -> smallest container" | **2.1 Solve Mode** |
| Circles drawn as ovals | **1.1** |
| Plugin hub must never serve unverified code; previews, badges, security team | **Tier 4** (maintainer's design) |
| MIT could be used to close the software | **Switched to AGPL-3.0-or-later (0.2.2)**; follow-ups in section "Licensing & policy" |

## Done

| Release | Highlights |
|---|---|
| 0.1.0 | Repo, docs, test harness, server hardening (local-only requests, launcher script/expression whitelists), bundler hardening, corrupted/missing plugin recovery |
| 0.2.0 | Launcher buttons fixed, free-port fallback, menus no longer grow, sidebar tab, real `#sidebar` lookup, sandbox override/loose-plugin buttons, **overlap-free clumping solver**, real-browser tests |
| 0.2.1 | Sidebar tab no longer draws over popups |
| 0.2.2 | **AGPL-3.0-or-later** headers everywhere (tests enforce them); bundler summary bug fixed |

---

## Tier 1 - Rendering foundation (recommended next)

Everything later (Solve Mode, non-circle units, README screenshots) is drawn by this code, so it comes first.

| # | Item | Size | Notes |
|---|---|---|---|
| 1.1 | **Square, undistorted canvases.** `aspect_and_zoom_fix.js`: canvas pixel size follows its card via `ResizeObserver`; one uniform scale `min(W,H) / (2*maxR)`; replay zoom `1.15 * max(rEff, R)`; "Show R_theo" toggle, off by default | M | Ovals confirmed in a real screenshot at 1280x800 |
| 1.2 | **Container-aware rendering.** New host API `getContainerOutline()` returning `{shape, R, vertices}` (circle has no vertices; square / hexagon / custom polygon reuse `getContainerVertices`). Results, Replay and Graph draw the real outline; circular `R_eff` / `R_theo` rings are replaced for non-circle containers by area-based references the host already computes | M | Do together with 1.1 |
| 1.3 | **Replay from the final solved coordinates.** Read post-snap, post-clumping `(x, y, r)`; show measured distance/angle next to the formula; Gen 1+ speed slider and "Jump to Gen 1+" | M | Today the readout labels measured values with the formula text |
| 1.4 | **UI cleanup.** Merge `ui_drawer_toggle` into `core_ui_layout`; explicit button groups (`addToolbarButton(label, fn, {group})`) instead of label matching; dock Spacing & Compaction in the sidebar; remove "Step 2A/2B/2C/3" wording from user text | M | |
| 1.5 | **README screenshots / short capture** produced in the real browser so they match the app ✦ | S | After 1.1 |
| 1.6 | **About dialog** ✦: version, license (AGPL-3.0-or-later), link to the source repository, credits and acknowledgments | S | Keeps attribution visible and gives network users an obvious source link |

## FDIP Engine - Micro Kernel & Security Architecture Roadmap 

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


## Tier 2 - Solve Mode, calibration, structure

### 2.1 Solve Mode: what do you want the engine to solve for? (L, four phases)

Today `R` (container size), `r0` (unit size) and `N` (unit count) are typed in independently. Solve Mode lets you fix some and have the engine answer the third, using whichever growth algorithm(s) you select:

| Mode | You set | The engine finds |
|---|---|---|
| **Manual** (today's behaviour, stays the default) | `R`, `r0`, `N` | The layout, and how well it packs |
| **Fill container** | container shape + `R`, `r0` | The **most units** that fit |
| **Fit units** | `N`, `r0`, container shape | The **smallest container** that holds them |

| Phase | Deliverable | Notes |
|---|---|---|
| A | Mode selector; `solveMode` in `getConfig()`; **Fill container** for any container: place until saturated (stop after a run of consecutive rejected placements, not at a fixed N); report "N achieved" in results and ledger | Smallest useful slice |
| B | **Fit units, circle container.** Place N units without a boundary, report the smallest enclosing circle (first about the seed, later the true minimum enclosing circle) | The host already computes `R_eff` in unbounded mode |
| C | **Fit units, hexagon / square / custom polygon.** Closed-form minimal scale for the formula's layout, then iterative refinement that re-places units against the boundary and binary-searches the size | Old "Shrink-Wrap" item |
| D | **Compare algorithms in the chosen mode** ✦: run every selected growth pattern and rank them ("smallest container for N = 60", "most units in R = 160"), reusing the Series benchmark | |

Both modes respect signed tolerance and clumping; the ledger records mode, free variable and result.

### Other Tier 2 items

| # | Item | Size |
|---|---|---|
| 2.2 | `r_theo_calibrator.js`: N- and radius-scaled boundary offset + tuner slider (see note below) | M |
| 2.3 | `attempt_inspector.js`: clickable viewport cards and log rows, Quick-Inspect popup, expandable diagnostics | M-L |
| 2.4 | `core_modules/` (built into the host) vs `plugins/` (community only) split | M |
| 2.5 | `plugin_dropzone.js`: drag-and-drop `.js` importer that runs the validate/dry-run contract first; retire the copy/paste "Software Updater". Manual installs stay available but are always labelled **unverified** | S-M |
| 2.6 | Launcher: headless sweep polish (progress, CSV/JSON export) sharing one solver with the tests | M |
| 2.7 | Sandbox: explicit `@requires` / `@order` headers instead of alphabetical load order ✦ | S |

### R_theo note
`R_theo = r0 * (sqrt(N / eta_ideal) + 0.5)`. Against best-known circle-in-circle packings as I recall them (**verify at packomania.com**):

| N | Formula (c = 0.5) | Best known R/r | Implied offset |
|---|---|---|---|
| 7 | 3.278 | 3.000 | 0.22 |
| 19 | 5.077 | 4.864 | 0.29 |
| 37 | 6.887 | 6.759 | 0.37 |

The fixed +0.5 overshoots at small N, so the ring is not a true minimum, and the right offset grows slowly with N. Solve Mode Fit (2.1 B) will give an actual measured minimum to calibrate against.

## Tier 3 - Geometry, forces, export, host features

| # | Item | Size | Notes |
|---|---|---|---|
| 3.1 | `interior_shapes.js`: hexagons, squares, capsules, ellipses via SAT / Minkowski clearance | L | Needs renderer and solver to stop assuming circles (1.1-1.3 help); Solve Mode then works for them |
| 3.2 | **Forces & contact model** (`external_forces.js`) ✦: forces *propose* movement, one contact solver *enforces* the signed-tolerance rule, so clumping becomes the "inward gravity" force and every force is overlap-safe. Includes directional gravity, attraction/repulsion points, boundary push, anchor bias, force presets ("settle like sand", "pack toward a corner") | M-L | Design note in IDEAS.md section 1 |
| 3.3 | **Soft contact option** ✦: units may compress with a stiffness setting instead of a hard stop (canopies, foam, cells); off by default | M | After 3.2 |
| 3.4 | **Shake / anneal** ✦: small seeded jostle with cooling to escape jammed layouts; reproducible | M | After 3.2 |
| 3.5 | **Export: SVG and CSV** | S-M | |
| 3.6 | **DXF export** ✦ (plain-text format read by laser cutters and CNC software) | S-M | |
| 3.7 | **Interactive HTML export** ✦: one self-contained file with the final layout and slow-motion replay, no server needed | M | Teaching, forum posts, papers |
| 3.8 | **Keep-out zones / holes** ✦: draw regions units may not enter (bolt holes, wood knots, sheet defects) | M | Essential for real nesting |
| 3.9 | **Real-world units and product presets** ✦: millimetres/inches; coins, washers, bottle caps, pipes, rods; kerf and clearance | M | |
| 3.10 | **Robustness score** ✦: jitter sizes/positions by +/- x % many times and report how efficiency degrades | M | Tells engineers if a layout survives real tolerances |
| 3.11 | **A/B compare with diff** ✦; **session autosave, undo/redo** ✦ | M | |
| 3.12 | **Auto-Discover formulas** ✦: built-in optimiser (random search, then evolutionary) tunes a formula's constants for a given container and N; runs headless from the launcher | M-L | Possible genuinely new results |
| 3.13 | **Gap to best-known** ✦: compare against a *sourced* reference data file (contributors extend it; no numbers from memory) | M | Makes the efficiency chart credible |
| 3.14 | **Teaching mode** ✦: guided tour, annotated "why does efficiency jump around (sawtooth)?", classroom experiments, printable handouts | M | |
| 3.15 | `workstation_mode.js`: Steam Deck vs ultrawide defaults; hotkeys (Space run/pause, Esc close, 1-9 inspect attempt) plus **gamepad navigation, colour-blind-safe palettes, large-text mode, shipped Steam Input profile** ✦ | M | |
| 3.16 | `plugins/examples/` (RF guard-band preset, scrap-sheet nester) and **`docs/PLUGIN_AUTHORING.md`** ✦: API reference + skeleton + sandbox rules + copy-paste prompt so anyone can use any AI assistant to write a valid plugin | S | |
| 3.17 | `schemaVersion` in stored/exported blueprints; reproducibility stamp (engine version + all parameters) in every export ✦ | S | Do before blueprints multiply |

## Tier 4 - Trusted community platform (maintainer's design)

**Principle: the hub never serves unverified code.** Nothing a stranger posts reaches the one-click download list until it has been reviewed and tested away from users' machines. Manual installs (drag-and-drop, 2.5) remain possible but sit outside the hub and are always labelled **unverified, install at your own risk**.

### How a plugin gets into the hub

1. **Submit.** The author posts the plugin in the community forum (or opens a pull request) with a description, tags and screenshots.
2. **Automated checks.** The Lite Sandbox contract tests run (mounting twice adds nothing twice, hot-reload safe, no leaked timers/observers, handles empty and huge data), plus a static permission scan (`fetch`, `XMLHttpRequest`, `eval`, `new Function`, `import()`, cookies, `window.open`, storage use).
3. **Throwaway virtual environment.** The plugin runs in a disposable machine (for example a CI runner) in a headless browser **with the network blocked**, driving the host through its API while recording what it does: buttons and popups it adds, hooks it registers, storage it touches, network attempts, errors, time and memory. The environment is destroyed afterwards.
4. **Human review.** Security reviewers read the code and the recorded report. At least two sign off; nobody reviews their own plugin.
5. **Pin and publish.** The approved version is pinned by **SHA-256 hash** and added to the catalog. **Any change to the code is a new version and starts again at step 2**; a badge belongs to one exact hash.
6. **Revocation.** If something harmful is found later, the version goes on a revocation list; the launcher checks it and disables the plugin on the user's next start, with an explanation.

### What users see before installing
- **Preview of what it adds** (generated automatically in step 3, not written by the author): list of toolbar buttons / popups / hooks / formulas, "before and after" screenshots or a short capture, the permissions it uses in plain language, and a diff against the previous verified version.
- The author's description, license, tags and compatibility (plugin API version).

### Badges and tags
| Badge | Meaning |
|---|---|
| **Verified by Security Team** | Passed steps 2-4 for this exact hash; shows reviewers and date |
| **Official** | Maintained in the main repository |
| **Popular** | Community votes / stars; no tracking (an opt-in anonymous install counter may come later) |
| **Community group tags** | Education, RF/Antenna, Maker/Nesting, Agroforestry, Research, Accessibility... |
| **Compatible / Needs update** | Matches the current plugin API version or not |
| **Revoked** | Withdrawn; will be disabled |

### Foundations (small, protect everything after)

| # | Item | Size | Notes |
|---|---|---|---|
| 4.1 | **Plugin API versioning** ✦: `FDIP.apiVersion`, `meta.api`, written deprecation policy | S-M | Otherwise one core change silently breaks every community plugin |
| 4.2 | **Sandbox contract tests + permission scanner** ✦ | M | The duplicate-button bugs fixed in 0.2.0 are what this catches |
| 4.3 | **Safe expression evaluator in the browser** ✦ (no `new Function`), compile once and reuse | M | Formulas currently run as JavaScript; required before sharing formulas, and a speed-up |
| 4.4 | **Recipes + Verify** ✦: one text string describes a run; a button recomputes and confirms the claimed efficiency | S-M | Trust by recomputation |
| 4.5 | **Report a problem / copy diagnostics** ✦ (launcher + host) pre-filling a forum post or issue with version, OS, plugin list and last error, reviewed by the user first; "Share to Gallery" | S | Right after the repo is public |

### Platform

| # | Item | Size | Notes |
|---|---|---|---|
| 4.6 | **Community forum.** Community-run and community-moderated, with a separate **Security Reviewer** group (not the same as forum moderators). Start on **GitHub Discussions** (free, searchable, roles map to moderators and reviewers) and move to a dedicated forum if the community outgrows it | S to start | Maintainer's design; hosting choice can change later |
| 4.7 | **Reviewer program and policy**: how reviewers are chosen, the checklist, conflict-of-interest rule, appeals, response times; published as `docs/SECURITY_REVIEW.md` | S-M | The process matters as much as the code |
| 4.8 | **Verification pipeline in CI** (steps 2-3 above, automated report attached to each submission) | L | Builds on 4.1-4.2 |
| 4.9 | **Hub client in the launcher**: browse and search `catalog.json` (static file, hashes, tags, badges, previews), offline snapshot for Steam Deck, install = download -> hash must match -> preview -> confirm -> install -> hot-reload, keep the last 3 versions with one-click rollback ✦, revocation check | L | Builds on 4.8 |
| 4.10 | **Formula packs** ✦ (JSON data, run through 4.3), the safest thing for non-coders to share; same review path, lighter | M | |
| 4.11 | **Challenges** ✦ ranked by verified recipes | S | Needs 4.4 and Solve Mode |
| 4.12 | **Repo hygiene** ✦: `CITATION.cff` + Zenodo DOI, code of conduct, issue/PR templates, `CODEOWNERS`, `good first issue` labels | S each | Cheap; makes the repo look and feel maintained |
| 4.13 | Translations (JSON string tables) ✦ | M | Contribution without writing code |

**Honest limits.** No review can prove a plugin harmless: harmful behaviour can be hidden or delayed. That is why the design layers defences (static scan, behaviour in a disposable VM, two human reviewers, hash pinning, permission previews, revocation, Safe Mode, rollback) instead of trusting any single check.

## Tier 5 - Tooling & efficiency

| # | Item | Size |
|---|---|---|
| 5.1 | **Speed** ✦: compile each formula once (today it is rebuilt on every evaluation); grid-accelerated overlap checks in the host (clumping already uses one); **Web Worker** sweeps so the page never freezes and "Concurrent" is real parallelism | M |
| 5.2 | **Bundler:** `MANIFEST.json` with SHA-256 of every bundled plugin + auto changelog ✦; custom build wizard with presets *Classroom / Maker / Researcher* ✦; dependency-aware ordering ✦; single double-clickable `.pyz` via `zipapp` ✦; size/health report ✦; release helper (bundle, test, manifest, release notes) ✦ | M |
| 5.3 | **Sandbox:** real fixtures (stored blueprints, empty, N = 5000, jammed, non-circular) ✦; plugin wizard that scaffolds a skeleton ✦; profiler for mount time and observers ✦ | M |
| 5.4 | **Launcher:** **Plugin Bisect** ✦ (finds *which* plugin breaks the UI by disabling halves and asking "better?"); profiles ("Classroom", "Dev", "Minimal") ✦; headless CLI + queue (`--headless recipe.json --out results/`) ✦; update checker (notify only) ✦; diagnostics bundle (one zip) ✦; workspace health with one-click fixes ✦; gamepad-friendly launcher and documented "add to Steam" steps ✦ | M |
| 5.5 | Launcher language picker (after 4.13) ✦ | S |

## Tier 6 - Research & long term

All ✦ unless noted.

- **Spheres and higher dimensions:** the same growth-formula idea on a sphere and in 3D, as a plugin family.
- **Learn the formula:** given a target density map or hand-drawn arrangement, search for a formula that reproduces it.
- **Domain packs:** RF array guard bands, solar-field spacing, orchard layouts, scrap-sheet nesting; each a formula pack plus presets plus a short guide (these domains came from Zeflrur's original use-case list).
- **Physical test loop:** export to DXF/SVG, cut or print it, photograph it, import the photo and compare to the prediction.
- **Packings as sound or art:** a hook for outreach and education.

## Licensing & policy (AGPL-3.0-or-later)

Decided by the maintainer in 0.2.2: the code is under the **GNU AGPL v3.0 or later** so that it cannot be taken closed-source. Releases 0.1.0 - 0.2.1 were published under MIT and stay available under it to those who received them. Open questions to settle (and, where it matters, to confirm with a lawyer; none of this is legal advice):

| # | Item | Notes |
|---|---|---|
| L.1 | **Plugin license policy** ✦: whether separately written plugins loaded into the app count as part of the program is genuinely unsettled; decide and publish a rule. Suggested start: hub-listed plugins must use an OSI-approved license compatible with the AGPL, authors keep their copyright | Decide before 4.9 ships |
| L.2 | **Contribution terms** ✦: choose between the Developer Certificate of Origin (`Signed-off-by:` on commits) and a Contributor License Agreement. Relicensing or dual-licensing later needs every contributor's consent, so decide *before* outside contributions arrive | Decide before the repo advertises for contributors |
| L.3 | **Name and logo policy** ✦: the AGPL does not protect the project's name; consider a short naming/trademark policy so modified forks are not mistaken for the original | |
| L.4 | **Source-offer visibility** ✦: the About dialog (1.6) links to the source; keep that link when anyone deploys a modified version as a network service | |
| L.5 | **`LICENSE` file**: use the official AGPL-3.0 text from gnu.org. It is intentionally not included in release zips from this project's assistants | Maintainer's copy is authoritative |

## Recommended order
1. **1.1 + 1.2** (undistorted canvases and container-aware rendering), then **1.5** screenshots and **1.6** About dialog.
2. **4.12 and 4.5** (repo hygiene and "Report a problem") as soon as the repo is public; **L.1-L.2** decisions; **4.6** start the forum on GitHub Discussions.
3. **2.1 Phase A and B** (Solve Mode for circle containers).
4. **5.1** speed work, **1.3** replay from solved coordinates, **1.4** UI cleanup.
5. **4.1-4.4** foundations, **4.7** reviewer policy, then **4.8** pipeline, **4.9** hub and **4.10** formula packs.
6. **2.1 Phase C and D**, **2.2** calibrator, **2.3** inspector, then Tier 3, 5 and 6 as interest dictates.

## Working method
- One feature per session. Provide the plugin(s), the current `fdip_host.py`, this file and `HANDOFF_PASSOFF.md`.
- Commit after every working build, naming the plugin and version, with an `Assisted-by:` trailer where an AI tool helped.
- Run `python3 -m unittest discover -s tests -v` before committing; regenerate `HANDOFF_PASSOFF.md` at the end of a session.
