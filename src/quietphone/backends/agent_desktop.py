"""Headless agent-desktop commands. Tracing, screenshots, and headed delivery are absent."""

import json
from collections.abc import Callable, Mapping, Sequence

ALLOWED_APP_NAMES = frozenset({"iPhone Mirroring", "iPhone 미러링"})
CHECK_RESULTS = frozenset(
    {
        "confirmed",
        "unavailable",
        "start_failed",
        "snapshot_failed",
        "invalid_response",
        "app_mismatch",
        "window_mismatch",
        "interactive_controls",
        "rejected",
    }
)


def sanitized_env(base: Mapping[str, str]) -> dict[str, str]:
    return {key: value for key, value in base.items() if not key.startswith("AGENT_DESKTOP_")}


def session_start(binary: str) -> list[str]:
    return [binary, "session", "start", "--name", "quietphone-observe", "--no-trace"]


def session_end(binary: str, session_id: str) -> list[str]:
    return [binary, "session", "end", "--session", session_id]


def snapshot(binary: str, session_id: str, window_id: int) -> list[str]:
    return [
        binary,
        "--session",
        session_id,
        "snapshot",
        "--window-id",
        f"w-{window_id}",
        "--interactive-only",
        "--compact",
    ]


def interpret(payload: Mapping[str, object], window_id: int) -> str:
    """Return confirmed, or rejected. Missing fields are rejected."""
    return "confirmed" if _check(payload, window_id) == "confirmed" else "rejected"


def _check(payload: Mapping[str, object], window_id: int) -> str:
    """Never expose the app name, title, UI text, or helper error to a caller."""
    if payload.get("ok") is not True:
        return "snapshot_failed"
    data = payload.get("data")
    if not isinstance(data, Mapping):
        return "invalid_response"
    app = data.get("app")
    window = data.get("window")
    if not isinstance(app, str) or not isinstance(window, Mapping):
        return "invalid_response"
    if app not in ALLOWED_APP_NAMES:
        return "app_mismatch"
    if window.get("id") != f"w-{window_id}":
        return "window_mismatch"
    ref_count = data.get("ref_count")
    if isinstance(ref_count, bool) or not isinstance(ref_count, int) or ref_count < 0:
        return "invalid_response"
    if ref_count:
        return "interactive_controls"
    return "confirmed"


Runner = Callable[[Sequence[str], Mapping[str, str]], tuple[int, str]]


def confirm(binary: str, window_id: int, run: Runner, env: Mapping[str, str]) -> str:
    clean = sanitized_env(env)
    code, out = run(session_start(binary), clean)
    if code != 0:
        return "start_failed"
    try:
        started = json.loads(out)
    except json.JSONDecodeError:
        return "invalid_response"
    data = started.get("data") if isinstance(started, dict) and started.get("ok") is True else None
    session_id = data.get("session_id") if isinstance(data, dict) else None
    if not isinstance(session_id, str) or not session_id:
        return "invalid_response"
    try:
        code, out = run(snapshot(binary, session_id, window_id), clean)
        if code != 0:
            return "snapshot_failed"
        try:
            payload = json.loads(out)
        except json.JSONDecodeError:
            return "invalid_response"
        if not isinstance(payload, dict):
            return "invalid_response"
        return _check(payload, window_id)
    finally:
        run(session_end(binary, session_id), clean)
