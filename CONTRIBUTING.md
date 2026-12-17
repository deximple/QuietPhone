# Contributing

QuietPhone is a small local tool. Changes should keep the Mac in the foreground.

## Setup

```bash
uv sync --all-groups
uv run pytest
uv run ruff check src tests
```

Hardware tests are opt-in and are not part of `pytest` by default. Do not add a test that posts input during collection or import.

## Pull requests

- Explain which safety check you changed.
- Add a failing test for a new refusal before the implementation when the change is about policy.
- Do not commit screenshots, home-directory paths, or device names.
- Do not enable a global click, clipboard paste, or app activation as a fallback.

See `docs/hardware-verification.md` before any real-device run.
