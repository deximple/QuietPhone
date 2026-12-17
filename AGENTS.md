# Agents

QuietPhone is the command line. Do not drive iPhone Mirroring with a desktop click, a headed mode, or the clipboard.

1. Run `quietphone doctor --json` and `quietphone status --json`.
2. Continue only when status says `identity_verified` is true. `device_model` is `unverified` on purpose.
3. Use `find`, `verify`, `wait`, and `tap --text`.
4. If `retry_safe` is false, do not repeat the action.
5. Stop when the person is using the Mac.

The skill text is `skills/quietphone/SKILL.md`. Installing it is `quietphone skill install` and does not write until `--apply --dest` is set.

Unsupported commands return `UNSUPPORTED_ACTION`. That is the whole answer. Do not improvise another input path.
