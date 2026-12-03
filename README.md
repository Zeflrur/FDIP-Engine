# PlayCED - An FDIP Engine

**A zero-dependency, offline-first N-dimensional spatial packing, geometric optimization, and visual math-building engine.**

**Runs on:** Linux / SteamOS · Windows · macOS (Python 3.8+ and a modern browser)

PlayCED launches straight into its flagship default preset, **2D circle packing**. Underneath it, a shape-blind kernel is being built in the open (see [Where it is going](#where-it-is-going)) so the same engine can pack in any dimension, nest real-world parts, build new geometries from visual blocks and scale out to other machines. Those parts are **planned, not yet available**; the sections below separate what works today from what is coming.



Pick a growth formula `r(n)`, `θ(n)`, sweep an offset across many viewports at once, and watch the layouts compete on packing efficiency (η) against the 90.69 % ideal. Everything runs from the Python 3 standard library plus an HTML5 canvas in your browser: no pip, no npm, no build step. It is designed to run on a Steam Deck / SteamOS as well as ordinary desktops.

> **Status: pre-release (v0.3.1).** It works and is being actively developed, but some behaviour is still being corrected. See [Known issues](#known-issues) and [ROADMAP.md](ROADMAP.md). Feedback and issues are welcome.

**Author & Maintainer:** Zeflrur
**License:** GNU AGPL v3.0 or later, see [LICENSE](LICENSE); project names and Verified badges are governed by TRADEMARK.md.

## Features

- **Multi-viewport sweeps:** sequential or concurrent, with live leader promotion (green border) and overtake tracking (red border).
- **Formula engine:** editable `r(n)` / `θ(n)` expressions with presets and built-in constants (`PI`, `TAU` = 2π, `PHI`); top-anchored tangent snapping or raw formula coordinates; bounded or unbounded mode; PNG/JPG silhouette tracing; Gen-1 interstitial step-down placement; hardware throttling presets.
- **Results & analysis:** enlarged winner geometry, efficiency vs. ideal/median chart, slow-motion formula replay, blueprint storage/export and a head-to-head series benchmark.
- **Signed tolerance & clumping:** overlap / tangent / clearance control plus an inward compaction pass.
- **Plugin system:** drop a `.js` file in `./plugins/` (or hot-reload it) to add toolbars, formulas and analyses without touching the core.
- **Lite Sandbox:** a test bench that validates a plugin against synthetic data before you promote it.
- **Bundler:** bakes plugins into a single-file standalone build.
- **Control Center launcher:** one window to start the host, sandbox, safe mode, the bundler and a headless sweep, with no terminal needed.

## Where it is going

The roadmap and frozen design contracts are public: see [ROADMAP.md](ROADMAP.md) and `docs/KERNEL_CONTRACTS.md`. **None of the following is implemented yet** (the current release is v0.3.1); it is design-approved work, in this order:

- **N-dimensional kernel (v0.4.0):** any dimension from 1 to 32 through pluggable geometries and containers (including keep-out holes), with Fill and Fit solver modes. 2D circle packing stays the instant-launch default.
- **Showcase presets:** laser scrap nesting, anisotropic turbine-wake arrays, 3D sintering slices, 4D space-time corridors and N-dimensional codebooks.
- **Reproducible results:** a hashed, verifiable Blueprint with an event log.
- **Safer plugins and builds:** an isolated plugin runtime, signed reproducible builds and a verified plugin hub.
- **Visual block builder and math atlas:** snap rules together to define new geometries and algebras (split-complex numbers, Cayley-Dickson algebras, fibre bundles, fractional dimensions).
- **Classroom lessons:** offline lesson files with automatic checking, kept separate from the community exchange.
- **Scale-out:** a bridge protocol (`fdip-bridge@1`) for native-language servers and quantum or annealer back ends, a multi-machine scheduler, and a thin-client viewer for Steam Deck and phones.
- **Community exchange:** signed static indexes for sharing discoveries, with safe view-only import.

## Screenshots

![Two viewports racing in a multi-viewport sweep; the leader is outlined in green](docs/images/host-sweep.png)

| Circle container | Hexagon container |
|---|---|
| ![Results and analysis for a circular container](docs/images/results-circle.png) | ![Results and analysis for a hexagonal container](docs/images/results-hexagon.png) |

![Slow-motion replay placing units one by one inside a hexagon]<p align="center">
  <img src="docs/images/replay.gif" alt="Slow-motion replay placing units one by one inside a hexagon">
</p>


| Control Center | Plugin Sandbox |
|---|---|
| ![The Control Center launcher](docs/images/launcher.png) | ![The Lite Sandbox validating a plugin](docs/images/sandbox.png) |

*Images are generated from the running apps by `tools/make_screenshots.py`.*

## Quick start

Requires **Python 3.8+**. Nothing to install.

```bash
git clone <this repository>
cd <folder>
python3 fdip_launcher.py        # opens the Control Center in your browser
```

or start a component directly:

```bash
python3 fdip_host.py            # simulator on http://127.0.0.1:8765  (optional: pass a port)
python3 fdip_sandbox.py         # plugin test bench on a free port
python3 bundle_fdip.py          # build single-file standalone releases
python3 install_launcher.py     # create a desktop / app-menu shortcut (Linux/SteamOS, Windows, macOS)
```

`FDIP_SAFE_MODE=1 python3 fdip_host.py` starts the core simulator with all plugins disabled, which is useful if a plugin ever breaks the UI.

## Project layout

| Path | Purpose |
|---|---|
| `fdip_host.py` | Simulator + plugin host |
| `fdip_sandbox.py` | Plugin validation sandbox |
| `fdip_launcher.py`, `install_launcher.py` | Control Center and desktop shortcut installer |
| `bundle_fdip.py` | Builds `fdip_standalone.py` / `fdip_host_V1.0N.py` (N = number of bundled plugins) and the sandbox equivalents |
| `plugins/` | Host plugins (see the skeleton below) |
| `sandbox_plugins/` | Upgrades for the sandbox itself |
| `tests/` | `python3 -m unittest discover -s tests -t "." -v` |
| `tools/` | Developer tools (regenerate the README images) |
| `docs/images/` | README screenshots and the replay animation |
| `ROADMAP.md`, `docs/KERNEL_CONTRACTS.md` | Plan of record and the frozen design contracts for the upcoming kernel |

## Writing a plugin

```javascript
// @visualTitle: Example Feature
// Plugin: example_feature.js - short description
(function(FDIP) {
  const MODULE = {
    meta: { name: "example_feature", version: "1.0.0", requires: ["getLeader", "openPluginModal", "addCompletionAction"] },
    validate(api) {
      const missing = this.meta.requires.filter(fn => typeof api[fn] !== "function");
      return { ok: missing.length === 0, missing };
    },
    dryRun(mock) {
      const w = mock.getLeader();
      return (w && w.units && w.units.length) ? { ok: true } : { ok: false, reason: "No leader units" };
    },
    mount(api) {
      api.addCompletionAction("Run My Feature", () => {
        const w = api.getLeader();
        api.openPluginModal(`<h3>Winner</h3><p>η = ${(w.eta * 100).toFixed(2)}%</p>
          <button onclick="FDIP.closePluginModal()">Close</button>`);
      });
    }
  };
  const api = FDIP || window.FDIP;
  if (!api) return;
  if (api.registerSkeleton) api.registerSkeleton(MODULE);
  else if (MODULE.validate(api).ok) MODULE.mount(api);
})(typeof FDIP !== "undefined" ? FDIP : window.FDIP);
```

Host API highlights: `getLeader`, `getSessions`, `getConfig`, `registerFormula`, `addToolbarButton`, `addCompletionAction`, `onSweepComplete`, `openPluginModal` / `closePluginModal`, `theoreticalMinRadius` / `theoreticalRadiusFor`, and the shared drawing helpers `getContainerOutline`, `renderLayout`, `fitCanvas`, `watchCanvas` (draw through these and your plugin automatically handles every container shape, resizing and high-DPI screens). Re-registering a toolbar button with the same label replaces it, and `onSweepComplete(fn, key)` replaces a hook with the same key, so hot reloads never duplicate things.

Paste your plugin into the Sandbox to validate it, then use **Push to FDIP Host**. Never write the literal string `window.FDIP` inside a *sandbox* upgrade (split it as `"window." + "FDIP"`), or the router will treat it as a host plugin.

## Security notes

- The servers listen on `127.0.0.1` only and reject requests whose `Host` or `Origin` isn't local, so other websites open in your browser cannot install plugins or start processes.
- **Plugins are JavaScript that runs inside the app page with full access to it.** The sandbox is a *validation bench*, not a security boundary. Only install plugins you trust or have read. An isolated plugin runtime is planned (see the roadmap).
- See [SECURITY.md](SECURITY.md) for how to report problems.

## About dialog and source code

Every FDIP page has an **About** link (license notice, no-warranty statement, link to the source code, credits, and a *Copy version info* button that copies only versions, browser and plugin names). If you run a modified copy for other people, the AGPL asks you to offer them your source: point the dialog at it with `FDIP_SOURCE_URL=https://example.org/your-fork python3 fdip_host.py`.

## Known issues

- The slow-motion replay labels measured positions with the formula text; after clumping the two can differ slightly (roadmap 1.3).
- The R_theo reference is still a rough estimate, looser than best-known packings at small N (roadmap 2.2).
- Inward clumping slides units straight toward the centre only, so it will not rearrange a layout sideways to squeeze out more space.

## License

FDIP Engine is free software under the **GNU Affero General Public License v3.0 or later (AGPL-3.0-or-later)**. In plain terms (this is a summary, not legal advice; the LICENSE file is what counts):

- You may use, study, modify and share it, including commercially.
- If you distribute it, or offer a modified version to users over a network, you must make the corresponding source code available to them under the same license. It cannot be turned into closed-source software.
- Copyright notices and attribution must be kept.

Plugins: how the AGPL applies to separately written plugins that are loaded into the app is a question this project is still settling; see the plugin policy item in [ROADMAP.md](ROADMAP.md). Until then, plugins listed by this project must be released under an open-source license compatible with the AGPL.

Versions released before 0.2.2 (0.1.0 - 0.2.1) were published under the MIT License; copies obtained under that license remain available under it. Version 0.2.2 and later are AGPL-3.0-or-later.

**Names and badges.** *PlayCED* and *FDIP Engine* are project marks, and the "Verified" badges are reserved to official builds and the official plugin catalog. The AGPL covers the code, not the names. Descriptive attribution is welcome: a fork may call itself "*Your Name* — based on FDIP Engine", and a plugin may say "for PlayCED" or "FDIP-compatible". The full policy will live in TRADEMARK.md (not written yet); this is a summary, not legal advice.

## Acknowledgments & authorship

Core geometric framework (FDIP / τ = 2π), system architecture, and feature specifications designed by **Zeflrur**. Code scaffolding and iterative modular implementation assisted by **Gemini (Google AI)** (Session Ref. FDIP-SANDBOX-PIPELINE-TAU) and **Claude (Anthropic)**. Roadmap and feature brainstorming ([IDEAS.md](IDEAS.md), marked with a star in the roadmap) by **Claude (Anthropic)**. These AI systems were used as development tools; they are credited here for transparency and are not authors, owners or licensors of this project.
