"""Synthetic QA scenarios. This module never constructs a live platform."""

from collections.abc import Callable
from typing import Any

from quietphone import errors
from quietphone.config import FIXTURE_MARKER
from quietphone.results import refusal
from quietphone.session import confirm_session, find_text, tap_text, verify_text, wait_for_text


def run_synthetic_cases(platform: Any, cases: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Run scripted checks. The caller supplies every platform, including fakes."""
    results: list[dict[str, Any]] = []
    for case in cases:
        action = case["action"]
        if action == "confirm":
            result = confirm_session(platform)
        elif action == "tap":
            result = tap_text(platform, case["text"])
        elif action == "verify":
            result = verify_text(platform, case["text"])
        elif action == "wait":
            result = wait_for_text(platform, case["text"], float(case.get("timeout", 1)))
        else:
            raise ValueError(f"unknown synthetic action: {action}")
        results.append({"name": case["name"], "result": result})
    return results


def expect(results: list[dict[str, Any]], name: str, check: Callable[[dict[str, Any]], bool]) -> bool:
    match = next(item for item in results if item["name"] == name)
    return check(match["result"])


def _posted(platform: Any) -> int:
    submitted = getattr(platform, "submitted", None)
    if isinstance(submitted, list):
        return len(submitted)
    return int(getattr(platform, "submitted_count", 0))


def _one_label(platform: Any, text: str) -> bool:
    result = find_text(platform, text)
    matches = (result.get("data") or {}).get("matches") or []
    return bool(result.get("ok")) and len(matches) == 1


def hardware_verdict(report: dict[str, Any]) -> dict[str, Any]:
    """Score a fixture run. retry_safe is not evidence of success."""
    tap = report.get("tap") or {}
    verify = report.get("verify") or {}
    focus = tap.get("focus") or {}
    delivery = tap.get("delivery")
    effect = verify.get("effect")
    passed = (
        report.get("marker_before") is True
        and report.get("marker_after") is True
        and report.get("run_id_before") is True
        and report.get("run_id_after") is True
        and report.get("submitted") == 1
        and delivery == "submitted"
        and effect == "verified"
        and focus.get("foreground_preserved") is True
        and focus.get("keyboard_preserved") is True
        and focus.get("pointer_unchanged_at_samples") is True
    )
    if passed:
        return {"ok": True, "state": "passed"}
    if delivery == "unknown" or effect == "unverified":
        return {"ok": False, "state": "unverified"}
    return {"ok": False, "state": "failed"}


def run_fixture_check(platform: Any, run_id: str) -> dict[str, Any]:
    """Tap Settings only on this run's synthetic page. Does not confirm a session."""
    before = _posted(platform)
    marker_before = _one_label(platform, FIXTURE_MARKER)
    run_before = _one_label(platform, run_id)
    if marker_before and run_before:
        tap = tap_text(platform, "Settings")
    else:
        tap = refusal(
            "tap",
            errors.DEVICE_IDENTITY_UNVERIFIED,
            "The screen is not the synthetic QA page for this run.",
            "Open the prepared fixture. A same-named button in another app is not a target.",
            retry_safe=False,
        )
    marker_after = _one_label(platform, FIXTURE_MARKER)
    run_after = _one_label(platform, run_id)
    if tap.get("delivery") == "submitted":
        verify = verify_text(platform, "English Passed")
    else:
        verify = {"ok": False, "effect": "not_checked", "delivery": "not_attempted"}
    report = {
        "marker_before": marker_before,
        "marker_after": marker_after,
        "run_id_before": run_before,
        "run_id_after": run_after,
        "submitted": _posted(platform) - before,
        "tap": tap,
        "verify": verify,
    }
    report["verdict"] = hardware_verdict(report)
    return report
