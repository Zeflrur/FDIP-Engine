# FDIP Engine - Roadmap

**Author & Maintainer:** Zeflrur. Updated 2026-11-28 after the v0.1.0 release preparation.
Size key: **S**

## Project Vision 
Target: a general layout engine for any unit shape and any container, driven by formulas and plugins.

## Tier 0 - Housekeeping (v0.1.0)

| # | Item | Status |
|---|---|---|
| 0.1 | Repo, MIT LICENSE, README, CONTRIBUTING, SECURITY, HANDOFF, CHANGELOG | Done |
| 0.2 | Repair corrupted `line_numbers_and_history.js` | Done |
| 0.3 | Remove case-duplicate filenames; recover `static_code_lines.js` | Done |
| 0.4 | `H` hotkey conflict (core_ui_layout vs ui_drawer_toggle) | Done (ui_drawer_toggle 1.0.2). Both still exist; Tier 1.4 merges them |
| 0.5 | Hot reload duplicates buttons / hooks | Done in host API (replace-by-label, keyed hooks) |
| 0.6 | Bundler hardening (`--root`, skip junk, no global `V1.x` rewrite) | Done |
| 0.7 | Server hardening: local-only Host/Origin guard, JSON-only writes, body cap, 403/404, name sanitising | Done (host, sandbox, launcher) |
| 0.8 | Test harness (23 checks, 1 expected failure) | Done |
| 0.9 | Launcher: script whitelist, expression AST whitelist, status crash, headless sweep return value, safe mode wired up, plugin-sync query-string route | Done |

## Tier 1 - Visual accuracy & rigid solver (next)

| # | Item | Size | Notes |
|---|---|---|---|
| 1.1 | `aspect_and_zoom_fix.js`: isotropic 1:1 canvases via `ResizeObserver`; replay zoom `1.15 * max(rEff, R)`; "Show R_theo" toggle (off by default) | M | Step 2A/2C currently scale by `max(rEff, rTheo, R) * 1.12` |
| 1.2 | `tolerance_and_clumping.js` v1.1: rigid Gauss-Seidel projection (5-10 sub-iterations per pull), Pin Anchor Seed | M | **Flip the expected-failure test in `tests/test_repo.py` to a normal test.** Reproduced today: up to 24 % of a radius of overlap at tolerance 0, and reported η inflated by it. After this lands, recompute η only from validated (non-overlapping) layouts |
| 1.3 | `step2c_replay.js` v1.1: replay from final solved `(x, y, r)`; Gen 1+ speed slider; "Jump to Gen 1+" | M | Readout currently labels measured distance/angle with the formula text, which disagrees after compaction |
| 1.4 | `core_ui_layout.js` v1.1: edge-tab collapse handle; dock Spacing & Compaction in the left panel; dedupe results list; strip "Step 2A/2B/2C/3" wording; explicit button groups (`addToolbarButton(label, fn, {group})`) instead of label matching; absorb `ui_drawer_toggle` | M | |
| 1.5 | Keep bundles current (V1.09 host / V1.08 sandbox with this release) | S | |

## Tier 2 - Inspection, calibration, structure

| # | Item | Size |
|---|---|---|
| 2.1 | `attempt_inspector.js`: clickable viewport cards and log rows, Quick-Inspect popup, expandable diagnostics | M-L |
| 2.2 | `r_theo_calibrator.js`: N- and radius-scaled boundary offset + tuner slider | M |
| 2.3 | `core_modules/` (built into the host) vs `plugins/` (community only) split | M |
| 2.4 | `plugin_dropzone.js`: drag-and-drop `.js` importer that runs the validate/dry-run contract first | S-M |
| 2.5 | "Launch Module Sandbox" button inside System & Settings | S |
| 2.6 | Launcher step 2: headless sweep UI polish (progress bar, CSV/JSON export) and share one solver with the tests | M |
| 2.7 | Launcher step 3: folder diagnostics, safe-mode button polish, community hub tab | M |
| 2.8 | Retire the in-page "Software Updater" copy/paste path in favour of 2.4 | S |

### R_theo note
`R_theo = r0 * (sqrt(N / eta_ideal) + 0.5)`. Against best-known circle-in-circle packings as I recall them (**verify at packomania.com**):

| N | Formula (c = 0.5) | Best known R/r | Implied offset |
|---|---|---|---|
| 7 | 3.278 | 3.000 | 0.22 |
| 19 | 5.077 | 4.864 | 0.29 |
| 37 | 6.887 | 6.759 | 0.37 |

The fixed +0.5 overshoots at small N, so the ring is not a true minimum, and the right offset grows slowly with N. A calibrator that fits `c(N)` to reference data directly addresses the exaggerated ring.

## Tier 3 - Geometry, physics, release

| # | Item | Size |
|---|---|---|
| 3.1 | `min_enclosing_shape.js`: Unbounded "Shrink-Wrap" (circle / hexagon / square / traced polygon) | L |
| 3.2 | `interior_shapes.js`: hexagons, squares, capsules, ellipses (SAT / Minkowski) | L |
| 3.3 | `external_forces.js`: gravity, boundary repulsion, anchor bias | M |
| 3.4 | SVG + CSV export | S-M |
| 3.5 | `workstation_mode.js`: Steam Deck vs ultrawide defaults; hotkeys | S-M |
| 3.6 | `plugins/examples/` (RF guard-band preset, scrap-sheet nester) | S |
| 3.7 | `schemaVersion` in stored/exported blueprints | S |
| 3.8 | `/api/community_catalog` once the repo is live | M |
| 3.9 | GitHub Releases workflow: attach `fdip_host_V1.0N.py` builds instead of committing them | S |

## Working method
- One plugin per session. Provide the plugin, the current `fdip_host.py`, this file and `HANDOFF_PASSOFF.md`.
- Commit after every working build, naming the plugin and version, with an `Assisted-by:` trailer where an AI tool helped.
- Regenerate `HANDOFF_PASSOFF.md` at the end of each session.
