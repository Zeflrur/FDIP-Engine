# FDIP Engine - Handoff / Resume Guide

**Author & Maintainer:** Zeflrur. Updated 2026-11-29 (release v0.2.2). License: AGPL-3.0-or-later (maintainer keeps the official LICENSE file; it is not in the release zip).
**Development assistance (credited as tooling):** Gemini (Google AI), Session Ref. FDIP-SANDBOX-PIPELINE-TAU (continuing FDIP-MOD-HOST-TAU); Claude (Anthropic), v0.1.0 release-preparation session.

Paste this file (plus `ROADMAP.md`) into any new AI session, upload the file(s) you want changed, and ask for the next roadmap item.

## Architecture in one paragraph
Pure Python 3 stdlib servers serve single-page HTML apps. `fdip_host.py` is the simulator + plugin host (`window.FDIP` API); `fdip_sandbox.py` validates plugins against mock data (`window.SANDBOX` API); `fdip_launcher.py` is a Control Center that starts/stops them; `bundle_fdip.py` bakes `plugins/` and `sandbox_plugins/` into single-file builds (version tag `V1.0N`, N = plugin count). All three servers bind 127.0.0.1 and reject non-local Host/Origin.

## Files
- `plugins/` (host): core_ui_layout 1.0.6, hot_reload_plugins 1.0.0, step2a_results 1.0.3, step2b_graph 1.0.0, step2c_replay 1.0.0, step3_series 1.0.0, tolerance_and_clumping 1.1.1, ui_drawer_toggle 1.0.4, version_history (no meta block)
- `sandbox_plugins/`: editor_tools_and_sync, line_numbers_and_history, modal_toggle_fix, plugin_name_field, sandbox_override_and_cleanup, smart_bracket_scanner, static_code_lines, unified_sandbox_ui
- `tests/`: `python3 -m unittest discover -s tests -v` (26 checks; Node and Playwright optional - those tests skip if absent)

## Plugin contract
See README "Writing a plugin". Host API additions in 0.1.0: `addToolbarButton`/`addCompletionAction` replace an existing button with the same label; `onSweepComplete(fn, key)` replaces a hook with the same key (default key = function source). Sandbox rule: never write the literal `window.FDIP` in a sandbox upgrade.

## Migration notes for an existing working folder
- Delete `sandbox_plugins/Line_Numbers_and_History.js` (case-duplicate) and replace `line_numbers_and_history.js` with the repaired one.
- Delete `smart_bracket_scanner_js_ignores_strings_comments_regexes.js`; it is now `smart_bracket_scanner.js`.
- Copy `static_code_lines.js` into `sandbox_plugins/` (it was missing from your folder).
- Add `core_ui_layout.js` to the next bundle (it was not in V1.08).
- Generated builds (`fdip_standalone.py`, `fdip_host_V1*.py`, ...) are git-ignored; attach them to GitHub Releases.

## Known issues (priority order)
1. Canvases render circles as ovals when the viewport card is not square (roadmap 1.1, **next**).
2. Replay and results only draw circular containers; hexagon / square / custom outlines are missing (1.2).
3. Replay uses un-snapped/raw coordinates and zooms to the exaggerated R_theo ring (1.1, 1.3).
4. `core_ui_layout` finds toolbar buttons by label text; fragile (1.4). It and `ui_drawer_toggle` overlap in purpose.
5. R_theo offset too large at small N (2.2).
6. Inward clumping slides straight toward the centre only (2.7).
7. MutationObservers in step2b/2c/3 are never disconnected on hot reload (harmless but leaky).

## Licensing
Code is AGPL-3.0-or-later (changed from MIT in 0.2.2; 0.1.0 - 0.2.1 remain available under MIT). Every source file carries an SPDX header and a test enforces it. The maintainer keeps the official `LICENSE` file; release zips do not contain one. Open policy items: plugin license rule, DCO vs CLA, name policy (roadmap section "Licensing & policy").

## Next up
Roadmap Tier 1: 1.1 + 1.2 (undistorted canvases and container-aware rendering), then 1.5 (screenshots), then Solve Mode phases A and B (roadmap 2.1).
