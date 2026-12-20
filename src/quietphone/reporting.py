"""Stdout reporting. Human and JSON modes share one result object."""

import json
import sys
import unicodedata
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
    if result.get("command") == "benchmark" and result.get("data", {}).get("reason") == "interrupted":
        return 130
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


def _quoted(text: str) -> str:
    """Make untrusted text inert on a terminal, including direction and ANSI controls."""
    return "".join(
        ch if ch.isprintable() and unicodedata.category(ch) != "Cf" else ascii(ch)[1:-1]
        for ch in json.dumps(text, ensure_ascii=False)
    )


def _details(result: dict[str, Any], output: TextIO) -> None:
    data = result["data"]
    if result["command"] == "engines":
        for name, found in data.get("installed", {}).items():
            output.write(f"{name} · {'installed' if found else 'missing'}\n")
        for item in data.get("choices", []):
            levels = ", ".join(item["efforts"]) or "CLI default"
            output.write(f"{item['id']} · {levels}\n")
    if "observation_ready" in data:
        output.write(
            f"Observation ready {data['observation_ready']} · input ready {data['input_ready']}\n"
        )
    if result["command"] == "doctor" and "ocr" in data:
        diagnostic = data["ocr"]
        if diagnostic["ready"]:
            timing = diagnostic["timing_ms"]
            output.write(
                f"Synthetic OCR passed · first {timing['first']} ms · repeat {timing['repeat']} ms"
                f" · fixed languages {timing['fixed']} ms\n"
            )
            if "home_first" in timing:
                output.write(
                    f"Generated Home grid · first {timing['home_first']} ms"
                    f" · repeat {timing['home_repeat']} ms\n"
                )
                if diagnostic.get("slow_start"):
                    output.write("A preparation pass reached the live limit. Check cold starts.\n")
        elif diagnostic["timeout"]:
            output.write("Synthetic OCR timed out.\n")
        if "failed_pass" in diagnostic:
            output.write(f"Stopped at {diagnostic['failed_pass']}.\n")
    if "window_id" in data:
        output.write(
            f"Window {data['window_id']} · {data['window_identity']} · {data['device_identity']}\n"
        )
    if "valid" in data:
        output.write(f"Session valid {data['valid']} · {data.get('reason') or 'confirmed'}\n")
    if "window_check" in data:
        output.write(f"Window check {data['window_check']}\n")
    if result["command"] == "benchmark" and "completed" in data:
        source = "synthetic" if data["mode"] == "synthetic" else data.get("source", "fixture")
        output.write(f"Verified {data['completed']} of {data['requested']} {source} reads.\n")
        if data["first_ms"] is not None:
            output.write(f"First read {data['first_ms']} ms\n")
        if warm := data["warm_ms"]:
            output.write(f"Following reads p50 {warm['p50']} ms · p95 {warm['p95']} ms\n")
    if "tap_ready" in data:
        output.write(f"Tap ready {data['tap_ready']} · {data['mode']}\n")
    if "matches" in data:
        for match in data["matches"]:
            output.write(
                f"{_quoted(match['text'])} · {match.get('target', 'label')} · {match['confidence']:.2f}\n"
            )
        if not data["matches"]:
            output.write("No matches.\n")
        if data.get("ambiguous"):
            output.write("Ambiguous match. Do not tap.\n")
    if result["command"] in {"chat", "search"}:
        if "screen" in data:
            output.write(f"Screen {data['screen']}\n")
        if data.get("blocked_context"):
            output.write(f"Blocked {data['blocked_context']}\n")
        for step in data.get("steps", []):
            output.write(f"{step['action']} · {step['effect']} · {step['elapsed_ms']} ms\n")
        if "unverified_action" in data:
            output.write(f"Unverified {data['unverified_action']} · do not repeat\n")
        if data.get("outgoing_verified"):
            output.write("New outgoing bubble visible. Recipient delivery is unknown.\n")
        if "matching_lines" in data and data.get("screen") in {"results", "no-results"}:
            output.write(
                f"Matching lines {data['matching_lines']} · verified scrolls {data['pages_scrolled']} · direction and coverage unknown\n"
            )
    if result["command"] == "wait" and data.get("matched"):
        output.write("Matched " + ", ".join(map(_quoted, data["matched"])) + "\n")
    if result["command"] == "voice" and "intent" in data:
        if data.get("uncertain"):
            output.write("Uncertain speech. Check the proposed labels.\n")
        output.write(data["intent"] + " " + ", ".join(map(_quoted, data["labels"])) + "\n")
        for label, visible in zip(data["labels"], data.get("verified", []), strict=False):
            output.write(f"{_quoted(label)} · {'verified' if visible else 'unverified'}\n")
    if result["command"] == "tap" or (
        result["command"] == "voice" and data.get("intent") == "open" and not data.get("preview")
    ):
        output.write(f"{result['delivery']} · {result['effect']}\n")
        verification = data.get("verification", {})
        if verification.get("matched"):
            output.write("Matched " + ", ".join(map(_quoted, verification["matched"])) + "\n")
        if verification.get("reason"):
            output.write(f"Verification stopped ({verification['reason']}).\n")


def emit(result: dict[str, Any], *, json_mode: bool, stream: TextIO | None = None) -> None:
    output = stream or sys.stdout
    if json_mode:
        output.write(json.dumps(result, ensure_ascii=False, sort_keys=True) + "\n")
        return
    if result["command"] == "skill" and "guide" in result["data"]:
        output.write(result["data"]["guide"])
        return
    status = "ok" if result["ok"] else f"error {result['code']}"
    output.write(f"{result['command']}: {status}\n{result['message']}\n")
    _details(result, output)
    if result.get("recovery"):
        output.write(f"{result['recovery']}\n")
