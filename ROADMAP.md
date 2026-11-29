# FDIP Engine — Roadmap & Tier List

**Author & Maintainer:** Zeflrur
**Framework:** FDIP (τ = 2π) — zero-dependency Python 3 + HTML5 Canvas
**Roadmap compiled:** 2026-11-28, from the uploaded host/sandbox/bundler/launcher sources, 20 plugin files, `FDIP_Goals.txt` and the Updates Log Book.

**Acknowledgments:** Core geometric framework, architecture and feature specifications by Zeflrur. Code scaffolding and iterative implementation assisted by Gemini (Google AI), Session Ref. FDIP-SANDBOX-PIPELINE-TAU, and Claude (Anthropic).

> Size key: **S** = one small plugin/patch, one sitting · **M** = a few hundred lines, one or two sittings · **L** = touches the host core, split into phases.

---

## Where the project stands

| Piece | State |
|---|---|
| `fdip_host.py` + bundled plugins | V1.08 builds with 8 plugins: hot_reload, step2a/2b/2c, step3, tolerance_and_clumping, ui_drawer_toggle, version_history |
| `core_ui_layout.js` v1.0.3 | Written, **not yet in a bundled build** |
| `fdip_sandbox.py` | V1.07 builds with 7 sandbox upgrades |
| `fdip_launcher.py` + `install_launcher.py` | Launcher Step 1 exists (process management, shortcuts); Steps 2–3 pending |
| `bundle_fdip.py` | Working; version = plugin count |

---

## Tier 0 — Housekeeping (do first; each is small and prevents bigger pain)

| # | Item | Size | Why |
|---|---|---|---|
| 0.1 | **Create the GitHub repo, `LICENSE` (e.g. MIT), `README.md`, this `ROADMAP.md`, `HANDOFF_PASSOFF.md`** | S | Your Ownership goal. Timestamped commits are your public record. Put your name on the copyright line. (General practice, not legal advice.) |
| 0.2 | **Repair `sandbox_plugins/line_numbers_and_history.js`** | S | It is corrupted: a different file was pasted into the middle of a string, so it fails a syntax check. Because it is bundled, it is already in sandbox V1.07. Restore it from the clean copy in `Line_Numbers_and_History.js` or the working version in the log book. |
| 0.3 | **Remove the case-duplicate** `Line_Numbers_and_History.js` vs `line_numbers_and_history.js` | S | On Windows/macOS these are the *same filename* and will overwrite each other. Keep one, lowercase. |
| 0.4 | **Resolve the `H` hotkey conflict** between `core_ui_layout.js` and `ui_drawer_toggle.js` | S | Both bind `H` to hide the sidebar, so one keypress toggles twice and cancels itself. Pick one owner (core_ui_layout) and retire the other, or have ui_drawer_toggle only keep its accordion logic. |
| 0.5 | **Make hot-reload idempotent** | S–M | `hot_reload_plugins.js` re-runs a changed plugin, which calls `addToolbarButton` again, so duplicate buttons pile up. This is the likely cause of the "duplicate shortcut buttons" you noted. Fix: have `addToolbarButton` replace by label, or have plugins register once under a key. |
| 0.6 | **Harden `bundle_fdip.py`** | S | `re.sub(r"\bV1\.\d+\b", ...)` rewrites *every* `V1.x` string in the source, including any inside changelog text. Use a dedicated marker such as `@@VERSION@@`. Also bundle the sandbox upgrades that currently get skipped (`smart_bracket_scanner…`, `static_code_lines`). |
| 0.7 | **Harden the HTTP handlers** (host + sandbox) | S | `do_POST` has no `try/except` and no fallthrough response for unknown paths, so a bad request leaves the browser hanging. Bind only to `127.0.0.1` (already done) and validate plugin names. |
| 0.8 | **Add a tiny headless test script** (`tests/`) using the same math as the solver | M | Assert invariants: no pair closer than `r_i + r_j − tolerance`, no unit outside a bounded container, `eta ≤ 0.9069`. This turns "I think clumping breaks the overlap rule" into a failing test, then a passing one. |

---

## Tier 1 — Visual accuracy, layout polish, rigid solver (immediate priority)

| # | Item | Size | Notes |
|---|---|---|---|
| 1.1 | **`aspect_and_zoom_fix.js` — isotropic 1:1 canvas + replay zoom** | M | `ResizeObserver` to match canvas pixel size to `clientWidth/clientHeight`; `scale = min(W,H) / (2·maxR)`. Replay zoom `= 1.15 · max(rEff, R)`, with a **Show R_theo** toggle (default off). Currently Step 2A/2C scale by `max(rEff, rTheo, R)·1.12`, which is why the replay looks tiny. |
| 1.2 | **`tolerance_and_clumping.js` v1.1 — rigid Gauss-Seidel projection** | M | Replace the single soft push with 5–10 sub-iterations per inward pull enforcing `d ≥ r_i + r_j − overlap` as a hard constraint. Add **Pin Anchor Seed**. Verify with the 0.8 test. |
| 1.3 | **`step2c_replay.js` v1.1 — replay from final solved coordinates** | M | Read `leader.units` (post-snap, post-compaction) directly. The current readout reports distance/angle from actual positions but labels them with the formula text, so after clumping the readout and the formula disagree. Add a Gen 1+ speed slider and **Jump to Gen 1+**. |
| 1.4 | **`core_ui_layout.js` v1.1** | M | Edge-tab collapse handle on the sidebar's right border; dock Spacing & Compaction in the left panel; dedupe the Results modal list; strip dev labels ("Step 2A/2B/2C/3") from user-facing text. Replace label-matching (`"Software Updater"`, etc.) with explicit registration, e.g. `addToolbarButton(label, fn, {group:"system"})`. |
| 1.5 | **Bundle `core_ui_layout`** into the next build | S | Check the version tag becomes V1.09. |

---

## Tier 2 — Inspection, calibration, and the plugin-vs-core restructure

| # | Item | Size | Notes |
|---|---|---|---|
| 2.1 | **`attempt_inspector.js` — clickable viewport cards & log rows** | M–L | Quick-Inspect popup (1:1 geometry, η, R_eff, offset) with "Expand full diagnostics". Needs each attempt to keep `(rExpr, thetaExpr, offset)` so it can be re-run deterministically. |
| 2.2 | **`r_theo_calibrator.js` — adaptive boundary offset** | M | See "R_theo note" below. Add an offset-tuner slider and an N-scaled default. |
| 2.3 | **`core_modules/` vs `plugins/` split** | M | Move results, graph, replay, series, tolerance, version history into `core_modules/` baked into the host by the bundler. Keep `plugins/` strictly for community extensions. |
| 2.4 | **`plugin_dropzone.js` — drag-and-drop `.js` importer** | S–M | Lives in System & Settings. Runs the same validate/dry-run contract as the sandbox before install. |
| 2.5 | **Unified System & Settings: "Launch Module Sandbox" button** | S | Host asks the launcher (or spawns the sandbox) on a free port. |
| 2.6 | **Launcher Step 2 — headless batch sweep + .json/.csv export** | M | Port the sweep math to pure Python, run with no canvas, progress bar + leaderboard. The 0.8 test harness shares this code. |
| 2.7 | **Launcher Step 3 — diagnostics, safe mode, community hub tab** | M | Folder health, malformed `.js` detection, "Launch in Safe Mode (core only)", links to the repo/docs. |

### R_theo note (what the numbers say)

The current formula is `R_theo = r0·(√(N/η_ideal) + 0.5)`. Comparing against best-known circle-in-circle packings that I recall (**please verify at packomania.com**), the +0.5 looks too large for small N:

| N | Formula (c = 0.5) | Best known R/r | Implied offset c |
|---|---|---|---|
| 7 | 3.278 | 3.000 | 0.22 |
| 19 | 5.077 | 4.864 | 0.29 |
| 37 | 6.887 | 6.759 | 0.37 |

So the ring is not a true *minimum* (real packings sit inside it), and the right offset grows slowly with N. That matches what you saw: the dashed ring looks exaggerated. Your instinct (offset scaled by N/radius, plus a tuner) is sound, and the calibrator can fit `c(N)` directly against reference data, which is also a good publishable result for the project.

---

## Tier 3 — Geometry, physics, and release

| # | Item | Size | Notes |
|---|---|---|---|
| 3.1 | **`min_enclosing_shape.js` — Unbounded "Shrink-Wrap"** | L | Place N units, then binary-search the smallest scale of the chosen shape (circle, hexagon, square, traced polygon) that encloses them all. |
| 3.2 | **`interior_shapes.js` — non-circular units** | L | `UnitShape2D` primitives (hexagon, square, capsule, ellipse) with SAT/Minkowski clearance. Needs the solver to stop assuming circles, so do it after 1.2 and 3.1. |
| 3.3 | **`external_forces.js`** | M | Toggleable gravity / boundary repulsion / anchor bias as optional force terms. |
| 3.4 | **SVG + CSV export** | S–M | Vector layout and coordinate table. High value for researchers and makers. |
| 3.5 | **`workstation_mode.js`** | S–M | Steam Deck (1280×800) vs ultrawide defaults; hotkeys (Space run/pause, Esc close, 1–9 inspect attempt). |
| 3.6 | **`plugins/examples/`** | S | 2–3 tiny commented example plugins (e.g. RF guard-band preset, scrap-sheet nester) so newcomers can write one in ~40 lines. |
| 3.7 | **Blueprint schema versioning** | S | Add a `schemaVersion` to stored/exported blueprints now, so old saved files keep loading as the format grows. |
| 3.8 | **`/api/community_catalog` + registry** | M | Only after the repo is live. |

---

## Suggested order of work

1. **Tier 0.1–0.4** (repo, license, fix the corrupted file, remove duplicate, hotkey conflict)
2. **0.8 test harness**, then **1.2 rigid clumping** (so the overlap fix is proven, not eyeballed)
3. **1.1 aspect/zoom**, **1.3 replay**, **1.4 core layout**, bundle
4. **0.5 / 0.6 / 0.7** hardening alongside any of the above
5. **2.x** in the order 2.2 → 2.1 → 2.3/2.4 → launcher steps
6. **3.x**, with 3.1 before 3.2

## Working method (keeps the project alive across sessions)

- **One plugin per session.** Upload only: that plugin, `fdip_host.py` (or the latest `fdip_host_V1_0N.py`), and this file.
- **Commit after every working build**, with a message naming the plugin and version.
- **Regenerate `HANDOFF_PASSOFF.md` at the end of each session** (file map, plugin versions, open bugs), and commit it so no single chat is a single point of failure.
- Keep the **Updates Log Book** as the narrative history; keep **this roadmap** as the plan.
