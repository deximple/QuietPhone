"""Stdout reporting. Human and JSON modes share one result object."""

import json
import sys
from typing import Any, TextIO

from quietphone.errors import (
    ACTIVITY_UNKNOWN,
    DELIVERY_UNKNOWN,
    EFFECT_UNVERIFIED,
    MIRROR_NOT_CONNECTED,
    MIRROR_NOT_RUNNING,
    TARGET_AMBIGUOUS,
    TARGET_NOT_FOUND,
    USAGE,
    WINDOW_AMBIGUOUS,
)

_NOT_FOUND = {TARGET_NOT_FOUND, MIRROR_NOT_RUNNING, MIRROR_NOT_CONNECTED}
_AMBIGUOUS = {TARGET_AMBIGUOUS, WINDOW_AMBIGUOUS}
_UNKNOWN = {DELIVERY_UNKNOWN, EFFECT_UNVERIFIED, ACTIVITY_UNKNOWN}


def exit_code(result: dict[str, Any]) -> int:
    if result.get("ok"):
        return 0
    code = result.get("code")
    if code == USAGE:
        return 2
    if code in _NOT_FOUND:
        return 4
    if code in _AMBIGUOUS:
        return 5
    if code in _UNKNOWN:
        return 6
    return 3


def emit(result: dict[str, Any], *, json_mode: bool, stream: TextIO | None = None) -> None:
    output = stream or sys.stdout
    if json_mode:
        output.write(json.dumps(result, ensure_ascii=False, sort_keys=True) + "\n")
        return
    status = "ok" if result["ok"] else f"error {result['code']}"
    output.write(f"{result['command']}: {status}\n{result['message']}\n")
    if result.get("recovery"):
        output.write(f"{result['recovery']}\n")
