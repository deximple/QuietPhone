"""Unit coverage stays at the project gate. A hardware-only or live-only run does not use that gate."""

from typing import Any


def pytest_configure(config: Any) -> None:
    markexpr = str(getattr(config.option, "markexpr", "") or "").replace(" ", "")
    if markexpr not in {"hardware", "live"}:
        return
    config.option.no_cov = True
    if hasattr(config.option, "cov_fail_under"):
        config.option.cov_fail_under = None
    manager = getattr(config, "pluginmanager", None)
    plugin = manager.get_plugin("_cov") if manager is not None else None
    options = getattr(plugin, "options", None)
    if options is not None:
        options.no_cov = True
        options.cov_fail_under = None
    if plugin is not None:
        plugin._disabled = True
