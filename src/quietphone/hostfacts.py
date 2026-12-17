"""Doctor facts. Readers are injected so tests never touch permissions."""

from collections.abc import Callable
from typing import Any

from quietphone.results import make_result


def collect(readers: dict[str, Callable[[], Any]]) -> dict[str, Any]:
    facts = {name: reader() for name, reader in readers.items()}
    checks = {
        "macos": bool(facts.get("macos")),
        "apple_silicon_or_known_arch": facts.get("arch") in {"arm64", "x86_64"},
        "python": str(facts.get("python", "")).startswith("3."),
        "pyobjc_importable": bool(facts.get("pyobjc_importable")),
        "agent_desktop_on_path": bool(facts.get("agent_desktop")),
        "screen_capture": bool(facts.get("screen_capture")),
        "post_event": bool(facts.get("post_event")),
        "accessibility": bool(facts.get("accessibility")),
        "skylight_library_present": bool(facts.get("skylight_library_present")),
        "mirror_process_running": bool(facts.get("mirror_process_running")),
    }
    ready = checks["macos"] and checks["python"] and checks["screen_capture"] and checks["post_event"]
    return {
        "facts": facts,
        "checks": checks,
        "ready": ready,
        "symbols_proven": False,
        "permissions_changed": False,
    }


def doctor(readers: dict[str, Callable[[], Any]], *, strict: bool) -> dict[str, Any]:
    report = collect(readers)
    message = "Doctor inspected the host. It did not grant permissions or connect a phone."
    if strict and not report["ready"]:
        from quietphone.errors import PERMISSION_REQUIRED
        from quietphone.results import refusal

        return refusal(
            "doctor",
            PERMISSION_REQUIRED,
            message,
            "Fix the failed checks in System Settings, then run doctor again.",
            retry_safe=False,
            data=report,
        )
    return make_result("doctor", ok=True, message=message, data=report)
