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

`tests/fixtures/synthetic_qa.html` is the page to open by hand. It has English `Settings`, Korean `설정`, two `OK` buttons, and a `Continue` button that later shows `완료`. It has no personal data.

`src/quietphone/hardware_protocol.py` runs confirm, tap, verify, and wait against whatever platform the caller passes. Unit tests pass a fake. The hardware test does not.

## Current suite

`tests/hardware/test_opt_in.py` is marked `hardware` and is excluded by default pytest and by CI.

Running it requires both:

```bash
QUIETPHONE_HARDWARE=1 QUIETPHONE_HARDWARE_ALLOW=1 uv run pytest -m hardware
```

Without both variables the test skips and does not import the live backend. Do not set those variables in CI. Do not run that command until the person has authorized the window and the synthetic page is on screen.
