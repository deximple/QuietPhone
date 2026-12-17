# Verification

Status words used here: planned, implemented, locally tested, hardware verified, release ready, published.

| Claim | Status |
| --- | --- |
| CLI, policy, JSON results, dry-run skill install | Implemented, locally tested |
| `uv tool install` from this checkout into a temp tool dir, then uninstall | Locally tested |
| Package build (`uv build`) | Locally tested |
| Phone-side effect of a tap | Not hardware verified |
| Public release | Not release ready, not published |

## Automated

Command: `uv run pytest`

- 45 passed, including the blank-title case
- 1 hardware test deselected
- Coverage 86.31% of the measured package
- `src/quietphone/backends/live_mac.py` is omitted from that percentage because it posts and captures on a real desktop. Importing the CLI does not import it.
- `uv run ruff check src tests` passed

The suite does not call SkyLight post, `screencapture`, or agent-desktop. A subprocess test imports the CLI and asserts the live modules are not loaded.

## Read-only host check

`quietphone doctor --json` and `quietphone status --json` were run on the development Mac. No tap, find, or focus-test was run.

Doctor, for the project Python 3.12.13 on macOS 27.2.1 arm64:

- `ready`: false
- Screen Recording, post-event, and Accessibility preflights: false
- agent-desktop on `PATH`: true
- SkyLight `SLPSPostEventRecordTo` loadable: true
- `symbols_proven`: false
- mirror process running: true
- permissions were not changed

Status selected one portrait window. `device_model` was `unverified` and `title_class` was `missing`. Several other ScreenContinuity windows were present and were not selected. The window id is not recorded here.

## Not claimed

- Zero focus changes between samples.
- A tap that changes the phone.
- Support on every Mac that can run iPhone Mirroring.
- The historical 158-sample note from an earlier prototype. That was one machine and is not this product's benchmark.
