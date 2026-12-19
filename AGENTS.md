# Agents

QuietPhone is the command line. Do not drive iPhone Mirroring with a desktop click, a headed mode, or the clipboard.

1. Run `quietphone doctor --json` and `quietphone status --json`.
2. `window_identity` is the mirror window. `device_identity` is the session target. `device_model` stays `unverified`.
3. Use `quietphone session confirm --window-id ID` only for the window the person accepted. `quietphone status --check --json` checks preconditions without a phone capture. Check `quietphone session status` before input. Use `quietphone session clear` when that approval is stale. A tap also needs agent-desktop confirmation of that window, and the same input dependencies `doctor` reports as `input_ready`.
4. Use `find`, `verify`, `wait`, and `tap --text`. All four default to `parallel`. Typing, moving the pointer, or switching between other Mac apps can continue. `focus.human_activity_observed` is informational.
5. If `retry_safe` is false, or `delivery` is `unknown`, do not repeat the action.
6. Stop if the mirror is frontmost, has keyboard focus, is under the pointer, or is off the current Space. Stop if focus or the window under the pointer is unknown. Use `--mode strict` to also yield to activity anywhere on the Mac. Never switch modes to bypass a refusal.

For a labeled Home Screen app, require a unique `home-icon` match from `find --exact` and pin `tap --text LABEL --target home-icon`. Prefer `--expect LABEL` for a known new label or `--expect-any LABEL ...` for known alternate destinations. Check `delivery` and `effect`. Never change the target type to bypass a refusal. An effect timeout never permits resending the tap.

Run `quietphone skill` for the installed version's guide. The skill text is `skills/quietphone/SKILL.md`. Installing it is `quietphone skill install` and does not write until `--apply --dest` is set.

Unsupported commands return `UNSUPPORTED_ACTION`. That is the whole answer. Do not improvise another input path.
