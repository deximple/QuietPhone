# Roadmap

## v0.2.0, parallel by default

`find`, `tap`, `verify`, and `wait` continue while you work in other Mac apps. `--mode strict` keeps the Mac-wide idle check. Both modes still require a verified target for taps and yield to the person using the mirror. The opt-in hardware test also defaults to parallel.

## v0.1.0, first public alpha

The first alpha introduced the command line, structured results, one-window selection, on-device OCR, strict and parallel modes, one background tap on a whole text label, `doctor`, and a dry-run skill installer.

The [v0.1 hardware records](docs/verification.md) cover ten parallel taps in a row, strict taps, strict refusals while a person worked, and yielding to a pointer on the phone window.

## Next

- Try real apps on a phone, starting with harmless screens.
- Runs on more than one macOS version and more than one iPhone.

## Later

- Local stdio MCP, only if it keeps the same refusal rules and does not open a port.
- More background-safe gestures, each one measured first, with no foreground fallback.
- More OCR languages.
- Homebrew and PyPI, only after each install path is actually tested.

None of these will be added by weakening the checks in this release.
