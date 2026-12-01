# FDIP Engine - Handoff (v0.3.1)

Maintainer: Zeflrur. Code: AGPL-3.0-or-later (maintainer keeps `LICENSE`; release zips omit it - never overwrite it). Assistance credited: Gemini (Google AI, ref FDIP-SANDBOX-PIPELINE-TAU), Claude (Anthropic). Plan of record: `ROADMAP.md` (kernel plan merged in; delete any separate `KERNEL_ROADMAP.md`). Reasoning/ideas: `IDEAS.md`.

## Commands
- **Tests:** `python3 -m unittest discover -s tests -t "." -v` (47 tests; browser tests skip without `playwright`+Chromium, JS checks skip without `node`)
- Run: `python3 fdip_launcher.py` (or `fdip_host.py [port]`, `fdip_sandbox.py`); build: `python3 bundle_fdip.py [--root DIR]`; README images: `python3 tools/make_screenshots.py` (needs playwright + pillow)
- Commit trailer: `Assisted-by: Claude (Anthropic)`. Generated builds are git-ignored (attach to Releases).

## Status
- **Done:** 1.1 round canvases, 1.2 container outlines (0.3.0); **1.5** README images + replay GIF, **1.6** About dialog (0.3.1).
- **Open:** 1.3 replay from solved coordinates; **1.4 UI cleanup (NOT done)**. The session request said "1.4 and 1.5"; the work actually delivered was 1.5 and 1.6.
- Plugins: core_ui_layout 1.0.6, hot_reload 1.0.0, step2a/2b/2c 1.1.0, step3 1.0.1, tolerance_and_clumping 1.1.1, ui_drawer_toggle 1.0.4, version_history (no meta). Sandbox upgrades: 8.

## Architecture
Stdlib Python servers (127.0.0.1 only; reject foreign Host/Origin) serve single-page apps: host (`window.FDIP`, plugins in `plugins/`), sandbox (`window.SANDBOX`, mock host API), launcher (starts/stops, bundler, headless sweep). Bundler bakes plugins into single-file builds (`V1.0N`, N = plugin count). Host plugin API: `getLeader/getSessions/getConfig`, `registerFormula`, `addToolbarButton`/`addCompletionAction` (replace by label), `onSweepComplete(fn,key)`, `openPluginModal`, `theoreticalMinRadius`/`theoreticalRadiusFor`, rendering: `getContainerOutline`, `renderLayout`, `fitCanvas`, `watchCanvas`, `layoutPrefs`. The sandbox mock in `fdip_sandbox.py` must mirror every API addition (a test validates each plugin there).

## NEXT: v0.4.0 - shape-blind microkernel (feature pause)
Implement **K1.1 `runPipeline`**, **K1.2 `registerGeometry`**, **K1.3 `registerSolverMode`** in `fdip_host.py` (spec: ROADMAP.md Tier K), then K1.4-K1.5 if time.
- **Where the circle/loop assumptions live (host functions):** `stepSweep` (fixed-N placement loop), `snapToTangent`, `overlapsExisting`, `containsCircle`, `applyInterstitialStepDown`, `findTopSeed`, `computeEnclosingRadius`, `computeSessionEfficiency`, `createAttemptSession`, `updateLeaderPromotion`, `evalCustomFormula`. Clumping is the `onSweepComplete` plugin `tolerance_and_clumping`.
- **Acceptance:** create `tests/test_kernel_contract.py` (does not exist yet) with "alien" plugins (non-circular geometry, custom stop rule, patch-returning Adjust stage) using the public API only. A default sweep must give the **same leader and efficiency as 0.3.1**: record golden numbers first (circle, R=160, r0=16, N=40, defaults gave leader Attempt #2, eta 69.53%). All 47 existing tests stay green; update the sandbox mock for any new API.
- **Rules:** additive, versioned API; plugins return patches and never mutate live state; do not deep-freeze thousands of units per hook (freeze once at Finalize); bump `VERSION` in all three servers + `CHANGELOG.md` together (a test enforces agreement).

## Known issues
1. Replay readout labels measured positions with the seed formula text (1.3 / K2.2). 2. `core_ui_layout` finds buttons by label text and overlaps `ui_drawer_toggle` (1.4). 3. R_theo offset +0.5 is too large at small N (2.2). 4. Clumping only slides straight inward. 5. MutationObservers in step2b/2c/3 are never disconnected on hot reload.

## Decisions to keep
Zero-dependency runtime (dev tools may use playwright/pillow); no telemetry; the community hub lists only verified, hash-pinned plugins and opens only after Phase K4; open licensing items (plugin license rule, DCO vs CLA, name policy) are in ROADMAP "Licensing & policy".
