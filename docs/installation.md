# Installation

Use a project-local CPython 3.12. Do not point the virtualenv at `/tmp`.

```bash
UV_PYTHON_INSTALL_DIR="$PWD/.uv-python" uv python install 3.12
UV_PYTHON_INSTALL_DIR="$PWD/.uv-python" uv sync --all-groups --python 3.12
npm install -g agent-desktop
uv run quietphone doctor
```

agent-desktop is a separate program. `tap` refuses without it. `find`, `verify`, and `wait` do not need it.

`.uv-python/` and `.venv/` stay on the machine. They are gitignored.

`quietphone doctor` prints `facts.interpreter`, the real path of the running binary, with the home directory shortened to `~`. macOS attributes Screen Recording and Accessibility to the app that started it. See `permissions.md`.

Check the real path does not contain `/tmp` or `/private/tmp`. `facts.interpreter_stable` is false when it does.

An isolated `uv tool install --from . quietphone` into a temporary tool directory was used only as a packaging check. The supported layout for permission grants is the project virtualenv above.

Uninstall the checkout by deleting the directory. `uv tool uninstall quietphone` removes a tool install. The skill installer removes a `SKILL.md` only when it contains the QuietPhone marker and you pass `--apply --dest`.

This does not change macOS permissions.
