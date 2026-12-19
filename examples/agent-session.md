# Agent session

Have the person connect iPhone Mirroring and open the [synthetic page](../docs/hardware-verification.md#synthetic-page) first. `Settings` below is a button on that page. An ordinary tap presses the center of the text. A Home Screen label can sit outside the icon’s touch area.

Run one command at a time. Check that `doctor` reports `input_ready`, that the mirror window is unique, and that the person accepts it. Confirm the page shows the expected run ID, `taps 0`, and one `Settings` button. Require `data.valid` from `session status` before the tap.

```bash
uv run quietphone doctor --json
uv run quietphone status --json
uv run quietphone capabilities --json
uv run quietphone session confirm --json   # only after the person accepts this window
uv run quietphone find "Settings" --json
uv run quietphone session status --json
uv run quietphone tap --text "Settings" --json
uv run quietphone verify --text "English Passed" --json
uv run quietphone verify --text "taps 1" --json
```

By default, `find`, `tap`, `verify`, and `wait` use `parallel`. Activity in other apps can set `focus.human_activity_observed` without blocking a command. The mirror must stay on the current Space, out of focus and away from the pointer. To yield to any Mac activity, pass `--mode strict` on each command.

Stop input if `ok` is false. Never resend a tap if `retry_safe` is false or `delivery` is `unknown`. Only use `verify` or `wait` to check for the expected change. Do not replace a refusal with a desktop click.
