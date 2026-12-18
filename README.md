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

<sub>This is a measurement, not a mock-up. It is drawn from one recorded run on a real iPhone. One run is not a success rate.</sub>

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

| | |
|---|---|
| **Taps in the background** | Sends one positioned press to the mirror window by its window id. It does not bring the window forward, move your pointer, type on your keyboard, or use your clipboard. |
| **Yields to you** | If the mirror has the foreground or the keyboard, or your pointer is on the phone window, it stops and sends nothing. |
| **Presses only what you named** | `tap --text "Allow"` needs a label that is exactly "Allow". It will not press "Don't Allow". Two matches are refused, not guessed. |
| **Says what it knows** | A tap is `submitted`, not "done". Whether the phone changed is a separate `verify`. Unknown delivery is reported as unknown and never sent twice. |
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

<sub>The commands and output are real. The phone is drawn, not photographed: no screenshot of a real phone is kept.</sub>

## How a tap goes

1. **Look** — `quietphone find "Settings"` captures only the mirror window and returns the labels that match. Nothing else on the screen is returned.
2. **Check** — before any input it confirms one mirror window, your approval of that window, a harmless screen, and that you are not using the phone.
3. **Tap** — it tells the mirror app it is active, presses once, and tells it it is inactive again. Your front app and keyboard do not change, and that is checked before, during, and after.
4. **Verify** — `quietphone verify --text "General"` reads the screen again and tells you whether the change is there.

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

- [agent-desktop](https://github.com/vercel-labs/agent-desktop) is a separate program that confirms the window. A tap needs it. Reading does not.
- macOS asks for **Screen Recording** and **Accessibility**. They belong to the app that runs the command, such as your terminal or agent app, not to Python. See [docs/permissions.md](docs/permissions.md).
- `pipx` and Homebrew installs do not exist yet.

## Get started

Open iPhone Mirroring yourself and connect the phone. QuietPhone will not launch it, reconnect it, or unlock it.

```bash
uv run quietphone status                      # is there exactly one mirror window?
uv run quietphone session confirm             # approve that window for 15 minutes
uv run quietphone find "Settings"             # read
uv run quietphone tap --text "Settings"       # tap, strict mode
uv run quietphone verify --text "General"     # did the phone change?
```

Add `--json` to any command for a stable result object. Add `--mode parallel` to keep working in other apps while it runs.

## Commands

| Command | What it does | Sends input |
|---|---|---|
| `doctor` | Checks the Mac: permissions, helper programs, the pointer hit test | No |
| `status` · `inspect` | Finds the mirror window. Never prints screen text | No |
| `session confirm` · `status` · `clear` | Approves, checks, or drops the target window | No |
| `find TEXT` | Lists labels that contain the text | No |
| `verify --text TEXT` | Says whether one label is on screen | No |
| `wait --text TEXT` | Waits up to 30 seconds for a label | No |
| `tap --text TEXT` | Presses the one label that is exactly this text | **Yes, once** |
| `focus-test` | Samples focus and the pointer | No |
| `skill install` | Copies the agent skill. A dry run unless you pass `--apply --dest` | No |

Typing, scrolling, swiping, dragging, key presses, screenshots, launching the mirror, unlocking, and the clipboard return `UNSUPPORTED_ACTION`. They are not faked and there is no foreground fallback.

## Two modes

| | `strict` (default) | `parallel` (experimental) |
|---|---|---|
| You are typing or moving the pointer in another app | Refuses | Continues |
| Your pointer is on the phone window | Refuses | Refuses |
| The mirror has the foreground or the keyboard | Refuses | Refuses |
| It cannot tell which window is under the pointer | Refuses | Refuses |
| While it reads the screen | Uses the system idle time | Samples focus and the pointer about every 40 ms |

A conflict seen once during a command stays for that command. Samples have gaps, so every result carries `sampling_is_not_a_guarantee: true`.

## When it says no

A refusal always has a `code`. Nothing is sent unless the table says otherwise.

| Code | Why | What to do |
|---|---|---|
| `HUMAN_ACTIVE` | You are using the Mac (strict), or your pointer is on the phone window | Move the pointer to another app, or pause |
| `FOCUS_CHANGED` · `POINTER_CHANGED` | Focus or the pointer changed during the checks | Look again. If `delivery` is `submitted`, check the phone first |
| `ACTIVITY_UNKNOWN` | It could not tell which window is under the pointer | Run `doctor` |
| `TARGET_NOT_FOUND` | No confident label is exactly that text | Copy the label from `find` |
| `TARGET_AMBIGUOUS` | The label appears more than once | Go to a screen where it appears once |
| `TARGET_CHANGED` | The screen changed between two readings | Look again |
| `SENSITIVE_SCREEN` | The screen mentions a password, PIN, passkey, payment, or a similar word | Leave that screen yourself |
| `MIRROR_NOT_CONNECTED` · `MIRROR_NOT_RUNNING` | The mirror is paused, interrupted, or closed | Reconnect it yourself |
| `DEVICE_IDENTITY_UNVERIFIED` | No current approval for this window | `session confirm` |
| `DELIVERY_UNKNOWN` | A press may have landed. **This is the one case where input may have been sent** | `verify` before anything else. Do not tap again |
| `HOST_FAILURE` | A macOS call or agent-desktop failed | Run `doctor` |

Exit codes: `0` done, `2` usage, `3` refused, `4` not found or no mirror, `5` ambiguous, `6` delivery or effect unknown.

## Checked on a real iPhone

On 2026-12-18, on macOS 27.2.1, against synthetic pages with a tap counter. The records are in [docs/evidence](docs/evidence/2026-12-18).

| Check | Result |
|---|---|
| Ten taps in a row, parallel mode | All ten changed the phone, one count each. A person worked in other apps during the last six |
| Strict mode | Two taps in quiet moments changed the phone. Six attempts while a person worked were refused with `HUMAN_ACTIVE`, and the phone was not touched |
| Parallel tap while a person worked | Phone went from `taps 0` to `taps 1`. The figure at the top is this run |
| A person's pointer on the phone window | `find`, `verify`, and the tap pre-checks all refused with `HUMAN_ACTIVE`. Reading worked again when it left |
| A real control | `tap --text "data:"` opened Safari's address bar |
| Mirror took the foreground or the keyboard | 0 of 53,003 independent samples across twelve runs |
| Duplicate taps | None. The counter never skipped |
| With the current tap sequence | 17 of 17 taps changed the counter |
| **Before it** | **3 of 5.** The first press after the mirror had really been active worked. The second and third were submitted and did nothing. `tap` did not claim success, and `verify` reported it |

That failure is why a tap now tells the mirror app it is active first, as both upstream projects do. Seventeen taps on one phone are not a success rate. Only synthetic test pages in Safari were tapped, not real apps. The iOS version and phone model were not recorded. See [docs/verification.md](docs/verification.md).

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

- One gesture: a tap on a text label. No typing, scrolling, or icon-only buttons.
- A tap can be submitted and have no effect. Always `verify`.
- Only synthetic test pages in Safari have been tapped on a real phone. Real apps have not.
- Screen text is read as English and Korean. Labels in other languages have not been tried and may not be found.
- Parallel mode is experimental. Strict is the default.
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
