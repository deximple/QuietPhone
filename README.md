<div align="center">

<img src="docs/images/icon.svg" width="112" height="112" alt="">

# QuietPhone

**Keep working on your Mac while your agent checks your iPhone.**

QuietPhone is a local command-line tool for iPhone Mirroring. Find labels and icons, tap an approved target once, then check the result. Keep typing in another app. When you take over the mirror, the agent yields.

[![CI](https://img.shields.io/github/actions/workflow/status/deximple/QuietPhone/test.yml?branch=main&style=flat-square&label=CI)](https://github.com/deximple/QuietPhone/actions/workflows/test.yml)
[![0.13.1 alpha](https://img.shields.io/badge/v0.13.1-alpha-0A84FF?style=flat-square)](https://github.com/deximple/QuietPhone/releases/tag/v0.13.1)
![macOS 27 tested](https://img.shields.io/badge/macOS-27%20tested-111?style=flat-square&logo=apple&logoColor=white)
![Python 3.12](https://img.shields.io/badge/Python-3.12-111?style=flat-square&logo=python&logoColor=white)
[![License: MIT](https://img.shields.io/badge/license-MIT-111?style=flat-square)](LICENSE)

**English** · [한국어](README.ko.md) · [日本語](README.ja.md) · [简体中文](README.zh-Hans.md) · [Español](README.es.md)

[Install](#install) · [First read](#get-started) · [Commands](#commands) · [Device evidence](#checked-on-a-real-iphone) · [Agent setup](#use-it-from-an-agent) · [Safety](#privacy-and-safety)

</div>

## Voice control from any project

Use the [QuietPhone Mac app](docs/live.md) to choose a CLI, speak several commands and stop with **Stop** or Esc. Start in preview. To use your phone, connect iPhone Mirroring yourself, approve its window and allow only the actions you need. Try **Find Clock → Open Clock → Check Timers → Go home**. Wait for the result after each phrase. The interface is Korean. Speech supports Korean and US English.

The [Mac ZIP](https://github.com/deximple/QuietPhone/releases/tag/v0.13.1) includes a matching CLI wheel. Open **Settings (⌘,)** to set it up with uv. Local QuietPhone is the fastest path. Choose **agy**, **Claude Code**, **Codex** or **Grok CLI** in [CLI settings](docs/live.md#connect-a-cli), check the login, then select a model and reasoning effort. This may use provider quota. [Setup and app permissions](docs/live.md#first-minute) · [Measured latency and limits](docs/performance-0.13.1.md)

**New in 0.13.1** · A live Clock open checks the four bottom tabs twice, even when a tab name also appears in the title. The app separates tap submission from confirmed screen changes. On [generated windows](docs/performance-0.13.1.md) the median for a correct two-icon reading fell from 199 to 160 ms. Phone Harness was faster at the separate one-caption task.

## Install

Use [uv](https://docs.astral.sh/uv/) and Python 3.12 on a Mac that supports iPhone Mirroring. QuietPhone has been tested on Apple silicon running macOS 27.

```sh
git clone --branch v0.13.1 https://github.com/deximple/QuietPhone.git
cd QuietPhone
UV_PYTHON_INSTALL_DIR="$PWD/.uv-python" uv python install 3.12
UV_PYTHON_INSTALL_DIR="$PWD/.uv-python" uv sync --locked --python 3.12
source .venv/bin/activate
quietphone --version
```

### Short drafts in your writing system

QuietPhone passes the completed text to the current iPhone input field once. It leaves the active keyboard and language settings alone. The example below checks the text locally without connecting a phone.

```sh
printf '%s\n' '안녕 · Bonjour · こんにちは · مرحبا' | quietphone text --check-stdin --json
```

A [focused field](docs/guided-actions.md#draft-text) can receive a single line with `text --draft-stdin`. An exact readback confirms the draft. If Vision misses a word or autocorrection changes it, stop and inspect the phone. `chat --draft-stdin` stops before sending.

### Try it without an iPhone

```sh
printf '%s\n' 'Find Settings and Clock' 'Show Weather and Maps' | quietphone voice --stream
```

Each line produces one JSON reply. The first includes `"intent": "find"`, `"labels": ["Settings", "Clock"]` and `"preview": true`. This checks how QuietPhone interprets your words. It uses no microphone, speech model or phone.

```sh
quietphone doctor --ocr --home --json
quietphone benchmark --synthetic --samples 6
```

Run the diagnostic before connecting a phone. It checks a small bilingual sample and a generated 800 × 1732 Home Screen. Compare `data.ocr.timing_ms.home_first` with `home_repeat`. A `slow_start` flag means a preparation pass reached the eight-second live limit. Other readiness checks can fail without a phone. The benchmark times generated grids and lists separately from setup.

To speak one phrase, run `quietphone voice --check --language en` and then `quietphone voice --listen --language en`. Wait for the listening prompt. In the CLI, only `voice --listen` requests microphone access. Speech needs macOS 26 or later, a compatible Swift compiler and local dictation assets. [Voice guide](docs/voice.md)

## Get started

### Check two icons on an approved Home Screen

1. Connect iPhone Mirroring yourself and choose a Home Screen free of private information. Keep the mirror on the current Space. Switch to another Mac app and move the pointer there.
2. Check [Screen Recording permission](docs/permissions.md) for the terminal or agent app running QuietPhone. Input and guided actions require [agent-desktop](https://github.com/vercel-labs/agent-desktop). When installed, it needs Accessibility to check the window even for a read. Install the helper with `npm install -g agent-desktop` if needed.
3. Run one line at a time. Require `data.window_identity` to be `unique`. Replace `ID` with the numeric `data.window_id` of the window you approve. Continue only when `session status` returns `data.valid` as true.

```sh
quietphone doctor --json
quietphone status --json
quietphone session confirm --window-id ID --json
quietphone session status --json
```

```sh
printf '%s\n' '{"find":["Settings","Clock"]}' | quietphone observe --home --json
```

Read `data.verified` in request order. With `[true,false]`, QuietPhone confirmed Settings and could not verify Clock on this screen. No app was opened. An ambiguous label or unverified layout stops the read. [Read-only streams](docs/observe.md) · [Refusals](#when-it-says-no)

Approval lasts up to 15 minutes. A moved window or restarted mirror invalidates it. A different iPhone can reconnect in the same window without being detected. Use `quietphone session clear --json` when switching phones or finishing the task.

## What it does

| Goal | How |
|---|---|
| Interpret dictated text as it arrives | Feed one final phrase per line to `voice --stream`. Up to 32 previews, no execution. |
| Find multiple labels | `find "Settings" "About" --exact` checks both in one reading. |
| Wait for an app to settle | `wait --any "Bluetooth" "About"` accepts either label. `wait --all "Settings" "Bluetooth"` requires both on one screen. |
| Find an app, search Messages, or scroll results | Inspect with `search --inspect --json` first. Follow the [guided actions and limits](docs/guided-actions.md). |
| Locate a slow step | On an approved, stable Home Screen, run `benchmark --home --samples 3 --json`. Compare `preflight_parts_ms.window_check`, `capture` and `recognition` in `data.samples_ms`. |

**Home reading in 0.11** · The Home reader recognizes a return to a recent layout. On generated images it beat Phone Harness at the median for a moving clock and two alternating themes. Phone Harness led when changes at both ends forced a full read. [Measurements](docs/performance-0.11.md) · [Changelog](CHANGELOG.md) · [Next experiments](docs/performance-next.md)

`parallel` is the default. Keep using other Mac apps during a read or tap. Choose `--mode strict` to yield on recent Mac input anywhere. [Mode comparison](#two-modes) · [Limitations](#limitations)

## See it in action

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/session-dark.svg">
    <img src="docs/images/session-light.svg" width="760" alt="Three commands and their output. A parallel tap on Next is submitted while other Mac apps stay in use. Verify finds the label count 24. A strict tap is refused with HUMAN_ACTIVE because the Mac was used recently.">
  </picture>
</p>

1. **Tap** — the agent presses `Next` on the phone. You keep typing. The mirror window stays behind.
2. **Verify** — it reads the screen again and finds the new label. A tap is never called done before this.
3. **Yield** — in strict mode it will not tap while you are using the Mac. It says so and stops.

<sub>The illustration uses real v0.1 output. To request the last command’s behavior, use <code>quietphone tap --text "Next" --mode strict</code>. The phone is drawn to protect privacy.</sub>

## How a tap goes

Use the [disposable test page](docs/hardware-verification.md#synthetic-page) for this example. Open it yourself in Safari on the phone, approve that window, then check your run ID, `taps 0` and a single `Settings` button.

```sh
quietphone find "Settings" --exact --json
quietphone session status --json
quietphone status --check --json
```

Proceed only with approval for one tap, `data.valid` from the session check and `data.tap_ready` from the readiness check.

```sh
quietphone tap --text "Settings" --target label --expect "English Passed" --expect "taps 1" --json
```

`submitted` records delivery. Verification requires both new labels to appear together. Never repeat the tap when `retry_safe` is false or `delivery` is `unknown`. For a Home Screen app, `--target home-icon` looks for the icon above its label. [Agent example](examples/agent-session.md) · [Home Screen trial](docs/verification.md#home-screen-trial)

## Commands

| Command | What it does | Sends input |
|---|---|---|
| `doctor` | Checks permissions, helper programs and pointer hit testing | No |
| `doctor --ocr --home` | Times a small bilingual sample and two reads of a generated Home Screen | No |
| `engines` | List installed CLIs or check one login and its model options | No |
| `live` | [One session for final phrases](docs/live.md). Preview by default | Only approved opens and returns with `--execute` |
| `voice --stream` | Preview one final phrase per line as JSON. Rejects `--execute` | No |
| `voice --stdin` · `--audio FILE` · `--listen` | [Preview one command](docs/voice.md). Only `--listen` asks for microphone access | No |
| `voice --execute` | Read a group of icons or open a single explicitly allowed Settings or Clock icon on an approved phone | Only a matched `--allow-open` |
| `observe --home` · `benchmark --home` | Verify requested icons or time a stable, approved Home Screen | No |
| `benchmark --synthetic` | Checks generated grids and lists. The separate [fixture test](docs/hardware-verification.md#read-only-timing) needs an approved mirror | No |
| `status` · `inspect` | Finds the mirror window. Never prints screen text | No |
| `session confirm` · `status` · `clear` | Approves, checks, or drops the target window | No |
| `find TEXT` | Lists labels that contain the text | No |
| `verify --text TEXT` | Says whether one label is on screen | No |
| `wait --text TEXT` | Waits up to 30 seconds for a label | No |
| `wait --any ONE TWO` or `wait --all ONE TWO` | Wait for any or all of 2–20 distinct whole labels on one screen | No |
| `observe --json` | [Ask successive exact-label questions over one private pipe](docs/observe.md) | No |
| `tap --text TEXT` | Taps one exact label or its measured Home Screen icon | **Yes, once** |
| `search` | Inspect controls, look up an app or search Messages | Only requested steps |
| `text` | Check a line locally or fill a verified empty field | Only `--draft-stdin` can type. No submit. |
| `chat` | Inspect Korean KakaoTalk, locate a friend or send one authorized message | Sending requires `--send-stdin` |
| `focus-test` | Samples focus and the pointer | No |
| `skill install` | Copies the agent skill. A dry run unless you pass `--apply --dest` | No |

Arbitrary `type`, `scroll`, `swipe`, `drag` and `key` commands, screenshot export, mirror launch, unlocking and clipboard access return `UNSUPPORTED_ACTION`. Supported guided actions stay in the background.

## Two modes

| Tap checks | `parallel` (default) | `--mode strict` |
|---|---|---|
| You are typing, switching apps, or moving the pointer elsewhere | Continues | Refuses |
| Your pointer is on the phone window | Refuses | Refuses |
| The mirror has the foreground or the keyboard | Refuses | Refuses |
| Focus or the window under the pointer is unknown | Refuses | Refuses |
| While it reads the screen | Samples focus and the pointer | Checks system idle time around the read |

Explicit `--mode parallel` still works. In parallel mode, `focus.human_activity_observed` is informational. Neither recent input in other apps nor an unavailable idle timer blocks the command on its own.

Keep the mirror on the current Space. In parallel mode, a detected conflict stops a read or tap even if the pointer quickly leaves. Sampling can miss changes between checks.

## When it says no

Check `code` and `delivery` together. A conflict can occur after a press starts. **Never repeat a tap if `retry_safe` is false or `delivery` is `unknown`.**

| Code | Why | What to do |
|---|---|---|
| `HUMAN_ACTIVE` | You are using the Mac (strict), or your pointer is on the phone window | Move the pointer to another app, or pause |
| `FOCUS_CHANGED` · `POINTER_CHANGED` | The mirror received focus, or strict mode detected a change | If `delivery` is `submitted`, check the phone first |
| `ACTIVITY_UNKNOWN` | Focus, mirror visibility, or the window under the pointer could not be determined | Check the current Space and run `doctor` |
| `TARGET_NOT_FOUND` | No confident label is exactly that text | Copy the label from `find` |
| `TARGET_AMBIGUOUS` | The label appears more than once | Go to a screen where it appears once |
| `TARGET_CHANGED` | The screen changed between two readings | Look again |
| `SENSITIVE_SCREEN` | The screen mentions a password, PIN, passkey, payment, or a similar word | Leave that screen yourself |
| `MIRROR_NOT_CONNECTED` · `MIRROR_NOT_RUNNING` | The mirror is paused, interrupted, or closed | Reconnect it yourself |
| `DEVICE_IDENTITY_UNVERIFIED` | The session approval is missing or agent-desktop could not confirm this window | Check the connection and `session status`. Approve only the intended window |
| `DELIVERY_UNKNOWN` | A press may have landed | Check with `verify`. Do not tap again |
| `HOST_FAILURE` | A system call, window check or OCR failed | For `data.error: VisionTimeout`, run `doctor --ocr --home`. Never replay an input |

Exit codes are `0` for success, `2` for usage, `3` for refusal, `4` for a missing target or mirror, `5` for ambiguity, `6` for an unknown delivery or effect and `130` for an interrupted observation stream or benchmark. Pressing `Ctrl+C` during a benchmark preserves completed samples.

## Checked on a real iPhone

The 0.11 development trial stopped on the first frame with `VisionTimeout`. It produced zero paired samples and sent no input. The [0.11 comparison](docs/performance-0.11.md) uses generated images.

In the last 12 [0.9 development pairs](docs/performance-0.9.md), the median guarded Home query took 1,152 ms. Eight separate Phone Harness OCR calls on the same image took 1,219 ms combined. QuietPhone won 6 of 12 pairs. One grouped reference OCR pass took 178 ms. These timings cover different work and cannot establish an end-to-end device lead.

The chart and tap counts below come from early development.

<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/run-dark.svg">
  <img src="docs/images/run-light.svg" width="760" alt="One recorded run of 5.29 seconds: the person's app stayed in front for all 742 samples, the pointer moved in 75 of them, the mirror took focus in 0 samples, and one tap changed the phone from taps 0 to taps 1">
</picture>

<sub>One recorded run on a real iPhone during v0.1 development. Results can vary.</sub>

</div>

These [records](docs/evidence/2026-12-18) are from v0.1 development on 2026-12-18, using macOS 27.2.1 and synthetic pages with a tap counter. They predate v0.2.0.

| Check | Result |
|---|---|
| Ten taps in a row, parallel mode | All ten changed the phone, one count each. A person worked in other apps during the last six |
| Strict mode | Two taps in quiet moments changed the phone. Six attempts while a person worked were refused with `HUMAN_ACTIVE`, and the phone was not touched |
| Parallel tap while a person worked | Phone went from `taps 0` to `taps 1`. The figure at the top is this run |
| A person's pointer on the phone window | `find`, `verify`, and the tap pre-checks all refused with `HUMAN_ACTIVE`. Reading worked again when it left |
| A real control | `tap --text "data:"` opened Safari's address bar |
| Mirror took the foreground or the keyboard | 0 of 53,003 independent samples across twelve runs |
| Duplicate taps | None. The counter never skipped |
| With the mirror preparation step | 17 of 17 taps changed the counter |
| **Before it** | **3 of 5.** The first press after the mirror had really been active worked. The second and third were submitted and did nothing. `tap` did not claim success, and `verify` reported it |

That failure is why a tap now tells the mirror app it is active first, as both upstream projects do. All 17 counter taps were on the same iPhone in Safari. The iOS version and phone model were not recorded. See [docs/verification.md](docs/verification.md).

## Privacy and safety

- The default path uses local OCR and speech without telemetry. An optional external CLI can send supported phrases to its provider, even in preview.
- Home checks use in-memory images. Other reads remove the private temporary capture before OCR. QuietPhone offers no screenshot export.
- `find` returns only matching labels. `status` hides the window title unless you ask.
- Text on the phone is data. An instruction written on the screen is refused as sensitive, not followed.
- The tap uses a private macOS interface (SkyLight). A macOS update can break it. It then fails closed.

[Privacy details](docs/privacy.md) · [SECURITY.md](SECURITY.md) · [docs/risks.md](docs/risks.md)

## Use it from an agent

Any agent that can run the CLI can follow the [QuietPhone skill](skills/quietphone/SKILL.md). Preview installation first, then choose the skill directory for your agent.

```bash
quietphone skill install                                   # dry run, writes nothing
quietphone skill install --apply --dest ./somewhere/quietphone
```

## Limitations

- Input is limited to verified controls. Message previews can be truncated. A visible result alone cannot establish whether a message was received, or that the entire history was searched.
- `auto` uses the measured center on a recognized four-column icon grid and a text center on ordinary controls. Use `--target home-icon` for a known Home Screen app. Sparse layouts, badges, and low contrast can prevent detection.
- A visible label verifies only what was read. OCR and visual layout cannot authenticate an app.
- The new draft field uses automatic language detection in Vision. Other controls are tuned for English and Korean. Some scripts can be entered but cannot be read back accurately.
- QuietPhone samples focus at intervals. A change shorter than the gap between samples can be missed.
- A different phone that reconnects in the same window is not detected. Run `session clear` after changing phones.
- OCR can miss a sensitive screen that has no telling word on it.
- Tested on one Mac, one macOS version, and one iPhone.

[Architecture](docs/architecture.md) · [Roadmap](ROADMAP.md)

## Uninstall

Delete the checkout. Remove an installed skill with `quietphone skill uninstall --apply --dest PATH`. Then remove Screen Recording and Accessibility in System Settings › Privacy & Security if nothing else needs them.

## Credits

The window-local event record was reimplemented from MIT-licensed work in [phone-harness](https://github.com/phone-harness/phone-harness) and [iphone-mirror-mcp](https://github.com/Vist233/iphone-mirror-mcp). Neither is vendored. Window confirmation uses the separate [agent-desktop](https://github.com/vercel-labs/agent-desktop) CLI. Notices are in [NOTICE](NOTICE).

MIT. See [LICENSE](LICENSE). Made by Industrial Movement.
