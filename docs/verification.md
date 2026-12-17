# Verification

Status words: planned, implemented, locally tested, hardware verified, release ready, published.

| Claim | Status |
| --- | --- |
| Input refused without session confirm and agent-desktop window confirmation | Implemented, locally tested |
| Second OCR immediately before a tap | Implemented, locally tested |
| Doctor splits observation, input, and device verification | Implemented, locally tested |
| Stable interpreter outside `/tmp` | Implemented in the install path; rechecked when the virtualenv is recreated |
| Phone-side effect of a tap | Not hardware verified. The synthetic page and verdict exist; a real device has not been run. |
| Public release | Not release ready, not published |

## Automated

Command: `uv run pytest`

- 64 passed
- 1 hardware test deselected
- Coverage 84.59%. `src/quietphone/backends/live_mac.py` is the only omitted module, because it captures and posts on a real desktop. Policy, second OCR, session target, doctor gates, and SkyLight record encoding are measured.
- Importing the CLI does not import `live_mac`.
- `pytest` addopts exclude the `hardware` marker. The hardware module imports the live platform only after `QUIETPHONE_HARDWARE=1` and `QUIETPHONE_HARDWARE_ALLOW=1`.
- `uv run ruff check src tests` is part of the same check.

## What the omission does not hide

`live_mac.py` is the only omitted module. Refusals for identity, stale OCR, focus bursts, and doctor readiness are tested with fakes. A unit test posts a fake SkyLight record and checks that a probe between down and up still produces one pair.

## Read-only host check

`doctor` and `status` may be run without tapping. They must not be treated as hardware verification. `device_verified` stays false.

## Not claimed

- Zero focus changes between the 25 ms samples.
- A tap that changes the phone.
- A device model derived from a window title.
- Support on every Mac that can run iPhone Mirroring.
