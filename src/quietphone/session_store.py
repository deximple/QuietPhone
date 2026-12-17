"""Explicit session target. The file stores a window id, never a guessed phone model."""

import json
import os
import stat
from pathlib import Path

from quietphone.models import Window


def _key(window: Window) -> tuple[int, int, float, float, float, float]:
    return (window.pid, window.window_id, window.x, window.y, window.width, window.height)


class SessionStore:
    def __init__(self, path: Path) -> None:
        self.path = path

    def get(self) -> tuple[int, int, float, float, float, float] | None:
        if not self.path.is_file():
            return None
        payload = json.loads(self.path.read_text(encoding="utf-8"))
        try:
            return (
                int(payload["pid"]),
                int(payload["window_id"]),
                float(payload["x"]),
                float(payload["y"]),
                float(payload["width"]),
                float(payload["height"]),
            )
        except (KeyError, TypeError, ValueError):
            return None

    def accept(self, window: Window) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        body = {
            "pid": window.pid,
            "window_id": window.window_id,
            "x": window.x,
            "y": window.y,
            "width": window.width,
            "height": window.height,
        }
        self.path.write_text(json.dumps(body, sort_keys=True), encoding="utf-8")
        os.chmod(self.path, stat.S_IRUSR | stat.S_IWUSR)

    @staticmethod
    def matches(window: Window, target: tuple[int, int, float, float, float, float] | None) -> bool:
        return target is not None and target == _key(window)
