# Agent session

```bash
uv run quietphone doctor --json
uv run quietphone status --json
uv run quietphone session confirm --json   # only after the person accepts this window
uv run quietphone find "Settings" --json
uv run quietphone tap --text "Settings" --json
uv run quietphone verify --text "General" --json
```

Stop if `ok` is false or `delivery` is `unknown`. Never send the same tap twice. Use `verify` to learn what a submitted tap did. Do not replace a refusal with a desktop click.
