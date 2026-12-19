# Verification

The v0.2 checks below use a simulated phone. The [recorded hardware runs](evidence/2026-12-18/) cover the v0.1 development build.

| Claim | Status |
| --- | --- |
| Input refused without session confirm and agent-desktop window confirmation | Implemented, locally tested |
| Second OCR immediately before a tap | Implemented, locally tested |
| A pointer on the mirror refuses a tap | Implemented, locally tested, and checked read-only on one Mac |
| `tap` needs the whole label | Implemented, locally tested |
| Doctor splits observation, input, and device verification | Implemented, locally tested |
| Stable interpreter outside `/tmp` | Implemented in the install path. Rechecked when the virtualenv is recreated |
| Phone-side effect of a tap | The records below cover strict and parallel on one iPhone before v0.2.0 |
| Default mode | `find`, `verify`, `wait`, and `tap` use parallel. `--mode strict` also yields to recent activity in other Mac apps |
| Hardware mode switch | `QUIETPHONE_HARDWARE_MODE` defaults to parallel. Invalid values are rejected before loading the live platform |
| Post-tap target identity | Implemented, locally tested. A changed window, restarted mirror process, or expired approval during effect checks is unverified and is not tapped again. |

## Automated

Run `uv run pytest` for the current suite. The default coverage threshold is 80%.

- `tests/unit/test_parallel_default.py` covers typing in another app, an unavailable idle timer, mirror conflicts, changes during screen reads and between `wait` polls, and the strict override.
- `tests/unit/test_post_guard.py` uses a simulated clock and event sink to check conflicts during preparation, hold, and settling.
- `tests/unit/test_operating_path.py` runs the production CLI, platform, lock, session file, and record encoder. Only the operating-system boundary is simulated.
- Importing the CLI does not import `live_mac`.
- `pytest` addopts exclude the `hardware` and `live` markers. The hardware module imports the live platform only after `QUIETPHONE_HARDWARE=1` and `QUIETPHONE_HARDWARE_ALLOW=1`.
- CI also runs `uv run ruff check src tests scripts`.

On 2026-12-19, the v0.2.1 suite passed all 288 automated cases with 90.90% coverage, including checks for a mirror on another Space before, during, and after a tap. Three read-only Mac tests and one hardware test were excluded from that run.

## Read-only on a real Mac

Run `QUIETPHONE_LIVE_READONLY=1 uv run pytest -m live --no-cov` for the separate host checks.

On 2026-12-19, all three read-only tests passed on macOS 27.2.1. They send no input and capture nothing. They compare the AppKit hit test with the window list, check the value `doctor` reports, and check that a pointer location over the mirror refuses a tap. In the earlier v0.1 check with the `sharedApplication` line removed, the same test matched 0 of 25 windows and failed.

## On a real iPhone during v0.1 development

The 2026-12-18 runs used macOS 27.2.1 and synthetic pages in Safari that count taps. The iOS version and phone model were not recorded. The runs used the working tree that became the first public commit. The [records](evidence/2026-12-18/) use “current” for the sequence with mirror preparation introduced that day.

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

- With the added preparation step, 17 taps on the counter pages were submitted and 17 changed the phone. Ten of them were in a row with no real activation of the mirror in between. Before that sequence it was 3 of 5. Neither number is a success rate.
- The two that did nothing were the second and third presses after the mirror had last been really active. Runs 07, 08 and 10 to 13 include second and later presses with the preparation step, and those worked.
- `tap --text "data:"` also opened Safari's address bar, which is a real control and not part of a test page.
- No tap was counted twice.
- A separate observer took 53,003 samples across the twelve runs that sent input, at most about 50 ms apart. The mirror had the foreground or the keyboard in none of them. In runs 12 and 13 the front app did change, because the person switched apps.
- In runs 01, 02 and 05, where nobody touched the Mac, posting the tap did not reset the system idle timer.
- An ordinary `tap` command took about 2.6 seconds end to end with the preparation step. The tap call inside it took about 0.55 seconds, and each capture with OCR 150 to 670 ms.
- Twice during testing the mirror paused or lost its connection. The same screen classifier that every command uses marked it as disconnected, so no command was run against it. There is no record file for this.
- The pages for runs 11 to 13 were loaded by a QA harness outside this repository, which sends keys to the mirror process only. QuietPhone has no typing command.

These runs did not cover Home Screen app launches, other phones or macOS versions, or sequences longer than ten taps.

## What the omission does not hide

`live_mac.py` is the only omitted module. Refusals for identity, stale OCR, focus bursts, and doctor readiness are tested with fakes. A unit test posts a fake SkyLight record and checks that a probe between down and up still produces one pair.

## Read-only host check

`doctor` and `status` may be run without tapping. They must not be treated as hardware verification. `device_verified` stays false.

## Not claimed

- Zero focus changes between the 25 ms samples.
- A success rate for taps across devices or apps.
- A device model derived from a window title.
- Support on every Mac that can run iPhone Mirroring.
