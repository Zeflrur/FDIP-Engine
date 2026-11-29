# Changelog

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
