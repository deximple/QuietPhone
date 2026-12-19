<div align="center">

<img src="docs/images/icon.svg" width="112" height="112" alt="">

# QuietPhone

**Your Mac stays yours. Your agent gets an iPhone.**

A command-line tool that lets a local AI agent read and tap an iPhone through iPhone Mirroring,
while you keep typing in another app. If it cannot do that without disturbing you, it refuses.

[![CI](https://img.shields.io/github/actions/workflow/status/deximple/QuietPhone/test.yml?branch=main&style=flat-square&label=CI)](https://github.com/deximple/QuietPhone/actions/workflows/test.yml)
![Status: alpha](https://img.shields.io/badge/status-alpha-111?style=flat-square)
![macOS 27 tested](https://img.shields.io/badge/macOS-27%20tested-111?style=flat-square&logo=apple&logoColor=white)
![Python 3.12](https://img.shields.io/badge/Python-3.12-111?style=flat-square&logo=python&logoColor=white)
[![License: MIT](https://img.shields.io/badge/license-MIT-111?style=flat-square)](LICENSE)

**English** · [한국어](README.ko.md) · [日本語](README.ja.md) · [简体中文](README.zh-Hans.md) · [Español](README.es.md)

<a href="#install"><img src="https://img.shields.io/badge/Get%20started-Install%20QuietPhone-0A84FF?style=for-the-badge&logo=apple&logoColor=white" alt="Get started: install QuietPhone"></a>

<br>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/run-dark.svg">
  <img src="docs/images/run-light.svg" width="760" alt="One recorded run of 5.29 seconds: the person's app stayed in front for all 742 samples, the pointer moved in 75 of them, the mirror took focus in 0 samples, and one tap changed the phone from taps 0 to taps 1">
</picture>

<sub>One recorded run on a real iPhone during v0.1 development. Results can vary.</sub>

</div>

---

**Contents** —
[What it does](#what-it-does) ·
[See it in action](#see-it-in-action) ·
[How a tap goes](#how-a-tap-goes) ·
[Install](#install) ·
[Get started](#get-started) ·
[Commands](#commands) ·
[Two modes](#two-modes) ·
[When it says no](#when-it-says-no) ·
[Checked on a real iPhone](#checked-on-a-real-iphone) ·
[Privacy](#privacy-and-safety) ·
[Agents](#use-it-from-an-agent) ·
[Limitations](#limitations) ·
[Uninstall](#uninstall) ·
[Credits](#credits)

## What it does

**v0.9.0 alpha** · Preview a Korean or English command on your Mac. This example checks the plan without opening the microphone or connecting to a phone.

```sh
printf '%s\n' 'find Settings and Clock' | uv run --locked quietphone voice --stdin
```

For one spoken preview, use `voice --listen --language en` on a Mac with the English dictation model. For several app checks on an approved Home Screen, `observe --home` returns one verification flag per requested label. The [paired study](docs/performance-0.9.md) shows where this saved time and where the window checks still dominate. [Voice commands](docs/voice.md) · [Home Screen protocol](docs/observe.md#home-screen) · [Next experiments](docs/performance-next.md)

**v0.8.0 alpha** · Try `uv run --locked quietphone benchmark --synthetic --samples 6` on a Mac without connecting a phone. The test alternates a Korean home icon and an English settings row, then reports the first read and the distribution of subsequent reads. [Measurements and limitations](docs/performance-0.8.md)

For a series of reads, keep `quietphone observe --json` open. Ask the next question after each response. Each request checks the same mirror again and takes a fresh capture. [Client example](docs/observe.md) · [Four-read comparison](docs/performance-0.6.md)

**v0.5.0** · Check several labels in one read-only wait. Use `wait --any "Bluetooth" "About"` for alternative destinations or `wait --all "Settings" "Bluetooth"` when both must appear together. Each poll checks one fresh screen. [Measurements and limits](docs/performance-0.5.md) · [Next experiments](docs/performance-next.md)

**v0.4.0** · While waiting for a change, QuietPhone skips redundant OCR on identical fresh captures. Check `data.ocr_reused` in a JSON wait result. [Reader measurements](docs/performance.md) · [Next milestones](docs/performance-next.md)

**Guided actions in v0.3.0** · Check the current screen with `quietphone search --inspect --json`. A single approved command can look up a named app in iPhone Spotlight, or enter a Messages query and scroll through overlapping results. The Korean KakaoTalk and room controls are experimental. [See how to use them and what has been verified](docs/guided-actions.md).

**v0.3.0 can tap a labeled Home Screen icon and check where the app opened in one command.** After approving the window and confirming the target with `find --exact`, use this example only when either destination is expected.

```bash
uv run quietphone tap --text "Settings" --target home-icon --expect-any "Bluetooth" "About" --json
```

An app can reopen on a previous page. QuietPhone checks for the same new exact label on two consecutive readings, with one tap in total. `data.verification.matched` reports which destination appeared. See the [agent example](examples/agent-session.md) and [device test](docs/verification.md#home-screen-trial).

**Since v0.2.0** — `find`, `tap`, `verify`, and `wait` run in `parallel` by default. Keep typing, scrolling, or switching between other Mac apps. Add `--mode strict` to each command to keep the previous behavior.

| | |
|---|---|
| **Taps in the background** | Sends one positioned press to the mirror window by its window id. It does not bring the window forward, move your pointer, type on your keyboard, or use your clipboard. |
| **Yields to you** | Before pressing, it checks whether the mirror is frontmost, has keyboard focus, or is under your pointer. Any of these blocks the tap. |
| **Presses only what you named** | `tap --text "Allow"` needs a label that is exactly "Allow". It will not press "Don't Allow". Two matches are refused, not guessed. |
| **Separates delivery from effect** | `submitted` means the tap was sent. Use `verify` to check what changed on the phone. QuietPhone never replays a tap if delivery is uncertain. |
| **Stays on your Mac** | On-device OCR. No cloud, no telemetry, no model API key. Captures are deleted before the command returns. |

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

<sub>The illustration uses real v0.1 output. To request the last command’s behavior in v0.2, use <code>quietphone tap --text "Next" --mode strict</code>. The phone is drawn to protect privacy.</sub>

## How a tap goes

1. **Look** — `quietphone find "Settings" --json` captures only the mirror window and returns matching labels. In this example, `Settings` is a button on a test page.
2. **Check** — before a tap, QuietPhone checks the approved window, looks for sensitive text, and checks for conflicts with your use of the mirror.
3. **Tap** — it tells the mirror app it is active, presses once, and releases it. It samples the foreground app, keyboard focus, and pointer before, during, and after the tap.
4. **Verify** — `quietphone verify --text "English Passed"` reads the test page again and checks for the new label.

You approve the window first with `session confirm`. The approval lasts 15 minutes and ends if the window moves or the mirror restarts.

## Install

**Requirements:** a Mac that runs iPhone Mirroring, [uv](https://docs.astral.sh/uv/), and Python 3.12. Developed and tested on macOS 27 on Apple silicon.

```bash
git clone https://github.com/deximple/QuietPhone.git
cd QuietPhone
UV_PYTHON_INSTALL_DIR="$PWD/.uv-python" uv python install 3.12
UV_PYTHON_INSTALL_DIR="$PWD/.uv-python" uv sync --all-groups --python 3.12
npm install -g agent-desktop
uv run quietphone doctor
```

- [agent-desktop](https://github.com/vercel-labs/agent-desktop) is a separate program required for input and guided actions. Ordinary label reads can run without it.
- macOS asks for **Screen Recording** and **Accessibility**. They belong to the app that runs the command, such as your terminal or agent app, not to Python. See [docs/permissions.md](docs/permissions.md).
- `pipx` and Homebrew installs do not exist yet.

## Get started

Open iPhone Mirroring yourself and connect the phone. QuietPhone will not launch it, reconnect it, or unlock it.

Open the [synthetic test page](docs/hardware-verification.md#synthetic-page) in Safari on the phone. Leave another Mac app in front and keep your pointer off the mirror. Run one line at a time and check each result. Tap only if the page shows your run ID, `taps 0`, and one `Settings` button.

```bash
uv run quietphone status --json                  # is there exactly one mirror window?
uv run quietphone session confirm --json         # approve that window for 15 minutes
uv run quietphone find "Settings" --exact --json  # check the matching label
uv run quietphone session status --json          # require data.valid to be true
uv run quietphone tap --text "Settings" --target label --expect "English Passed" --expect "taps 1" --json
```

Repeat `--expect` to require all labels together. Each must be absent before the tap. A submitted tap with `effect: unverified` must never be repeated. Use `verify --exact` or `wait --exact` for a read-only follow-up. The optional `--timeout` for a tap applies only to verification and defaults to 5 seconds.

Run `quietphone skill` for the installed guide. `status --check` tests readiness without a phone capture. `find "Settings" "About" --exact` searches both labels in one reading.

## Commands

| Command | What it does | Sends input |
|---|---|---|
| `doctor` | Checks permissions, helper programs and pointer hit testing | No |
| `doctor --ocr` | Times first and repeated Korean and English recognition on a generated image | No |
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
| `HOST_FAILURE` | A system call, window check or OCR failed | For `data.error: VisionTimeout`, run `doctor --ocr`. Never replay an input |

Exit codes are `0` for success, `2` for usage, `3` for refusal, `4` for a missing target or mirror, `5` for ambiguity, `6` for an unknown delivery or effect and `130` for an interrupted observation stream or benchmark. Pressing `Ctrl+C` during a benchmark preserves completed samples.

## Checked on a real iPhone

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

- No network requests, telemetry, or model API key. OCR runs on the Mac.
- A capture lives in a private temporary folder and is deleted before the command returns. There is no screenshot command.
- `find` returns only matching labels. `status` hides the window title unless you ask.
- Text on the phone is data. An instruction written on the screen is refused as sensitive, not followed.
- The tap uses a private macOS interface (SkyLight). A macOS update can break it. It then fails closed.

Details: [docs/privacy.md](docs/privacy.md) · [SECURITY.md](SECURITY.md) · [docs/risks.md](docs/risks.md)

## Use it from an agent

The command line is the integration. Any agent that can run a command can use it, and the rules it must follow are in one file: [skills/quietphone/SKILL.md](skills/quietphone/SKILL.md).

```bash
uv run quietphone skill install                                   # dry run, writes nothing
uv run quietphone skill install --apply --dest ./somewhere/quietphone
```

## Limitations

- Input is limited to verified controls. Message previews can be truncated. A visible result alone cannot establish whether a message was received, or that the entire history was searched.
- `auto` uses the measured center on a recognized four-column icon grid and a text center on ordinary controls. Use `--target home-icon` for a known Home Screen app. Sparse layouts, badges, and low contrast can prevent detection.
- A visible label verifies only what was read. OCR and visual layout cannot authenticate an app.
- Screen text is read as English and Korean. Labels in other languages have not been tried and may not be found.
- Focus is sampled, not watched continuously. A change shorter than the gap between samples can be missed.
- A different phone that reconnects in the same window is not detected. Run `session clear` after changing phones.
- OCR can miss a sensitive screen that has no telling word on it.
- Tested on one Mac, one macOS version, and one iPhone.

How it is built: [docs/architecture.md](docs/architecture.md) · What is planned: [ROADMAP.md](ROADMAP.md)

## Uninstall

Delete the checkout. Remove an installed skill with `quietphone skill uninstall --apply --dest PATH`. Then remove Screen Recording and Accessibility in System Settings › Privacy & Security if nothing else needs them.

## Credits

The window-local event record was reimplemented from MIT-licensed work in [phone-harness](https://github.com/phone-harness/phone-harness) and [iphone-mirror-mcp](https://github.com/Vist233/iphone-mirror-mcp). Neither is vendored. Window confirmation uses the separate [agent-desktop](https://github.com/vercel-labs/agent-desktop) CLI. Notices are in [NOTICE](NOTICE).

MIT. See [LICENSE](LICENSE). Made by Industrial Movement.
