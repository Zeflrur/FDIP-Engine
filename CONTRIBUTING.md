# Contributing

Thanks for helping. The project is licensed under the **GNU AGPL v3.0 or later**; by submitting a contribution you confirm you have the right to submit it and agree that it is licensed under the same terms.

## Ground rules
- Add the standard header to new source files: `# Copyright (c) <year> <you>` and `SPDX-License-Identifier: AGPL-3.0-or-later` (`//` in JavaScript). The tests check this.
- **Zero dependencies.** Python standard library and plain browser JavaScript only.
- **One feature per plugin**, following the skeleton in the README. Test it in the Lite Sandbox first.
- Run `python3 -m unittest discover -s tests -t "." -v` before opening a pull request. (Node.js is optional; checks that need it are skipped without it.)
- Keep filenames lowercase with underscores; never two files that differ only by case.
- Version-bump a plugin's `meta.version` when you change it, and add a line to `CHANGELOG.md`.

## Commit conventions
Short imperative subject, then why. When an AI tool helped write the change, say so with a trailer:

```
Fix hot-reload duplicating toolbar buttons

addToolbarButton now replaces a button with the same label.

Assisted-by: Claude (Anthropic)
```

(`Assisted-by:` credits a tool without presenting it as a co-author or owner.)

## Regenerating the README images
Developer-only (FDIP itself stays zero-dependency): `pip install playwright pillow`, `python3 -m playwright install chromium`, then `python3 tools/make_screenshots.py`. Commit the updated `docs/images/` when the interface changes noticeably.
