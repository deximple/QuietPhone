"""Synthetic QA scenarios. This module never constructs a live platform."""

from collections.abc import Callable
from typing import Any

from quietphone.session import confirm_session, tap_text, verify_text, wait_for_text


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
