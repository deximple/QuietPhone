# Verification

The automated suite uses simulated events and generated images. The [v0.1 hardware records](evidence/2026-12-18/) and the v0.3 development trials below are separate evidence.

## Live voice and window checks

The [0.13.1 reader study](performance-0.13.1.md) covers generated frame pairs, warning recognition and the separate caption reference. See [0.13 measurements](performance-0.13.md) for synthetic speech, an actual agy preview and an offscreen AppKit fixture. The app self-test sends four local previews through its real CLI pipe. None of these certifies physical microphone recognition or phone performance.

## Unicode drafts

The 0.12.0 work used focused tests of multilingual text, search and chat. The simulated draft path takes two readings in total, with one Unicode key pair in between. It stops without sending on a mismatch. Local Core Graphics event construction checked combined emoji, Indic, Thai, Arabic, Tibetan and supplementary-plane text without posting a key.

A generated editor check on this Mac hit the normal eight-second deadline during the first Vision request. A separate offline initialization took 26.9 seconds. A prepared run located the insertion caret next to “Memo” and read “Bonjour” in a second generated image. No device received a draft. This does not measure iOS keyboard delivery or prove recognition for every writing system.

## Home Screen reads and voice

The 0.11.0 release candidate passed 1,246 default tests with 90.63% coverage and 61 additional opt-in macOS tests on this host. The latter use host checks, generated images and simulated audio blocks. The separate hardware test was excluded.

For 0.11 the development device check stopped at the first response deadline. No device input was attempted and there were zero complete pairs. The [published comparisons](performance-0.11.md) cover generated images and files. The extended synthetic command `quietphone doctor --ocr --home --json` reports the first and second full-size recognition times before arranging an approved device test.

For v0.9, four approved read-only series on one real Home Screen produced 56 completed pairs. The last stopped after 12 pairs at a connection refusal. The comparison used the upstream OCR function on the same checked pictures. See [scope, failures and timings](performance-0.9.md). No iPhone input or microphone recording was part of this trial. The packaged voice commands were checked against synthetic files and a test input stream, with simulated device calls.

## Home Screen trial

On 2026-12-19, on macOS 27.2.1, a person authorized one background tap on a labeled Home Screen icon. The development build found one Korean Settings label, measured the icon above it, and submitted one tap to that icon. The focus report recorded Mac activity, 1,050 samples, no observed mirror interaction, and no unknown ownership. Sampling has gaps.

The requested first-page label did not appear within the 30-second verification budget. The command returned `EFFECT_UNVERIFIED`, `delivery: submitted`, and `retry_safe: false`. A separate exact read found a known label on a different Settings page. This is consistent with the app restoring that page. It is evidence of leaving the Home Screen, and it does not establish automatic verification of that step. No second tap was attempted. The approval was cleared.

This trial preceded the alternative matcher, stricter geometry checks, later final reading and polling backoff. Those changes were checked with generated screens and simulated input. No phone model, window identifier, screenshot, raw phone text, or phone-specific destination is recorded here.

## Guided actions on one Mac

During development on 2026-12-19, a connected mirror accepted fixed Home and Spotlight shortcuts and process-directed app names in Latin and Korean script. A retained Spotlight query was cleared using the measured button and the empty field was verified. A named room in a Korean cleaning interface showed a single numbered selection. The initial start check timed out because the expected labels did not include the full room-specific status. A separate read found that exact room cleaning. No start was repeated.

A separate app opened to an authentication keypad. QuietPhone stopped. The Korean KakaoTalk send path and Messages scrolling have simulated end-to-end tests. No real outgoing message or complete iPhone search is established by those tests. A read-only native adapter check constructed Unicode and wheel events in memory without posting them. No raw frames, chat details or account identifiers are included.

### Window-check timing

On one arm64 Mac, four paired runs of three window checks gave medians of 3,446 ms with a new helper session per check and 1,721.5 ms sharing one trace-free session per command. The three fresh snapshots and the other preflight checks were retained. This measurement excludes phone capture, OCR, app animation and posting. Run `uv run python scripts/benchmark_preflight.py --pairs 4 --steps 3` with an approved window to repeat it. The benchmark makes no phone inputs or captures.

A three-action simulated app lookup takes eight OCR readings in the stable case, down from ten. In a simulated search with one query and 50 scrolls, the same 53 matching lines were collected in 104 readings, down from 153. All 51 actions received a fresh window check. Each chained handoff rechecks the helper and guard before the second observation. A changed field or mirror conflict stops the sequence. These are reading counts, not device timing estimates.

## Generated screens

`tests/unit/test_native_vision.py` uses CoreText and Quartz to create a labeled grid and a text list in a temporary directory. On macOS, the production Vision reader processes those images. The CLI integration uses a simulated window and event sink. It switches images only for a single press at the measured icon center.

A separate development run on the same Mac exercised dark and light fixtures at 2× and 3× scale three times each. All 12 simulated steps found the alternative label on both post-tap readings. Across 48 calls, the median Vision and geometry time was about 91 ms. This measurement excludes real window capture, agent-desktop checks and device latency. One initial live search took about 16 seconds end to end. Its cause was not isolated.

A stress check placed 12 invented captions on each of 1,000 independent, seeded RGB noise frames. None of these 12,000 positions yielded a detected icon after adding the color-direction check. This is a rejection test for that synthetic texture only. It cannot estimate false matches on other interfaces.

The opt-in `tests/live/test_native_guided.py` exercises four Korean interface layouts in dark and light appearances at 2× and 3× resolution. Vision returned three adjacent profile buttons as one line in two initial light-mode samples. QuietPhone now separates that exact control row only when Vision can measure three distinct, ordered text ranges in the expected area. Another 32 cases cover empty and focused fields, drafts and outgoing bubbles with Korean and English text. When Vision merges the attachment symbol with nearby text, QuietPhone reads the field separately in the same frame. A conflicting high-confidence reading or a missing suffix blocks the action. All 48 generated cases passed. This test creates labels in memory and temporary local files. It never captures a connected phone or posts input.

## Coverage by behavior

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

- `tests/unit/test_icon_targets.py` covers scaling, grid alignment, missing and inconsistent shapes, contrast, and ordinary lists.
- `tests/unit/test_verified_steps.py` covers pre-existing labels, restored pages, exact counts, ambiguous readings, rejection during polling, and preserving a submitted receipt on later errors.
- `tests/unit/test_preflight.py` covers window pinning, readiness and redacted helper errors.
- `tests/unit/test_parallel_default.py` covers typing in another app, an unavailable idle timer, mirror conflicts, changes during screen reads and between `wait` polls, and the strict override.
- `tests/unit/test_post_guard.py` uses a simulated clock and event sink to check conflicts during preparation, hold, and settling.
- `tests/unit/test_operating_path.py` runs the production CLI, platform, lock, session file, and record encoder. Only the operating-system boundary is simulated.
- Importing the CLI does not import `live_mac`.
- `pytest` addopts exclude the `hardware` and `live` markers. The hardware module imports the live platform only after `QUIETPHONE_HARDWARE=1` and `QUIETPHONE_HARDWARE_ALLOW=1`.
- CI also runs `uv run ruff check src tests scripts`.

The v0.9.0 build passed 1,112 automated tests with 90.36% local coverage and 56 additional generated Vision checks. Tests cover changed pixels, duplicate labels near crop boundaries, untrusted voice phrases, file validation, one-shot authorization, interruptions and the separation between previews, reads and taps. The live Mac adapter is excluded from the coverage count. The Swift helper was type-checked separately. A generated three-icon grid with a moving clock mark reproduced a lost layout. Rechecking the same image once under the original deadline recovered the grid. A warning or duplicate still stopped the read. The [0.9 study](performance-0.9.md) describes the remaining hardware checks.

The v0.8.0 build passed 955 automated tests with 89.84% local coverage, plus 56 generated-screen checks in `tests/live/test_native_guided.py`. Only synthetic images were used for native recognition. No real host metadata, iPhone capture or event posting was tested. The new fixture checks cover lost approval, restarted mirrors, content changes, conflict, revoked permission and partial reports. Interrupting the synthetic process or its isolated process group preserved completed measurements and exited with status 130. The Intel wrapper selection has simulated coverage only. See the [0.8 study](performance-0.8.md) for simulated startup and verification times, the direct reader comparison, failed experiments and remaining device checks.

The v0.7.0 build passed 878 automated tests at 89.41% local coverage. All 56 generated-screen checks in `tests/live/test_native_guided.py` passed separately through the new isolated reader. They exercise Korean search, chat controls and newly appearing sensitive screens without an actual mirror capture. The host metadata and physical input suites were excluded. Tests include real private sockets, incomplete replies, a stalled child, a parallel veto during a blocked read, sequence checks, deadline sharing, cleanup and preservation of a submitted tap receipt. A candidate strict-mode observation yielded to Mac activity before capture. See the [0.7 study](performance-0.7.md) for first answers, sampling intervals, the helper-free regression and the direct reader comparison.

The v0.6.0 build passed 812 automated tests at 90.61% local coverage. The read-only run passed 59 cases, including generated Vision screens. A covered mirror center skipped one pointer check. New tests exercise helper lifetime, partial and invalid input, permission revocation, lock handoff, process changes during OCR, missing captions, real blank cells and read-only target refusal. The [0.6 benchmark](performance-0.6.md) compares the four-request process lifecycle, two OCR adapters and four reader configurations. The strict preflight returned `HUMAN_ACTIVE`. No new phone input was sent.

The v0.5.0 build passed 725 automated tests with 90.17% local coverage. The read-only Mac run passed 59 tests, including 56 generated Vision cases. One pointer check skipped because a window covered the mirror center. Tests cover fresh host checks, grouped waits, same-frame and timeout rules, and ambiguous app destinations after a single simulated tap. The [0.5 measurements](performance-0.5.md) include 60 pairs of Mac metadata checks and a synthetic reader comparison. No hardware input was sent.

The v0.4.0 build passed 696 automated tests with 89.80% local coverage. The opt-in read-only run passed 56 generated Vision checks and three Mac checks. A window covered the mirror center, so the remaining pointer check was skipped. New tests exercise unchanged misses, changed files, mutable evidence, command and window boundaries, fresh confirmations, timing, and sensitive text added during a wait. See the [reader measurements](performance.md) for a separate synthetic comparison. No hardware input was sent.

The v0.3.1 build passed 673 automated tests with 89.65% local coverage. Simulated Spotlight transitions include a late icon, a missing icon, a lingering search field, unrelated text elsewhere in the app, a new destination and an authentication keypad. They check that a delay never causes a repeated key or tap. Four read-only Mac checks and 48 generated-screen Vision checks passed separately. The opt-in hardware protocol was excluded.

The v0.3.0 guided-action build passed 655 automated tests with 89.66% local coverage. The suite includes scoped search, wheel routing, exact recipients, room selection and interrupted sequences.

On 2026-12-19, the v0.2.2 suite passed all 298 automated cases with 90.92% coverage, including checks for a mirror on another Space before, during, and after a tap. Three read-only Mac tests and one hardware test were excluded from that run.

## Read-only on a real Mac

Run `QUIETPHONE_LIVE_READONLY=1 uv run pytest -m live --no-cov` for the separate host checks.

On 2026-12-19, all four read-only host tests passed on macOS 27.2.1. They send no input and capture nothing. They compare the AppKit hit test with the window list, check the value `doctor` reports, check that a pointer location over the mirror refuses a tap, and construct Unicode and wheel events without posting them. In the earlier v0.1 check with the `sharedApplication` line removed, the same test matched 0 of 25 windows and failed.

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
- The pages for runs 11 to 13 were loaded by a QA harness outside this repository, which sends keys to the mirror process only. The v0.1 build had no typing command.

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
