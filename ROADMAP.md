# Roadmap

## v0.1.0 alpha, in this tree

Implemented locally: CLI, structured results, unique-window selection, OCR matching, strict human-idle and focus checks, an experimental parallel mode, one background tap, doctor, and a dry-run skill install.

Not done: real-device effect verification, a hardware-verified parallel tap, permission grant for the project Python, publication.

## Later

- Local stdio MCP, only if it keeps the same refusal rules and does not open a port.
- More background-safe gestures after each one is measured without a foreground fallback.
- More OCR languages.
- Per-device checks that do not infer a model from window size.
- Compatibility runs on more than one macOS version.
- Homebrew, only after a formula is actually tested.

Do not add those by weakening the v0.1 checks.
