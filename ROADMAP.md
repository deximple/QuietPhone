# Roadmap

## v0.1.0, first public alpha

In this release: the command line, structured results, one-window selection, on-device OCR, strict and experimental parallel modes, one background tap on a whole text label, `doctor`, and a dry-run skill installer.

Checked on a real iPhone: strict and parallel taps, a parallel tap while a person worked, and yielding to a pointer on the phone window. See `docs/verification.md`.

## Next

- Measure longer runs of taps on a phone, and strict mode with the current tap sequence.
- Runs on more than one macOS version and more than one iPhone.

## Later

- Local stdio MCP, only if it keeps the same refusal rules and does not open a port.
- More background-safe gestures, each one measured first, with no foreground fallback.
- More OCR languages.
- Homebrew and PyPI, only after each install path is actually tested.

None of these will be added by weakening the checks in this release.
