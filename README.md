# QuietPhone

Your Mac stays yours. Your agent gets an iPhone.

QuietPhone lets a local AI agent read and tap a manually connected iPhone Mirroring window without activating that window, moving the pointer, or taking over the keyboard. If an action cannot be done that way, QuietPhone refuses it.

```text
Editor stays in front                 iPhone Mirroring stays back
user keeps typing                     strict mode waits until the Mac is idle
                                      parallel mode is experimental
user points at the phone window       both modes stop and do not tap
```

This drawing describes the intended behavior. It is not a recording. The default mode is strict. Parallel mode has not been hardware-verified.

## The problem

Desktop agents that drive iPhone Mirroring often activate its window, steal focus, and move the pointer. That interrupts the person using the Mac. QuietPhone is a small command-line tool for the case where the person and the agent share one Mac.

## Quick start

The verified install is a local checkout with [uv](https://docs.astral.sh/uv/) and Python 3.12. `pipx` and Homebrew installs are not implemented.

```bash
UV_PYTHON_INSTALL_DIR="$PWD/.uv-python" uv python install 3.12
UV_PYTHON_INSTALL_DIR="$PWD/.uv-python" uv sync --all-groups --python 3.12
uv run quietphone doctor
uv run quietphone capabilities
```

The interpreter must live under `.uv-python/` in this checkout, not under `/tmp`. Details are in `docs/installation.md`.

Open iPhone Mirroring yourself and connect the phone. QuietPhone will not launch it.

```bash
uv run quietphone status
uv run quietphone session confirm
uv run quietphone find "Settings"
uv run quietphone tap --text "Settings"
uv run quietphone tap --text "Settings" --mode parallel
uv run quietphone verify --text "General"
```

`--mode` is `strict` or `parallel`. Omitting it selects strict.

`session confirm` records the current window id for this session. It does not read a phone model from the window title. `tap` also requires agent-desktop to confirm that same window. If either check is missing, the tap is refused.

Add `--json` for a stable result object. `tap` can return `delivery: submitted` with `effect: unverified`. Submission is not proof the phone changed. A change seen while the click is in flight returns `delivery: unknown` and is not sent again.

## Agent integration

The tool is the integration. Grok, Claude Code, Codex, Cursor, and other agents can run the same commands. A portable skill lives at `skills/quietphone/SKILL.md`.

```bash
uv run quietphone skill install
uv run quietphone skill install --apply --dest ./somewhere/quietphone
```

The first command writes nothing. This repository does not install the skill into a global agent directory.

## Focus protection

Before a tap, QuietPhone checks the mirror process, one portrait window, an agent-desktop snapshot of that window, an explicit session target, and permissions. Strict mode also requires 1.5 seconds without keyboard or pointer input, a stable foreground app, and a stable pointer. Parallel mode does not use that global idle timer. It asks AppKit which window is topmost under the pointer, in the same coordinate space as the mouse. A rectangle around the phone is not enough, because another window can cover it.

Parallel mode refuses when the mirror is frontmost, when its process has the keyboard, when the topmost window is the mirror, when the mirror is off the current Space, or when that judgment fails. Other apps may be typed in, scrolled, and switched. Parallel mode is experimental. A host that cannot hit-test returns `ACTIVITY_UNKNOWN`.

The label is read again immediately before posting. A fixture tap is read once more after the focus wait, and the window, session, and activity rule are checked again with no extra sleep. It samples focus several times before the post and once between mouse-down and mouse-up. It posts that pair to the window id only. It does not call the private API that brings a process to the front, move the pointer, or use the clipboard.

Samples are spaced, not continuous. Changes between samples can be missed. `sampling_is_not_a_guarantee` is always true. A gesture that already started is not repeated. `foreground_preserved` and `pointer_unchanged_at_samples` stay in the report. In parallel mode they are observations. `conflict_detected`, `mirror_received_system_focus`, and `attribution_unknown` are failures.

## Supported in v0.1.0

`doctor`, `status`, `inspect`, `permissions`, `capabilities`, `find`, `verify`, `wait`, `session confirm`, `session status`, `session clear`, `tap --text`, `focus-test`, and dry-run skill install.

Refused, with `UNSUPPORTED_ACTION` rather than a fake success: typing, scrolling, swiping, dragging, key presses, screenshots, launching the mirror, unlocking the phone, and clipboard use.

## Compatibility

Developed against Python 3.12 on Apple silicon and one macOS 27 host. Earlier macOS versions, Intel Macs, and other iPhones are untested. The background tap depends on a private SkyLight interface that can change. See `docs/compatibility.md`.

## Privacy

No telemetry, no cloud OCR, and no model API key. Captures are processed in a private temporary directory and deleted before the command returns. `find` returns matching labels only. Phone text is untrusted data and is never executed. See `docs/privacy.md`.

## Limitations

- A tap's phone-side effect is unverified until a later `verify` or `wait`.
- `window_identity` and `device_identity` are different. A unique window is not a confirmed phone, and a title is not a model. `device_model` stays `unverified`.
- Input requires both `quietphone session confirm` and a confirmed agent-desktop snapshot. The approval expires after 15 minutes and is dropped when the window, mirror process launch, or mirror generation changes. `session status` reports that. `session clear` deletes it.
- `tap` and `doctor` share one input-dependency check. Missing Accessibility submits nothing.
- `doctor` separates `observation_ready`, `input_ready`, and `device_verified`. `ready` means the input dependencies are present. It does not mean a phone was verified.
- Empty OCR refuses the tap. A label that moves or becomes ambiguous on the second read returns `TARGET_CHANGED`.
- Focus samples can miss changes between samples. The last check and the mouse-down are still two steps.
- `--mode parallel` is experimental. The default stays strict until a real parallel tap is hardware-verified.
- Real-device evidence is not in this repository yet. See `docs/hardware-verification.md`.

## Upstream

Window-local event records were reimplemented from MIT-licensed work in [phone-harness](https://github.com/phone-harness/phone-harness) and [iphone-mirror-mcp](https://github.com/Vist233/iphone-mirror-mcp). QuietPhone does not vendor those projects. Optional headless checks use the separate [agent-desktop](https://github.com/vercel-labs/agent-desktop) CLI when it is on `PATH`. Notices are in `NOTICE`.

## License

MIT. See `LICENSE`.
