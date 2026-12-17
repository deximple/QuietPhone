# Agents

QuietPhone is the command line. Do not drive iPhone Mirroring with a desktop click, a headed mode, or the clipboard.

1. Run `quietphone doctor --json` and `quietphone status --json`.
2. `window_identity` is the mirror window. `device_identity` is the session target. `device_model` stays `unverified`.
3. Run `quietphone session confirm` only for the window the person accepted. Check `quietphone session status` before input. Use `quietphone session clear` when that approval is stale. A tap also needs agent-desktop confirmation of that window, and the same input dependencies `doctor` reports as `input_ready`.
4. Use `find`, `verify`, `wait`, and `tap --text`. The default mode is strict.
5. If `retry_safe` is false, or `delivery` is `unknown`, do not repeat the action.
6. In strict mode, stop when the person is using the Mac. `--mode parallel` is experimental. Stop when the person uses the mirror window, when that window is frontmost, or when the window under the pointer cannot be identified.

The skill text is `skills/quietphone/SKILL.md`. Installing it is `quietphone skill install` and does not write until `--apply --dest` is set.

Unsupported commands return `UNSUPPORTED_ACTION`. That is the whole answer. Do not improvise another input path.
