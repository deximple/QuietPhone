"""Synthetic QA scenarios. This module never constructs a live platform."""

from collections.abc import Callable
from typing import Any

from quietphone import errors
from quietphone.config import DEFAULT_MODE, FIXTURE_OBSERVE_ATTEMPTS, MODES, WAIT_POLL_SECONDS
from quietphone.discovery import select_mirror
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


def _mapping(value: object) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def hardware_verdict(report: dict[str, Any]) -> dict[str, Any]:
    """Score a fixture run. retry_safe is not evidence of success."""
    tap = _mapping(report.get("tap"))
    verify = _mapping(report.get("verify"))
    delivery = tap.get("delivery")
    effect = verify.get("effect")
    verify_data = _mapping(verify.get("data"))
    passed = (
        tap.get("ok") is True
        and delivery == "submitted"
        and verify.get("ok") is True
        and effect == "verified"
        and not verify_data.get("target")
        and _before_ok(report.get("before"))
        and _after_ok(report.get("after"))
        and report.get("submitted") == 1
        and _focus_kept(tap)
    )
    if passed:
        return {"ok": True, "state": "passed"}
    unread = delivery == "submitted" and effect == "not_checked"
    if delivery == "unknown" or effect == "unverified" or unread:
        return {"ok": False, "state": "unverified"}
    return {"ok": False, "state": "failed"}


_CONFLICT_KEYS = (
    "human_activity_observed",
    "mirror_interaction_detected",
    "mirror_received_system_focus",
    "foreground_changed",
    "pointer_changed",
    "automation_requested_activation",
    "automation_requested_pointer_movement",
    "input_target_verified",
    "conflict_detected",
    "attribution_unknown",
)
_TARGET_REASONS = frozenset(
    {
        "missing",
        "expired",
        "process_restart",
        "mirror_reconnected",
        "window_changed",
        "unapproved",
        "MIRROR_NOT_RUNNING",
        "MIRROR_NOT_CONNECTED",
        "WINDOW_AMBIGUOUS",
        "ACTIVITY_UNKNOWN",
    }
)
_DELIVERIES = frozenset({"submitted", "refused", "not_attempted", "unknown"})
_EFFECTS = frozenset({"verified", "unverified", "contradicted", "not_checked"})
_VERDICT_STATES = frozenset({"passed", "failed", "unverified"})


def hardware_mode(raw: str | None) -> str:
    """Return strict or parallel. None means the CLI default. Anything else is refused."""
    if raw is None:
        return DEFAULT_MODE
    if raw not in MODES:
        raise ValueError(raw)
    return raw


def _flag(value: object) -> bool | None:
    if isinstance(value, bool):
        return value
    return None


def _conflict_fields(tap: dict[str, Any]) -> dict[str, bool | None]:
    focus = tap.get("focus")
    if not isinstance(focus, dict):
        focus = {}
    return {key: _flag(focus.get(key)) for key in _CONFLICT_KEYS}


def _target_drift(platform: Any, anchor: tuple[Any, ...]) -> str | None:
    """Why this observation is no longer the target approved before the tap."""
    try:
        window, code = select_mirror(platform.list_windows(), process_running=bool(platform.process_running()))
    except Exception:
        return "missing"
    if code is not None or window is None:
        return code or "missing"
    reason = platform.session_block_reason(window)
    if reason is not None:
        return str(reason)
    current = (window.pid, window.window_id, window.x, window.y, window.width, window.height)
    if current != anchor or platform.session_target() != anchor:
        return "window_changed"
    return None


def _unverified_target(reason: str) -> dict[str, Any]:
    return refusal(
        "verify",
        errors.EFFECT_UNVERIFIED,
        "The approved mirror changed before the effect could be checked.",
        "Look at the phone. The tap was not sent again.",
        retry_safe=False,
        effect="unverified",
        data={"target": reason},
    )


def _watch_after(
    platform: Any,
    run_id: str,
    anchor: tuple[Any, ...],
    *,
    mode: str = DEFAULT_MODE,
) -> dict[str, Any]:
    """Read the fixture again. Never submits another tap."""
    last: dict[str, object] | None = None
    for attempt in range(FIXTURE_OBSERVE_ATTEMPTS):
        drift = _target_drift(platform, anchor)
        if drift is not None:
            return _unverified_target(drift)
        tokens, failed = read_screen_tokens(platform, mode=mode)
        drift = _target_drift(platform, anchor)
        if drift is not None:
            return _unverified_target(drift)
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


def public_hardware_record(report: dict[str, Any]) -> dict[str, Any]:
    """Mode and conflict flags only. No screen text, titles, or coordinates."""
    tap = _mapping(report.get("tap"))
    verify = _mapping(report.get("verify"))
    verdict = _mapping(report.get("verdict"))
    data = _mapping(verify.get("data"))
    target = data.get("target")
    mode = report.get("mode")
    submitted = report.get("submitted")
    state = verdict.get("state")
    return {
        "mode": mode if mode in MODES else None,
        "verdict": {
            "ok": verdict.get("ok") if isinstance(verdict.get("ok"), bool) else None,
            "state": state if state in _VERDICT_STATES else None,
        },
        "submitted": submitted if isinstance(submitted, int) and not isinstance(submitted, bool) else None,
        "delivery": tap.get("delivery") if tap.get("delivery") in _DELIVERIES else None,
        "effect": verify.get("effect") if verify.get("effect") in _EFFECTS else None,
        "code": verify.get("code") if isinstance(verify.get("code"), str) else None,
        "tap_code": tap.get("code") if tap.get("code") in errors.PUBLIC_CODES else None,
        "target": target if isinstance(target, str) and target in _TARGET_REASONS else None,
        "conflict": _conflict_fields(tap),
    }


def run_fixture_check(platform: Any, run_id: str, *, mode: str = DEFAULT_MODE) -> dict[str, Any]:
    """Tap Settings only when one reading is this run's untouched fixture."""
    before_count = _posted(platform)
    seen: list[dict[str, object]] = []

    def require(tokens: list[Any], window: Any) -> tuple[int, int] | None:
        seen.append(fixture_snapshot(tokens, run_id))
        return fixture_settings_point(tokens, run_id, window)

    anchor = platform.session_target() if is_fixture_run_id(run_id) else None
    if mode not in MODES:
        tap = refusal(
            "tap",
            errors.USAGE,
            "Mode must be strict or parallel.",
            "Pass strict or parallel. Nothing was tapped.",
            retry_safe=False,
        )
    elif not is_fixture_run_id(run_id):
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
    if tap.get("delivery") == "submitted" and isinstance(anchor, tuple):
        verify = _watch_after(platform, run_id, anchor, mode=mode)
        after = (verify.get("data") or {}).get("after")
    elif tap.get("delivery") == "unknown" and isinstance(anchor, tuple):
        # A takeover can be caught by the poster itself. Report any target drift
        # using metadata alone. Never capture a replacement window or replay input.
        drift = _target_drift(platform, anchor)
        verify = _unverified_target(drift) if drift else {
            "ok": False, "effect": "unverified", "delivery": "not_attempted"
        }
        after = None
    elif tap.get("delivery") == "submitted":
        verify = _unverified_target("missing")
        after = None
    else:
        verify = {"ok": False, "effect": "not_checked", "delivery": "not_attempted"}
        after = None
    before = seen[0] if seen else _empty_screen()
    report = {
        "mode": mode if mode in MODES else None,
        "marker_before": before.get("marker") is True,
        "marker_after": bool(after and after.get("marker") is True),
        "run_id_before": before.get("run_id") is True,
        "run_id_after": bool(after and after.get("run_id") is True),
        "before": before,
        "after": after,
        "submitted": _posted(platform) - before_count,
        "tap": tap,
        "verify": verify,
        "conflict": _conflict_fields(tap),
    }
    report["verdict"] = hardware_verdict(report)
    return report
