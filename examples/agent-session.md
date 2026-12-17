# Agent session

```bash
uv run quietphone doctor --json
uv run quietphone status --json
uv run quietphone find "Settings" --json
uv run quietphone tap --text "Settings" --json
uv run quietphone verify --text "General" --json
```

Stop if `ok` is false, if `retry_safe` is false after a submitted tap, or if the person is using the Mac. Do not replace a refusal with a desktop click.
