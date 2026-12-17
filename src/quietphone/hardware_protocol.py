"""Synthetic QA scenarios. This module never constructs a live platform."""

from collections.abc import Callable
from typing import Any

from quietphone import errors
from quietphone.config import FIXTURE_OBSERVE_ATTEMPTS, WAIT_POLL_SECONDS
from quietphone.matching import (
    fixture_after_ok,
    fixture_settings_point,
    fixture_snapshot,
    is_fixture_run_id,
)
from quietphone.results import make_result, refusal
from quietphone.session import (
    confirm_session,
    read_screen_tokens,
    tap_text,
    verify_text,
    wait_for_text,
)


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


def _focus_kept(tap: dict[str, Any]) -> bool:
    """Other-app pointer and focus changes are metrics, not failures."""
    focus = tap.get("focus")
    if not isinstance(focus, dict):
        return False
    if focus.get("conflict_detected") is True or focus.get("attribution_unknown") is True:
        return False
    if focus.get("mirror_received_system_focus") is True:
        return False
    if focus.get("automation_requested_activation") is True:
        return False
    if focus.get("automation_requested_pointer_movement") is True:
        return False
    return True


def _before_ok(state: object) -> bool:
    if not isinstance(state, dict):
        return False
    return (
        state.get("marker") is True
        and state.get("run_id") is True
        and state.get("settings") is True
        and state.get("english_passed") is False
        and state.get("run_id_count") in (None, 1)
        and state.get("taps") == 0
    )


def _after_ok(state: object) -> bool:
    if not isinstance(state, dict):
        return False
    return (
        state.get("marker") is True
        and state.get("run_id") is True
        and state.get("settings") is False
        and state.get("english_passed") is True
        and state.get("english_passed_sure") is not False
        and state.get("english_passed_count") in (None, 1)
        and state.get("run_id_count") in (None, 1)
        and state.get("taps") == 1
    )


def hardware_verdict(report: dict[str, Any]) -> dict[str, Any]:
    """Score a fixture run. retry_safe is not evidence of success."""
    tap = report.get("tap") or {}
    verify = report.get("verify") or {}
    delivery = tap.get("delivery")
    effect = verify.get("effect")
    passed = (
        tap.get("ok") is True
        and delivery == "submitted"
        and verify.get("ok") is True
        and effect == "verified"
        and _before_ok(report.get("before"))
        and _after_ok(report.get("after"))
        and report.get("submitted") == 1
        and _focus_kept(tap)
    )
    if passed:
        return {"ok": True, "state": "passed"}
    if delivery == "unknown" or effect == "unverified":
        return {"ok": False, "state": "unverified"}
    return {"ok": False, "state": "failed"}


def _watch_after(platform: Any, run_id: str, *, mode: str = "strict") -> dict[str, Any]:
    """Read the fixture again. Never submits another tap."""
    last: dict[str, object] | None = None
    for attempt in range(FIXTURE_OBSERVE_ATTEMPTS):
        tokens, failed = read_screen_tokens(platform, mode=mode)
        if failed is not None:
            return failed
        if tokens is not None and fixture_after_ok(tokens, run_id):
            return make_result(
                "verify",
                ok=True,
                message="The fixture shows one tap and the expected label.",
                effect="verified",
                data={"after": fixture_snapshot(tokens, run_id)},
            )
        last = fixture_snapshot(tokens or [], run_id)
        if attempt + 1 < FIXTURE_OBSERVE_ATTEMPTS:
            platform.sleep(WAIT_POLL_SECONDS)
    if not last or last.get("taps") is None:
        return refusal(
            "verify",
            errors.EFFECT_UNVERIFIED,
            "The fixture counter was not readable after the tap.",
            "Look at the page. The tap was not sent again.",
            retry_safe=False,
            effect="unverified",
            data={"after": last},
        )
    return refusal(
        "verify",
        errors.EFFECT_UNVERIFIED,
        "The fixture did not show exactly one new tap.",
        "Do not tap again. The screen counter disagrees with a success.",
        retry_safe=False,
        effect="contradicted",
        data={"after": last},
    )


def _empty_screen() -> dict[str, object]:
    return {"marker": False, "run_id": False, "settings": False, "english_passed": False, "taps": None}


def run_fixture_check(platform: Any, run_id: str, *, mode: str = "strict") -> dict[str, Any]:
    """Tap Settings only when one reading is this run's untouched fixture."""
    before_count = _posted(platform)
    seen: list[dict[str, object]] = []

    def require(tokens: list[Any], window: Any) -> tuple[int, int] | None:
        seen.append(fixture_snapshot(tokens, run_id))
        return fixture_settings_point(tokens, run_id, window)

    if not is_fixture_run_id(run_id):
        tap = refusal(
            "tap",
            errors.TARGET_CHANGED,
            "The run id is not an 8-digit fixture id.",
            "Use the id printed by the prepared synthetic page.",
            retry_safe=False,
        )
    else:
        tap = tap_text(platform, "Settings", require=require, mode=mode)
    verify: dict[str, Any]
    after: dict[str, object] | None
    if tap.get("delivery") == "submitted":
        verify = _watch_after(platform, run_id, mode=mode)
        after = (verify.get("data") or {}).get("after")
    else:
        verify = {"ok": False, "effect": "not_checked", "delivery": "not_attempted"}
        after = None
    before = seen[0] if seen else _empty_screen()
    report = {
        "marker_before": before.get("marker") is True,
        "marker_after": bool(after and after.get("marker") is True),
        "run_id_before": before.get("run_id") is True,
        "run_id_after": bool(after and after.get("run_id") is True),
        "before": before,
        "after": after,
        "submitted": _posted(platform) - before_count,
        "tap": tap,
        "verify": verify,
    }
    report["verdict"] = hardware_verdict(report)
    return report
