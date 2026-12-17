# QuietPhone

Your Mac stays yours. Your agent gets an iPhone.

QuietPhone lets a local AI agent read and tap a manually connected iPhone Mirroring window without activating that window, moving the pointer, or taking over the keyboard. If an action cannot be done that way, QuietPhone refuses it.

```text
Editor stays in front                 iPhone Mirroring stays back
user keeps typing                     agent reads one label
                                      agent taps only while the Mac is idle
user moves the pointer                agent stops and does not tap again
```

This drawing describes the intended behavior. It is not a recording, and v0.1.0 has not been hardware-verified in the public tree.

## The problem

Desktop agents that drive iPhone Mirroring often activate its window, steal focus, and move the pointer. That interrupts the person using the Mac. QuietPhone is a small command-line tool for the case where the person and the agent share one Mac.

## Quick start

The verified install is a local checkout with [uv](https://docs.astral.sh/uv/) and Python 3.12. `pipx` and Homebrew installs are not implemented.

```bash
uv sync
uv run quietphone doctor
uv run quietphone capabilities
```

Open iPhone Mirroring yourself and connect the phone. QuietPhone will not launch it.

```bash
uv run quietphone status
uv run quietphone find "Settings"
uv run quietphone tap --text "Settings"
uv run quietphone verify --text "General"
```

Add `--json` for a stable result object. `tap` can return `delivery: submitted` with `effect: unverified`. Submission is not proof the phone changed.

## Agent integration

The tool is the integration. Grok, Claude Code, Codex, Cursor, and other agents can run the same commands. A portable skill lives at `skills/quietphone/SKILL.md`.

```bash
uv run quietphone skill install
uv run quietphone skill install --apply --dest ./somewhere/quietphone
```

The first command writes nothing. This repository does not install the skill into a global agent directory.

## Focus protection

Before a tap, QuietPhone checks the mirror process, a single portrait window, a specific window title, permissions, recent human input, foreground ownership, pointer position, and a unique on-screen label. It posts a window-local mouse-down and mouse-up. It does not call the private API that brings a process to the front, and it has no foreground fallback.

Sampled focus is evidence. The result field `sampling_is_not_a_guarantee` is always true.

## Supported in v0.1.0

`doctor`, `status`, `inspect`, `permissions`, `capabilities`, `find`, `verify`, `wait`, `tap --text`, `focus-test`, and dry-run skill install.

Refused, with `UNSUPPORTED_ACTION` rather than a fake success: typing, scrolling, swiping, dragging, key presses, screenshots, launching the mirror, unlocking the phone, and clipboard use.

## Compatibility

Developed against Python 3.12 on Apple silicon and one macOS 27 host. Earlier macOS versions, Intel Macs, and other iPhones are untested. The background tap depends on a private SkyLight interface that can change. See `docs/compatibility.md`.

## Privacy

No telemetry, no cloud OCR, and no model API key. Captures are processed in a private temporary directory and deleted before the command returns. `find` returns matching labels only. Phone text is untrusted data and is never executed. See `docs/privacy.md`.

## Limitations

- A tap's phone-side effect is unverified until a later `verify` or `wait`.
- Device identity is the window title. Size is not treated as identity.
- Empty OCR refuses sensitive-screen policy instead of allowing a coordinate tap.
- Keyboard and foreground samples can miss changes between samples.
- Real-device evidence is not in this repository yet. See `docs/hardware-verification.md`.

## Upstream

Window-local event records were reimplemented from MIT-licensed work in [phone-harness](https://github.com/phone-harness/phone-harness) and [iphone-mirror-mcp](https://github.com/Vist233/iphone-mirror-mcp). QuietPhone does not vendor those projects. Optional headless checks use the separate [agent-desktop](https://github.com/vercel-labs/agent-desktop) CLI when it is on `PATH`. Notices are in `NOTICE`.

## License

MIT. See `LICENSE`.
