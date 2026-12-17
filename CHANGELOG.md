# Changelog

## [Unreleased]

### Changed

- Input requires an explicit session target and an agent-desktop window confirmation.
- Doctor reports observation, input, and device-verification readiness separately.
- A tap re-reads the screen and samples focus immediately before and during the one down/up pair.
- A tap uses the same input dependencies as `doctor` `input_ready`.
- The focus guard checks again after its last wait, before mouse-down.
- Session approval expires and drops on a window change, process restart, or mirror generation change.
- The hardware check requires the synthetic page, one submitted tap, and a verified label change.
- A fixture tap requires the marker, exact run id, `Settings`, and `taps 0` in one reading, and again immediately before the post.

### Added

- `quietphone session status` and `quietphone session clear`.
- `scripts/prepare_synthetic_qa.py` for a local fixture file with a run id.
- Local `quietphone` CLI for status, doctor, find, verify, wait, tap, and focus sampling.
- `quietphone session confirm` and `tests/fixtures/synthetic_qa.html`.
- Refusal codes for missing mirrors, ambiguous targets, human activity, sensitive screens, and unknown delivery.
- Window-local tap backend with no foreground fallback.
- Portable agent skill and a dry-run installer.
- Unit tests that do not post desktop input.

Not hardware-verified. Not published.
