# One tap, one result

Have the person open iPhone Mirroring, connect their phone, and leave the mirror on the current Space behind a different app. Keep the pointer off the mirror. Run one command at a time and check its result.

```bash
uv run quietphone skill
uv run quietphone doctor --json
uv run quietphone status --json
uv run quietphone capabilities --json
uv run quietphone session status --json
```

Check `input_ready` and a unique window. If the person approves this window and the session is missing, use `uv run quietphone session confirm --window-id ID --json` with the accepted numeric ID. An unexpired session does not authorize an unrelated task. Do not silently approve a changed window. To diagnose a refusal, `uv run quietphone status --check --json` tests the input preflight without reading the phone.

## Open an app with a known destination

Choose only labels specific to the intended outcome. For an English Home Screen with a visible Settings icon, the app might show its start page or restore About. This example accepts either.

```bash
uv run quietphone find "Settings" "Bluetooth" "About" --exact --json
```

Require `data.counts` to be `[1, 0, 0]` and the one match to have `target: home-icon`. If a destination is already visible, inspect that result before considering input. Check that session status still reports `data.valid: true`. Send only the action the person authorized.

```bash
uv run quietphone session status --json
uv run quietphone tap --text "Settings" --target home-icon --expect-any "Bluetooth" "About" --json
```

A verified step has `ok: true`, `delivery: submitted`, and `effect: verified`. Check `data.verification.matched` to see which label appeared twice. App identity cannot be proven by visible text alone.

## Check a button on the synthetic page

This is a separate task on the [prepared page](../docs/hardware-verification.md#synthetic-page). The marker, the correct run ID, one Settings button, and `taps 0` must be present before the tap. Substitute the run ID displayed on that page.

```bash
uv run quietphone find "QP-SYNTHETIC-QA" "QP-RUN-1234ACDE" "Settings" "taps 0" --exact --json
uv run quietphone session status --json
uv run quietphone tap --text "Settings" --target label --expect "English Passed" --expect "taps 1" --json
```

Repeated `--expect` requires both new labels in the same reading twice. The dedicated hardware test adds fixture identity checks. A regular CLI tap alone cannot certify the whole protocol.

## Stop conditions

`parallel` keeps working during activity in other Mac apps. Use `--mode strict` on each command if the person wants QuietPhone to yield to all input. Stop when the person uses the mirror, the window changes, or ownership becomes uncertain.

If verification times out, `delivery` stays `submitted` and `effect` is `unverified`. Read `data.verification.reason`. Where safe, use `verify --exact` or `wait --exact` for observation only. Never resend a tap with `retry_safe: false` or `delivery: unknown`. Never use another target kind, a desktop click, a clipboard operation, or another mode to get around a refusal. Clear a spent one-time approval with `uv run quietphone session clear`.

## An approved search

Start with `quietphone search --inspect --json` in a confirmed session. For example, if the person requested a search for “Meeting” and the Messages search field is confirmed empty, run `quietphone search --text Meeting --pages 1 --json`. The result includes the verified steps, visible matches and the number of verified scrolls. Use `--snippets` only if matching lines were requested. Never open a result or claim complete inbound coverage from the previews.

For an existing query, `quietphone search --results Meeting --json` checks the current view without entering it again. See [guided actions](../docs/guided-actions.md) for the named app, private chat and room paths.
