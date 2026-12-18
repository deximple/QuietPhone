# Verification

Status words: planned, implemented, locally tested, hardware verified, release ready, published.

| Claim | Status |
| --- | --- |
| Input refused without session confirm and agent-desktop window confirmation | Implemented, locally tested |
| Second OCR immediately before a tap | Implemented, locally tested |
| A pointer on the mirror refuses a tap | Implemented, locally tested, and checked read-only on one Mac |
| `tap` needs the whole label | Implemented, locally tested |
| Doctor splits observation, input, and device verification | Implemented, locally tested |
| Stable interpreter outside `/tmp` | Implemented in the install path; rechecked when the virtualenv is recreated |
| Phone-side effect of a tap | Strict mode: hardware verified once, on 2026-12-18. One run is not a success rate. See below. |
| Parallel mode | Implemented and locally tested. Experimental. Not hardware verified. Strict remains the default. |
| Hardware mode switch | Implemented. `QUIETPHONE_HARDWARE_MODE` defaults to strict and rejects other values before the live platform loads. Strict was used once on a phone. |
| Post-tap target identity | Implemented, locally tested. A changed window, restarted mirror process, or expired approval during effect checks is unverified and is not tapped again. |
| Public release | Not release ready, not published |

## Automated

Command: `uv run pytest`

- 210 passed, 1 skipped
- 1 hardware test and 3 live tests deselected
- Coverage 89.28%. `src/quietphone/backends/live_mac.py` is the only omitted module, because it captures and posts on a real desktop.
- `tests/unit/test_operating_path.py` runs the production CLI, platform, lock, session file, and record encoder. Only the operating-system boundary is simulated.
- Importing the CLI does not import `live_mac`.
- `pytest` addopts exclude the `hardware` and `live` markers. The hardware module imports the live platform only after `QUIETPHONE_HARDWARE=1` and `QUIETPHONE_HARDWARE_ALLOW=1`.
- `uv run ruff check src tests` is part of the same check.

## Read-only on a real Mac

Command: `QUIETPHONE_LIVE_READONLY=1 uv run pytest -m live`

On 2026-12-18, macOS 27.2.1, 3 passed. They send no input and capture nothing. They compare the AppKit hit test with the window list, check the value `doctor` reports, and check that a pointer location over the mirror refuses a tap. With the `sharedApplication` line removed, the same test matched 0 of 25 windows and failed.

## On a real iPhone

2026-12-18, macOS 27.2.1, a synthetic page in Safari that counts taps. The iOS version and phone model were not recorded. The runs used the working tree that became the first public commit. Records and a file-by-file list are in `docs/evidence/2026-12-18/`.

| Run | Mode | Tap sequence | What happened |
| --- | --- | --- | --- |
| 01 | strict | before the prepare step | Submitted. `taps 0` became `taps 1`. |
| 02 | parallel | before | Submitted. `taps 0` became `taps 1`. |
| 03 | parallel, a person working | before | Submitted. `taps 0` became `taps 1`. |
| 04 | no input | none | With a person's pointer on the mirror, `find`, `verify`, and the tap pre-checks refused with `HUMAN_ACTIVE`. Reading worked again when the pointer left. |
| 05 | parallel | before | Submitted. The phone did not change. `verify` reported it. |
| 06 | parallel | 50 ms hold only | Submitted. The phone did not change. |
| 07 | parallel | current | Submitted. `taps 1` became `taps 2`. |
| 08 | parallel, a person working | current | Two taps in a row. `taps 0`, `1`, `2`. |
| 09 | parallel, a person working | current | Submitted. `taps 0` became `taps 1`. |
| 10 | parallel, a person working | current | Submitted. `taps 1` became `taps 2`. |
| 11 | parallel | current | Four taps in a row on a page that cycles. Each changed the count. |
| 12 | parallel, a person working | current | Six more in a row on the same page. Each changed the count. |
| 13 | strict | current | Two taps in quiet moments changed the count. Six attempts while a person worked were refused with `HUMAN_ACTIVE`, and the count did not move. |

- With the current tap sequence, 17 taps on the counter pages were submitted and 17 changed the phone. Ten of them were in a row with no real activation of the mirror in between. Before that sequence it was 3 of 5. Neither number is a success rate.
- The two that did nothing were the second and third presses after the mirror had last been really active. Runs 07, 08 and 10 to 13 include second and later presses with the current sequence, and those worked.
- `tap --text "data:"` also opened Safari's address bar, which is a real control and not part of a test page.
- No tap was counted twice.
- A separate observer took 53,003 samples across the twelve runs that sent input, at most about 50 ms apart. The mirror had the foreground or the keyboard in none of them. In runs 12 and 13 the front app did change, because the person switched apps.
- In runs 01, 02 and 05, where nobody touched the Mac, posting the tap did not reset the system idle timer.
- An ordinary `tap` command took about 2.6 seconds end to end with the current sequence. The tap call inside it takes about 0.55 seconds, and each capture with OCR 150 to 670 ms.
- Twice during testing the mirror paused or lost its connection. The same screen classifier that every command uses marked it as disconnected, so no command was run against it. There is no record file for this.
- The pages for runs 11 to 13 were loaded by a QA harness outside this repository, which sends keys to the mirror process only. QuietPhone has no typing command.

Not run on a phone: real apps, any macOS version or phone other than this one, and runs longer than ten taps.

## What the omission does not hide

`live_mac.py` is the only omitted module. Refusals for identity, stale OCR, focus bursts, and doctor readiness are tested with fakes. A unit test posts a fake SkyLight record and checks that a probe between down and up still produces one pair.

## Read-only host check

`doctor` and `status` may be run without tapping. They must not be treated as hardware verification. `device_verified` stays false.

## Not claimed

- Zero focus changes between the 25 ms samples.
- A success rate for taps. There has been one run.
- A device model derived from a window title.
- Support on every Mac that can run iPhone Mirroring.
