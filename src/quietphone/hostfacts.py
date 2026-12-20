"""Doctor facts. Readers are injected so tests never touch permissions."""

from collections.abc import Callable
from typing import Any

from quietphone.results import make_result

_OBSERVE = (
    "macos",
    "python",
    "pyobjc_importable",
    "screen_capture",
    "mirror_process_running",
    "pointer_hit_test",
)
_INPUT = _OBSERVE + (
    "post_event",
    "accessibility",
    "skylight_library_present",
    "agent_desktop_on_path",
    "interpreter_stable",
)


def _flag(facts: dict[str, Any], name: str) -> bool:
    if name == "python":
        return str(facts.get("python", "")).startswith("3.")
    if name == "macos":
        return bool(facts.get("macos"))
    if name == "interpreter_stable":
        return bool(facts.get("interpreter_stable"))
    if name == "agent_desktop_on_path":
        return bool(facts.get("agent_desktop"))
    return bool(facts.get(name))


def required_input_met(checks: dict[str, bool]) -> bool:
    """Same predicate doctor uses for input_ready and tap uses before any post."""
    return all(checks.get(name) is True for name in _INPUT)


def input_failed_without_mirror(checks: dict[str, bool]) -> bool:
    """True when a dependency other than the mirror process is missing.

    The mirror process keeps its own refusal code from window selection.
    """
    adjusted = dict(checks)
    adjusted["mirror_process_running"] = True
    return not required_input_met(adjusted)


def collect(readers: dict[str, Callable[[], Any]]) -> dict[str, Any]:
    facts = {name: reader() for name, reader in readers.items()}
    checks = {
        "macos": _flag(facts, "macos"),
        "apple_silicon_or_known_arch": facts.get("arch") in {"arm64", "x86_64"},
        "python": _flag(facts, "python"),
        "pyobjc_importable": _flag(facts, "pyobjc_importable"),
        "agent_desktop_on_path": _flag(facts, "agent_desktop"),
        "screen_capture": _flag(facts, "screen_capture"),
        "post_event": _flag(facts, "post_event"),
        "accessibility": _flag(facts, "accessibility"),
        "skylight_library_present": _flag(facts, "skylight_library_present"),
        "mirror_process_running": _flag(facts, "mirror_process_running"),
        "interpreter_stable": _flag(facts, "interpreter_stable"),
        "pointer_hit_test": _flag(facts, "pointer_hit_test"),
    }
    observation = {name: checks[name] for name in _OBSERVE}
    # An installed helper must be able to inspect the window even on a read.
    if checks["agent_desktop_on_path"]:
        observation["accessibility"] = checks["accessibility"]
    required_input = {name: checks[name] for name in _INPUT}
    observation_ready = all(observation.values())
    input_ready = required_input_met(required_input)
    device_verified = bool(facts.get("hardware_verified"))
    return {
        "facts": facts,
        "checks": checks,
        "dependencies": {
            "required_for_observation": observation,
            "required_for_input": required_input,
            "optional": {"known_cpu_arch": checks["apple_silicon_or_known_arch"]},
        },
        "observation_ready": observation_ready,
        "input_ready": input_ready,
        "device_verified": device_verified,
        "ready": input_ready,
        "symbols_proven": False,
        "permissions_changed": False,
    }


def doctor(readers: dict[str, Callable[[], Any]], *, strict: bool) -> dict[str, Any]:
    report = collect(readers)
    message = (
        "Doctor inspected the host. It did not grant permissions or connect a phone. "
        "input_ready is not device verification."
    )
    if strict and not report["input_ready"]:
        from quietphone.errors import PERMISSION_REQUIRED
        from quietphone.results import refusal

        return refusal(
            "doctor",
            PERMISSION_REQUIRED,
            message,
            "Use a stable interpreter, and grant only Screen Recording and Accessibility to the app that runs QuietPhone.",
            retry_safe=False,
            data=report,
        )
    return make_result("doctor", ok=True, message=message, data=report)
