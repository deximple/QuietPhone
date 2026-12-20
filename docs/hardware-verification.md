# Hardware verification protocol

Do not run this during ordinary tests, install, or import.

## Before a session

- The person names the phone and confirms the mirror was connected by hand.
- No other automation is driving it.
- A different Mac app is in front.
- The target is a synthetic screen, not mail, messages, photos, passwords, or payments.
- The person has given a time window.

## Read-only timing

For **offline** timing, run `quietphone benchmark --synthetic --samples 6 --json`. This command needs macOS and Vision. It draws its own pictures and never selects a mirror. It works before any hardware setup. The first sample includes reader startup. Drawing, command startup and cleanup are outside the sample.

For **connected** timing, follow the session requirements above and prepare the synthetic page below. Check `quietphone doctor --json`, `quietphone status --json` and `quietphone session status --json`. Use only the valid approval for this window and test. Keep the mirror visible behind another app with the pointer outside it. Replace `RUN_ID` with the actual `QP-RUN-` identifier on the untouched page.

```bash
quietphone benchmark --fixture-run RUN_ID --samples 3 --json
```

Each sample acquires and releases its own device lock. It checks permission, window, activity and approval, captures a new frame and recognizes the page again. It requires a single matching marker, run ID, Settings target, zero taps and no success label. The command ends on the first refusal. A different page can be captured before the mismatch is known. Only use the intended test page. No input or approval is sent.

The default is three samples, with a range of 1–30. `--mode strict` applies only to connected measurements. `data.samples_ms` lists verified samples. Each connected total covers the locked request and its checks, including preflight, capture and recognition. It excludes interpreter startup and final worker shutdown. `data.warm_ms` excludes the first sample, reports the median and nearest-rank p95, and is null without a second verified sample. A partial series is a failed run. Report its refusal separately. If interrupted during measurement, both commands retain the completed samples, set `data.reason` to `interrupted` and exit with status 130. The in-progress sample is excluded.

## Allowed actions

Tap one unique harmless label, then check the effect. Like the CLI, the opt-in hardware test defaults to `parallel`. Work in other Mac apps may continue. Keep the mirror on the current Space, out of focus, and away from the pointer. Set `QUIETPHONE_HARDWARE_MODE=strict` to yield to all Mac activity. Only `parallel` and `strict` are accepted. An invalid value fails before the live platform is imported. Never repeat a tap when `retry_safe` is false or `delivery` is `unknown`.

While the effect is read, the approved pid, window id, geometry, process launch, and expiry must still match. A change there is `effect: unverified`. The tap is not sent again.

## Record

Separate observations from guesses:

- attempts, refusals, submitted events, verified phone-side effects
- foreground, keyboard, and pointer samples, including the sample count
- tap latency and OCR latency if measured
- false matches and what the recovery did

Do not store screenshots or the window title in git.

## Synthetic page

`tests/fixtures/synthetic_qa.html` is a local file. It shows `QP-SYNTHETIC-QA`, a run id, and a tap counter. In the full page the script writes the counter, so a preview that ignores scripts cannot pass as the fixture. `Settings` becomes `English Passed`. `설정` becomes `한국어 확인 완료`. `Continue` becomes `Working`, then `완료`. Two `OK` buttons change nothing that counts as a tap. `Move` shifts `Settings`. `Change screen` leaves the marker on a different panel. There is no personal data and no remote asset.

Prepare a copy with a fresh run id. This writes an HTML file and a `.url.txt` file under `tests/fixtures/runs/`, which is gitignored. It does not open a port. The run id leaves out 0, 8, and B, which OCR confuses with letters.

```bash
uv run python scripts/prepare_synthetic_qa.py
```

Copy the contents of the `.url.txt` file, then in Safari on the iPhone touch and hold the address bar and choose Paste and Go. Close any Safari tip, and leave that page on the mirrored screen. Do not open the HTML file from Files. Its preview does not run the script and has no way to open Safari, as seen in an iOS 26.4 simulator. The address holds a shorter page with only the marker, run id, counter, and `Settings`. It counts with CSS, because Safari on a real iPhone did not run the script of a `data:` page. A second tap shows `taps 2`. `Script is off` means the full page is open without its script. Do not test on it. Do not use a personal site and do not publish the file.

The hardware check does not call `session confirm`. The fixture tap has extra safeguards. One OCR reading must contain `QP-SYNTHETIC-QA`, the exact run id `QP-RUN-` plus eight uppercase hex digits, `Settings`, no `English Passed`, and `taps 0`. The same reading is required again immediately before the post. A different screen is `TARGET_CHANGED` and submits nothing.

## Success

A pass requires `tap.ok`, `delivery: submitted`, `verify.ok`, `effect: verified`, the untouched reading, and the same marker and run id with `Settings` gone, one confident `English Passed`, and `taps 1`. The program's submission count must be 1. Exactly one valid `QP-RUN-` id may be on the reading. A second valid id, a low-confidence extra id, or two success labels is not a pass.

The verdict fails when the mirror received focus, attribution is unknown, or the tool reports that it asked to activate a window or move the pointer. Those automation flags stay false. A pointer change by itself is not the definition of success. `retry_safe: false` is not a pass. `taps 0`, `taps 2`, `taps 10`, a missing counter, or a success label that was already there is not a pass. Unknown delivery, an unreadable counter, or an effect that could not be read is `unverified`. The observation may be repeated a few times while the page updates. The tap is not repeated.

After the last OCR, the window, session, and activity rule are checked with no extra sleep. The mouse-down is still a later step. A change in that gap can make delivery unknown. That result is not replayed. The [v0.1 records](verification.md) cover both modes on one phone.

## Current suite

`tests/hardware/test_opt_in.py` is marked `hardware` and is excluded by default pytest and by CI. A hardware-only run does not apply the unit coverage gate. The unit gate stays at 80.

Running it requires both opt-ins and the run id printed on the page. Choose one command per fresh page. The first uses the parallel default.

```bash
QUIETPHONE_HARDWARE=1 QUIETPHONE_HARDWARE_ALLOW=1 \
  QUIETPHONE_FIXTURE_RUN=QP-RUN-... \
  uv run pytest -m hardware --no-cov
```

```bash
QUIETPHONE_HARDWARE=1 QUIETPHONE_HARDWARE_ALLOW=1 \
  QUIETPHONE_HARDWARE_MODE=strict \
  QUIETPHONE_FIXTURE_RUN=QP-RUN-... \
  uv run pytest -m hardware --no-cov
```

Every run writes its own `tests/fixtures/runs/hardware-<mode>-<run id>-<time>.json`. Those files are gitignored. Each stores the commit, macOS version, mode, verdict, submission count, refusal code, effect, conflict flags, and the OCR and total times. The iOS version and phone model are `UNKNOWN` until a person fills them in. It does not store screen text, the window title, or coordinates.

Without the hardware variables the test skips and does not import the live backend. Do not set those variables in CI. Do not run either command until the person has already confirmed the window, `quietphone session status --json` reports `data.valid: true`, and the synthetic page is on screen.

## Home Screen timing

This read-only protocol is separate from the synthetic action trial. Use it only when the person expressly authorizes a plain, non-sensitive Home Screen on an identified window. Close private widgets, avoid notifications and ensure no other agent needs the device. Follow the readiness, approval, foreground and pointer checks above. The screen can be read before a wrong layout is detected. Stop on a warning, a refusal, disconnection or another person's need for the device.

Run `quietphone benchmark --home --samples 3 --json` for a bounded layout test. In an independently authorized comparison, `--fresh` disables recognition reuse. The limit is 30 samples per command. Record `data.first_ms` and the remaining samples separately. Check `data.completed`, `data.requested`, `data.samples_ms`, `data.warm_ms`, the code and any timeout stage. No command posts an event. To check specific icons rather than timing the layout, use the [Home Screen observation protocol](observe.md#home-screen). Clear a stale approval.
