# Installation

v0.1.0 has one checked path: uv, from a checkout, on Python 3.12.

```bash
uv sync --all-groups
uv run quietphone --version
uv run quietphone doctor
```

An isolated tool install was also run with `UV_TOOL_DIR` pointed at a temporary directory:

```bash
uv tool install --from . quietphone
quietphone --version
uv tool uninstall quietphone
```

That used uv 0.11.7 and Python 3.12.13. It is not a public package index install. `pipx install quietphone` and `brew install` are not available.

Uninstall a checkout by deleting the directory and the tool entry if you installed one. The skill installer only removes a `SKILL.md` that contains the QuietPhone marker, and only when you pass `--apply --dest`.

Screen Recording and Accessibility are granted to the Python executable that launches QuietPhone, not to the repo. Doctor does not open System Settings and does not edit the permission database.
