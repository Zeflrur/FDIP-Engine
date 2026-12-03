# FDIP Engine - Handoff (v0.3.1, contracts approved 2026-12-01)

Maintainer: Zeflrur. Code: AGPL-3.0-or-later (maintainer keeps `LICENSE`; release zips omit it - never overwrite it). Assistance credited: Gemini (Google AI, ref FDIP-SANDBOX-PIPELINE-TAU), Claude (Anthropic). Plan of record: `ROADMAP.md`. Frozen schemas and contracts: `docs/KERNEL_CONTRACTS.md` (K1.8). Reasoning/ideas: `IDEAS.md`.

## Commands
- **Tests:** `python3 -m unittest discover -s tests -t "." -v` (47 tests; browser tests skip without `playwright`+Chromium, JS checks skip without `node`)
- Run: `python3 fdip_launcher.py` (or `fdip_host.py [port]`, `fdip_sandbox.py`); build: `python3 bundle_fdip.py [--root DIR]`; README images: `python3 tools/make_screenshots.py` (needs playwright + pillow)
- Commit trailer: `Assisted-by: Claude (Anthropic)`. Generated builds are git-ignored (attach to Releases).

## Status
- **Code:** unchanged at 0.3.1. Done: 1.1 round canvases, 1.2 container outlines (0.3.0); 1.5 README images + replay GIF, 1.6 About dialog (0.3.1). Open: 1.3 replay from solved coordinates; **1.4 UI cleanup (NOT done)** (the earlier session request said "1.4 and 1.5"; the work delivered was 1.5 and 1.6).
- **Design (2026-12-01, four sessions, all approved):** N-dimensional kernel contracts, pipeline, solver driver, constraint energy, Blueprint/EffectiveFit/EventLog, scale-out interfaces (BatchExecutor, PackBuffer, compileQUBO), capability-isolated plugin runtime. Written up in `docs/KERNEL_CONTRACTS.md`; merged into `ROADMAP.md` as Phases K1-K6.
- **Approved deltas (integrated 2026-12-01):** D1 brand and build provenance (K4.5; contracts section 10.11) and D2 polyglot server and quantum bridge (K1.9 spec, Phase K6; contracts section 9.4). **Approved 2026-12-03:** `Primitive.tag`, Phases K7 (block builder, atlas, axiom sweep, lessons), K8 (scheduler, streaming), K9 (community exchange), K10 candidates and the v1.0.0 release gate (contracts sections 14 to 18; roadmap triage is a proposal awaiting your edits).
- Plugins: core_ui_layout 1.0.6, hot_reload 1.0.0, step2a/2b/2c 1.1.0, step3 1.0.1, tolerance_and_clumping 1.1.1, ui_drawer_toggle 1.0.4, version_history (no meta). Sandbox upgrades: 8.

## Architecture
Stdlib Python servers (127.0.0.1 only; reject foreign Host/Origin) serve single-page apps: host (`window.FDIP`, plugins in `plugins/`), sandbox (`window.SANDBOX`, mock host API), launcher (starts/stops, bundler, headless sweep). Bundler bakes plugins into single-file builds (`V1.0N`, N = plugin count). Host plugin API: `getLeader/getSessions/getConfig`, `registerFormula`, `addToolbarButton`/`addCompletionAction` (replace by label), `onSweepComplete(fn,key)`, `openPluginModal`, `theoreticalMinRadius`/`theoreticalRadiusFor`, rendering: `getContainerOutline`, `renderLayout`, `fitCanvas`, `watchCanvas`, `layoutPrefs`. The sandbox mock in `fdip_sandbox.py` must mirror every API addition (a test validates each plugin there).

## NEXT: v0.4.0 - shape-blind microkernel (feature pause)
Implement **K1.1 `runPipeline`**, **K1.2 N-D geometry/container/projector contract**, **K1.3 `registerSolverMode`**, **K1.6 `BatchExecutor` (InlineExecutor only)** and **K1.7 `PackBuffer`** in `fdip_host.py`, plus the spec-only K1.8 JSON Schema export and K1.9 bridge conformance vectors, then K1.4-K1.5. Spec: `docs/KERNEL_CONTRACTS.md` (exact shapes) and ROADMAP.md Tier K (scope).

**Version map:** K1 = v0.4.0; K2 + K4.5 stage 1 (unsigned build identity) = v0.4.5; K3 = v0.5.0; K5 = v0.5.5; K4 + K4.5 stage 2 (signing) = v0.6.0; K6 = v0.7.0; K7 = v0.8.0; K8 + K9 = v0.9.0; release gate = v1.0.0 (K10 after 1.0).

### Record these 0.3.1 facts BEFORE writing any K1 code
Tick each box and paste the answer into `docs/KERNEL_CONTRACTS.md` section 13 (or a `tests/fixtures/golden_0_3_1.json`). The design sessions could not verify them from the uploaded files.
- [ ] **1. Attempt enumeration.** What varies between attempts in today's sweep, and how attempts are enumerated and numbered (look at `stepSweep`, `createAttemptSession`).
- [ ] **2. Leader rule.** The leader-promotion rule and every tie-break (`updateLeaderPromotion`, `findTopSeed`).
- [ ] **3. Retry bound.** The retry or step-down limit in `applyInterstitialStepDown`.
- [ ] **4. Overlap epsilon and comparison form.** In `overlapsExisting` and `containsCircle`: squared distance or not, which epsilon, strict or non-strict. Also the exact tangent computation in `snapToTangent`. This is the main risk to the golden check: a 1-ulp difference could flip a tangent-snapped unit and change the leader.
- [ ] **5. Efficiency comparison.** Whether efficiency is compared raw or rounded (`computeSessionEfficiency`, leader selection).
- [ ] **6. Formula storage and seed positions.** How `registerFormula` stores a formula (function, string or pair), which function owns the seed origin (`findTopSeed`), and whether Gen-1 fillers have any formula position at all.

### Also needed before later phases (not blockers for v0.4.0)
- [ ] **7. Formula constants.** Which constants the 0.3.1 formula engine defines (`PI`, `TAU`, `PHI`?) and their exact values. They must match the `fdip-expr@1` and block-IR constants (contracts section 14.3).
- [ ] **8. Headless sweep runtime.** How the launcher's headless sweep runs the host JavaScript today (Node, a headless browser, or something else). K8.2 depends on it.
- [ ] **9. Doc invariants.** What `tests/` (`TestDocs`) asserts about `README.md` and other docs, so README edits do not break CI. Run the tests after applying the new README.
- [ ] **10. Repo facts.** The repository URL (`Zeflrur/PlayCED`) for `FDIP_SOURCE_URL`, the README clone line and `MANIFEST.build.source`; whether `SECURITY.md`, `CHANGELOG.md` and `IDEAS.md` exist as the docs assume.

### Decisions still needed from you
- Approve or edit the v1.0.0 triage (Required / Beta-allowed / After 1.0) in the roadmap.
- LAN classroom sync and remote streaming listen beyond `127.0.0.1`, an exception to the loopback-only rule: decide whether to allow it at all (contracts sections 15.2 and 16.4).
- From 1.0, include `LICENSE` and `TRADEMARK.md` in the signed `MANIFEST` (proposed change to the D1 decision).
- Write `TRADEMARK.md` (ROADMAP L.3), ideally with a lawyer, and confirm L.1 and L.2.

### Golden record (capture from 0.3.1, before refactoring)
- Default sweep: circle, R=160, r0=16, N=40, defaults: leader **Attempt #2**, eta **69.53%**.
- Also record, for that run: the final unit list, per-attempt efficiencies, and the **per-pair accept/reject decisions** (not just the final eta).
- Add 2-3 more golden runs (different container, custom formula, different tolerance) so a regression cannot hide in one configuration.

### Suggested implementation order
1. Golden record + the six facts above.
2. `default_circle_geometry` as a bit-for-bit port of the 0.3.1 predicates, with the per-pair golden test (K1.2 default).
3. `runPipeline` with the Manual driver (K1.1, K1.3); confirm the default sweep reproduces the golden numbers.
4. `Patch`, Overlay transactions, `onReject` ladder; then `InlineExecutor` (K1.6) and `pack`/`unpack` (K1.7).
5. `tests/test_kernel_contract.py` with alien plugins: a non-circular 2D geometry, a **1D** interval geometry, a **3D** ball-in-box geometry, a custom stop rule, and a patch-returning Adjust stage, using the public API only.
6. Run **spike K4.1-S0** in parallel (blob Worker inside a sandboxed `srcdoc` iframe: CSP inheritance, `eval` and `fetch` blocked, port transfer, termination, on Chromium, Firefox, `file://` builds and the Steam Deck browser). It can reshape K4.

### Acceptance
- A default sweep gives the same leader and efficiency as 0.3.1 (golden above), and the same per-pair decisions.
- `InlineExecutor` output equals a direct run (same recipe and result hashes). A `pack`/`unpack` round trip changes nothing.
- All 47 existing tests stay green. The sandbox mock mirrors every new API. A test enforces `VERSION` agreement across the three servers + `CHANGELOG.md`.

### Rules
Additive, versioned API; plugins return patches and never mutate live state; do not deep-freeze thousands of units per hook (freeze once at Finalize); bump `VERSION` in all three servers + `CHANGELOG.md` together. Hashes are byte-exact only within one engine build.

## Where the circle/loop assumptions live (host functions)
`stepSweep` (fixed-N placement loop), `snapToTangent`, `overlapsExisting`, `containsCircle`, `applyInterstitialStepDown`, `findTopSeed`, `computeEnclosingRadius`, `computeSessionEfficiency`, `createAttemptSession`, `updateLeaderPromotion`, `evalCustomFormula`. Clumping is the `onSweepComplete` plugin `tolerance_and_clumping`. See `docs/KERNEL_CONTRACTS.md` section 11 for where each one goes.

## Known issues
1. Replay readout labels measured positions with the seed formula text (1.3 / K2.2). 2. `core_ui_layout` finds buttons by label text and overlaps `ui_drawer_toggle` (1.4; K4.0 slots with explicit `group` remove label matching). 3. R_theo offset +0.5 is too large at small N (2.2). 4. Clumping only slides straight inward. 5. MutationObservers in step2b/2c/3 are never disconnected on hot reload (K3.2 guards this).

## Decisions to keep
- Zero-dependency runtime (dev tools may use playwright/pillow); no telemetry; the community hub lists only verified, hash-pinned plugins and opens only after Phase K4.
- Hashes are byte-exact per engine build only; cross-engine trust comes from recompute within epsilon.
- Untrusted code never falls back to in-page execution (fail closed).
- Remote executors need per-use consent and are never part of any telemetry. Bridge endpoints come only from the user's local `bridge.json`, never from the hub.
- **Marks:** *PlayCED* and *FDIP Engine* are both reserved project marks, and the "Verified" family of badges is reserved to the official catalog. Descriptive attribution is permitted: forks `[Fork Name] — based on FDIP Engine`, plugins `for PlayCED` or `FDIP-compatible`. The legal wording goes in `TRADEMARK.md` (L.3). Provenance is derived by the host from signed hashes, never claimed by plugins or blueprints.
- Open licensing items (plugin license rule L.1, DCO vs CLA L.2, name policy L.3, source-offer L.4) are in ROADMAP "Licensing & policy".

## Files to place in the repo
`ROADMAP.md` (repo root, replaces the old one), `docs/KERNEL_CONTRACTS.md` (new), `HANDOFF_PASSOFF.md` (replaces the old one). `ROADMAP_ADDITIONS.md` was only a merge pack and can be deleted once the merged `ROADMAP.md` is in place. D1 and D2 are now folded in, so these three files are final for this design series. `TRADEMARK.md` (L.3) is still to be written by you.
