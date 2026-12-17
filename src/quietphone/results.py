"""Build the stable result object. Every command returns the same keys."""

from typing import Any


def make_result(
    command: str,
    *,
    ok: bool,
    message: str,
    code: str | None = None,
    recovery: str | None = None,
    delivery: str = "not_attempted",
    effect: str = "not_checked",
    retry_safe: bool = False,
    focus: dict[str, Any] | None = None,
    ocr_text_returned: bool = False,
    data: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "ok": ok,
        "command": command,
        "code": code,
        "message": message,
        "recovery": recovery,
        "delivery": delivery,
        "effect": effect,
        "retry_safe": retry_safe,
        "focus": focus,
        "privacy": {
            "capture_retained": False,
            "telemetry": False,
            "ocr_text_returned": ocr_text_returned,
        },
        "data": data or {},
    }


def refusal(
    command: str,
    code: str,
    message: str,
    recovery: str,
    *,
    retry_safe: bool,
    delivery: str = "refused",
    effect: str = "not_checked",
    focus: dict[str, Any] | None = None,
    ocr_text_returned: bool = False,
    data: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return make_result(
        command,
        ok=False,
        code=code,
        message=message,
        recovery=recovery,
        delivery=delivery,
        effect=effect,
        retry_safe=retry_safe,
        focus=focus,
        ocr_text_returned=ocr_text_returned,
        data=data,
    )
