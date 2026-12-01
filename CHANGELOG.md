# Changelog

## 0.3.1 - 2026-11-30

### Added
- **About dialog (roadmap 1.6)** in the host, the sandbox and the launcher: license notice, no-warranty statement, link to the source code and issue tracker, credits, and a *Copy version info* button (versions, browser and plugin names only; nothing is sent anywhere). Closes with Escape. `FDIP_SOURCE_URL` points the links at a fork's own repository.
- **README screenshots and replay animation (roadmap 1.5)** in `docs/images/` (880 KB total), generated from the real running apps by `tools/make_screenshots.py` (developer tool; needs `playwright` and `pillow`, the apps themselves stay zero-dependency).
- `tests/__init__.py`, so `python3 -m unittest discover -s tests -t "." -v` works.
- Tests (now 47): About dialog in all three apps, fork source URL, README image references and size budget, local Markdown links, and "code version equals newest changelog entry".

### Fixed
- **With several viewports, the first viewport(s) could be drawn stretched.** A card is first sized while it is the only card in the grid and shrinks when the next one arrives, but nothing redrew it. Viewports are now sized and drawn in a second pass after all cards exist, and any change to a canvas's on-screen size redraws it. A test fails without the fix.

## 0.3.0 - 2026-11-30

Rendering foundation (roadmap 1.1 + 1.2). Verified by measuring real pixels in a headless browser.

### Fixed
- **Circles were drawn as ovals.** Each viewport canvas had a fixed 340x240 pixel buffer that CSS stretched to the card width (about 2.6x too wide at 1280x800). The buffer now matches the on-screen size, so circles, squares and hexagons keep their true proportions (measured: circle 1.00, square 1.00, hexagon 1.153 vs. the true 1.155) at any window size. Output is also sharp on high-DPI screens.
- **R_theo was wildly overestimated** (668 vs. an achieved radius of 160 in one run) because the formula was fed every unit, including the thousands of tiny Gen-1 interstitial fillers, as if each were full-size. It now uses the area-equivalent number of full-size units (same run: 145, ratio 1.1x). New `theoreticalRadiusFor(units)`; the dashed R_theo ring, replay and blueprint export all use it.
- **Click-to-draw polygon points landed in the wrong place** whenever the canvas was stretched or the view scale differed from the click maths; clicks now map exactly, and the view no longer jumps while a custom polygon is being clicked out.
- **Square containers had their corners clipped** in the viewports; the view now fits the container's true extent.
- **Results, Replay and the efficiency graph were distorted** inside popups (fixed-size canvases squeezed by CSS); all now size to their box.
- Results no longer wipes the replay frame when the window is resized or the R_theo toggle is used (the replay owns the shared canvas).

### Added
- **Container-aware results and replay.** Hexagon, square and custom containers are drawn with their real outline everywhere. For non-circular containers the circle-only rings and the R_theo metrics are replaced by the container's shape and area.
- **"Show R_theo ring" toggle** (off by default). The view zooms to the container and the achieved layout; the R_theo ring only widens it when switched on.
- Viewport canvases are now square when the card is wide enough (never taller than 60 % of the window).
- **New host API for plugins:** `getContainerOutline()`, `renderLayout(canvas, layout, options)`, `fitCanvas(canvas)`, `watchCanvas(canvas, redraw)`, `theoreticalRadiusFor(units)`, `layoutPrefs`. The Sandbox's mock host provides the same functions.
- Tests (now 38): pixel-measured proportions for every container shape, HiDPI buffer size, the outline API, the R_theo fix, hexagon results + replay, ring toggle, click-to-draw accuracy, and **every host plugin validating inside the Sandbox**.

### Changed
- Plugin versions: step2a_results 1.1.0, step2b_graph 1.1.0, step2c_replay 1.1.0, step3_series 1.0.1.

## 0.2.2 - 2026-11-29

### Changed
- **License: MIT -> GNU AGPL v3.0 or later.** All source headers now read `SPDX-License-Identifier: AGPL-3.0-or-later`; README and CONTRIBUTING updated; tests check every source file. Releases 0.1.0 - 0.2.1 were published under MIT and remain available under it to those who received them.
- The `LICENSE` file is not shipped inside the release zip; use the official AGPL-3.0 text from gnu.org.
- Bundler: a license line is never used as a plugin's one-line summary.

### Docs
- `ROADMAP.md` rewritten: Claude's brainstormed ideas merged in (marked with a star), a **trusted community platform** designed around verified-only plugins (hash-pinned reviews, review in a throwaway virtual environment, previews, badges, revocation), licensing and plugin-policy items.

## 0.2.1 - 2026-11-29

### Fixed
- The sidebar edge tab (`core_ui_layout` 1.0.6) was drawn on top of open popups such as Results & Analysis. It now sits behind them. A browser regression test confirms it fails without the fix.

### Docs
- `ROADMAP.md` rewritten from tester feedback: new rendering foundation (square canvases and container-aware replay) and a phased **Solve Mode** ("fill this container" / "fit these units") feature.

## 0.2.0 - 2026-11-29

First release tested end-to-end in a real (headless Chromium) browser at Steam Deck size (1280x800).

### Added (roadmap Tier 1.2)
- **`tolerance_and_clumping` 1.1.1: overlap-free clumping.** A rigid Gauss-Seidel projection first makes the layout valid for the chosen tolerance, then every unit slides inward toward the seed (or centroid) and stops the instant it would touch a neighbour, so a valid layout can never become invalid. The result is verified; if it cannot be made valid the original layout is restored and the reason is recorded in `session.compaction`. Works on jammed layouts with thousands of mixed-size Gen-1 units (27-72 ms per session in a real sweep) and uses a grid so large N stays fast. New **Pin seed anchor** option.
- Version number printed at startup by every server (and shown in the Control Center) so you can tell exactly which files are running.
- Browser regression tests (run automatically when `playwright` + Chromium are installed, skipped otherwise).

### Fixed
- **Control Center buttons crashed** (`focusOrOpenTab is not defined`): the helper was never written, and a stale second set of launch handlers overwrote the dropdown-aware ones. Added the helper; stale handlers removed; launching again after a Stop now reloads the tab.
- **Launcher is silent when a server cannot start** (e.g. port 8765 already in use): the host now falls back to a free port, and the launcher reports startup failures with the server's last output.
- **"Results & Analysis" menu grew every time it was opened** (its own buttons were re-collected as plugin buttons). Same fix for "System & Settings"; menus now list each button once.
- **The floating "Hide Controls" button covered "Start Sweep"** on 1280x800. It is now a slim tab on the sidebar's edge.
- **Hide Controls / `H` hid the wrong panel** (the top bar) because the sidebar was guessed from the page layout. Both plugins now use the real `#sidebar` element.
- **Sandbox was missing "Force Sandbox Override" and "Manage Loose Plugins"**: that upgrade loaded before the buttons it needs existed and silently gave up. It now waits for them.
- **Collapsible sections** (`ui_drawer_toggle` 1.0.4) now number only top-level sections, so the first three stay open on short screens.

### Changed
- Plugin versions: core_ui_layout 1.0.5, tolerance_and_clumping 1.1.1, ui_drawer_toggle 1.0.4.

## 0.1.0 - 2026-11-28 (first public release)

First public commit of the FDIP Engine: host, sandbox, bundler, launcher, 9 host plugins and 8 sandbox upgrades (previously developed privately; bundle milestones V1.06-V1.08).

### Fixed in preparation for release
- **Launcher security:** `/api/start` could be told to run any script path, and the headless sweep `eval`'d request text. Scripts are now restricted to `fdip_host*.py` / `fdip_sandbox*.py` in the project folder, and expressions go through an AST whitelist with size limits.
- **All three servers** now reject requests whose `Host`/`Origin` is not local, require `application/json` for writes, cap request bodies at 2 MB, return proper 403/404 responses and sanitise plugin names.
- **Launcher status crash:** `sandbox_builds` was used before assignment, so the Control Center status call failed.
- **Headless sweep never returned a result** (function ended without `return`); it now returns `top5` and `winner`.
- **Safe mode did nothing:** `FDIP_SAFE_MODE` is now honoured by the host (no plugins served, no bundled plugins run, visible banner).
- **"Sync New Plugins" / Auto-Sync failed** because `/api/plugins?t=...` (with a query string) was not recognised.
- **Corrupted `line_numbers_and_history.js`** (another file had been pasted into the middle of a string) repaired; case-duplicate `Line_Numbers_and_History.js` removed; `static_code_lines.js` recovered from the project log; `smart_bracket_scanner...js` renamed `smart_bracket_scanner.js`.
- **Hotkey conflict:** `ui_drawer_toggle` (1.0.2) no longer handles `H` when `core_ui_layout` is loaded (both toggling cancelled each other out).
- **Hot reload no longer duplicates** toolbar buttons, completion actions or sweep hooks.
- **Bundler:** `--root` option; skips tombstones, case-duplicates, `@failedAutoDetect` files and (when Node is present) files with syntax errors; no longer rewrites every `V1.x` string in the source; HTML-escapes the manifest modal.

### Added
- `LICENSE` (MIT), `README.md`, `CONTRIBUTING.md`, `SECURITY.md`, `ROADMAP.md`, `HANDOFF_PASSOFF.md`.
- `tests/` with 23 checks, including an expected-failure test that reproduces the zero-tolerance clumping overlap bug.

### Known issues
See README.
