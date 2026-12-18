"""Explicit session target. The file stores a window id, never a guessed phone model."""

import json
import os
import stat
from pathlib import Path
from typing import Any

from quietphone.config import SESSION_TTL_SECONDS
from quietphone.models import Window


def _geometry(window: Window) -> tuple[int, int, float, float, float, float]:
    return (window.pid, window.window_id, window.x, window.y, window.width, window.height)


def _number(payload: dict[str, Any], key: str, kind: type[int] | type[float]) -> int | float:
    value = payload[key]
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise TypeError(key)
    return kind(value)


def stale_reason(
    record: dict[str, Any] | None,
    *,
    process_epoch: float,
    mirror_generation: int,
    now: float,
) -> str | None:
    """Why a stored approval cannot be used. None means the record itself is current."""
    if record is None:
        return "missing"
    # A second of slack covers float rounding. Anything longer was not written by accept.
    if not 0 < float(record["expires_at"]) - now <= SESSION_TTL_SECONDS + 1:
        return "expired"
    if float(record["process_epoch"]) != process_epoch:
        return "process_restart"
    if int(record["mirror_generation"]) != mirror_generation:
        return "mirror_reconnected"
    return None


def block_reason(
    record: dict[str, Any] | None,
    *,
    process_epoch: float,
    mirror_generation: int,
    now: float,
    window: Window | None,
) -> str | None:
    stale = stale_reason(
        record,
        process_epoch=process_epoch,
        mirror_generation=mirror_generation,
        now=now,
    )
    if stale is not None:
        return stale
    if window is None or _geometry(window) != _geometry_of(record or {}):
        return "window_changed"
    return None


def _geometry_of(record: dict[str, Any]) -> tuple[int, int, float, float, float, float]:
    return (
        int(record["pid"]),
        int(record["window_id"]),
        float(record["x"]),
        float(record["y"]),
        float(record["width"]),
        float(record["height"]),
    )


class SessionStore:
    def __init__(self, path: Path) -> None:
        self.path = path

    def read(self) -> dict[str, Any] | None:
        if not self.path.is_file():
            return None
        try:
            payload = json.loads(self.path.read_text(encoding="utf-8"))
            record = {
                "pid": int(_number(payload, "pid", int)),
                "window_id": int(_number(payload, "window_id", int)),
                "x": float(_number(payload, "x", float)),
                "y": float(_number(payload, "y", float)),
                "width": float(_number(payload, "width", float)),
                "height": float(_number(payload, "height", float)),
                "process_epoch": float(_number(payload, "process_epoch", float)),
                "mirror_generation": int(_number(payload, "mirror_generation", int)),
                "expires_at": float(_number(payload, "expires_at", float)),
            }
        except (OSError, json.JSONDecodeError, KeyError, OverflowError, TypeError, ValueError):
            return None
        return record

    def geometry_if_current(
        self,
        *,
        process_epoch: float,
        mirror_generation: int,
        now: float,
    ) -> tuple[int, int, float, float, float, float] | None:
        record = self.read()
        if stale_reason(record, process_epoch=process_epoch, mirror_generation=mirror_generation, now=now):
            return None
        return _geometry_of(record or {})

    def reason(
        self,
        *,
        process_epoch: float,
        mirror_generation: int,
        now: float,
        window: Window | None,
    ) -> str | None:
        return block_reason(
            self.read(),
            process_epoch=process_epoch,
            mirror_generation=mirror_generation,
            now=now,
            window=window,
        )

    def accept(
        self,
        window: Window,
        *,
        process_epoch: float,
        mirror_generation: int,
        expires_at: float,
    ) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        body = {
            "pid": window.pid,
            "window_id": window.window_id,
            "x": window.x,
            "y": window.y,
            "width": window.width,
            "height": window.height,
            "process_epoch": process_epoch,
            "mirror_generation": mirror_generation,
            "expires_at": expires_at,
        }
        self.path.write_text(json.dumps(body, sort_keys=True), encoding="utf-8")
        os.chmod(self.path, stat.S_IRUSR | stat.S_IWUSR)

    def clear(self) -> None:
        if self.path.is_file():
            self.path.unlink()

    @staticmethod
    def matches(window: Window, target: tuple[int, int, float, float, float, float] | None) -> bool:
        return target is not None and target == _geometry(window)
