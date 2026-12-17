# Changelog

## [Unreleased]

### Changed

- Input requires an explicit session target and an agent-desktop window confirmation.
- Doctor reports observation, input, and device-verification readiness separately.
- A tap re-reads the screen and samples focus immediately before and during the one down/up pair.

### Added

- Local `quietphone` CLI for status, doctor, find, verify, wait, tap, and focus sampling.
- `quietphone session confirm` and `tests/fixtures/synthetic_qa.html`.
- Refusal codes for missing mirrors, ambiguous targets, human activity, sensitive screens, and unknown delivery.
- Window-local tap backend with no foreground fallback.
- Portable agent skill and a dry-run installer.
- Unit tests that do not post desktop input.

Not hardware-verified. Not published.
