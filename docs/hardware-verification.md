# Hardware verification protocol

Do not run this during ordinary tests, install, or import.

## Before a session

- The person names the phone and confirms the mirror was connected by hand.
- No other automation is driving it.
- A different Mac app is in front.
- The target is a synthetic screen, not mail, messages, photos, passwords, or payments.
- The person has given a time window.

## Allowed actions

One unique harmless label. Then `verify` or `wait`. If the person types or moves the pointer, stop. Do not repeat a tap whose delivery is unknown.

## Record

Separate observations from guesses:

- attempts, refusals, submitted events, verified phone-side effects
- foreground, keyboard, and pointer samples, including the sample count
- tap latency and OCR latency if measured
- false matches and what the recovery did

Do not store screenshots or the window title in git.

## Synthetic page

`tests/fixtures/synthetic_qa.html` is a local file. It shows `QP-SYNTHETIC-QA`, a run id, and a tap counter. `Settings` becomes `English Passed`. `설정` becomes `한국어 확인 완료`. `Continue` becomes `Working`, then `완료`. Two `OK` buttons change nothing that counts as a tap. `Move` shifts `Settings`. `Change screen` leaves the marker on a different panel. There is no personal data and no remote asset.

Prepare a copy with a fresh run id. This writes under `tests/fixtures/runs/`, which is gitignored. It does not open a port.

```bash
uv run python scripts/prepare_synthetic_qa.py
```

Copy that file to the iPhone with AirDrop or a cable, open it from Files in Safari, and leave that page on the mirrored screen. Do not use a personal site and do not publish the file.

The hardware check reads the marker and the run id before and after one `Settings` tap. It does not call `session confirm`. A screen that only has a same-named button is not tapped.

## Success

A pass requires the marker and the same run id before and after, exactly one submitted tap, `verify` effect `verified` for `English Passed`, and preserved focus and pointer samples. `retry_safe: false` is not a pass. Unknown delivery or an unverified effect is `unverified`, not success.

## Current suite

`tests/hardware/test_opt_in.py` is marked `hardware` and is excluded by default pytest and by CI. A hardware-only run does not apply the unit coverage gate. The unit gate stays at 80.

Running it requires the two environment variables and the run id printed on the page:

```bash
QUIETPHONE_HARDWARE=1 QUIETPHONE_HARDWARE_ALLOW=1 QUIETPHONE_FIXTURE_RUN=QP-RUN-... uv run pytest -m hardware --no-cov
```

Without the hardware variables the test skips and does not import the live backend. Do not set those variables in CI. Do not run that command until the person has already confirmed the window and the synthetic page is on screen.
