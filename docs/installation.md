# Installation

For the [Mac companion](live.md#install-the-companion), install the matching CLI in a stable tool directory. For development, use a project-local CPython 3.12. Do not point the virtualenv at `/tmp`.

```bash
UV_PYTHON_INSTALL_DIR="$PWD/.uv-python" uv python install 3.12
UV_PYTHON_INSTALL_DIR="$PWD/.uv-python" uv sync --all-groups --python 3.12
npm install -g agent-desktop
uv run quietphone doctor
```

agent-desktop is a separate program. `tap` refuses without it. `find`, `verify`, and `wait` work when it is absent. If the tool is installed and its window check fails, QuietPhone stops before capturing the screen.

`.uv-python/` and `.venv/` stay on the machine. They are gitignored.

`quietphone doctor` prints `facts.interpreter`, the real path of the running binary, with the home directory shortened to `~`. macOS attributes Screen Recording and Accessibility to the app that started it. See `permissions.md`.

Check the real path does not contain `/tmp` or `/private/tmp`. `facts.interpreter_stable` is false when it does.

An isolated `uv tool install --from . quietphone` into a temporary tool directory was used only as a packaging check. Use a permanent installation path for permissions.

Uninstall the checkout by deleting the directory. `uv tool uninstall quietphone` removes a tool install. The skill installer removes a `SKILL.md` only when it contains the QuietPhone marker and you pass `--apply --dest`.

This does not change macOS permissions.

## Upgrading from v0.1 or v0.2

After updating the checkout, sync the environment again and check `uv run quietphone capabilities --json`. The v0.2 default in `data.modes.default` is `parallel`. To keep a workflow that requires an idle Mac, add `--mode strict` to each `find`, `tap`, `verify`, and `wait`.

Read `uv run quietphone skill` for the guide bundled with the installed version. In v0.3, use `--target label` for a known text button and `--target home-icon` for a labeled app on a supported Home Screen. With no flag, `auto` can now select the icon instead of its caption. Inspect `find --exact` first. Do not switch types to bypass a refusal.

An installed skill is a separate copy. To refresh a v0.1 or v0.2 copy, run `uv run quietphone skill install --apply --dest PATH` with the directory you originally chose. This replaces the marked `SKILL.md` there. Review any local edits first.
