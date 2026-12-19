"""One pending observation, scoped to one wait or one post-action transition."""

import hashlib
from collections.abc import Callable
from copy import deepcopy
from pathlib import Path

from quietphone.models import OcrToken, Window


class FramePoll:
    """Compare a fresh PNG to the last unsuccessful reading.

    The owner clears the poll on a candidate. No reuse across inputs, between
    the two positive readings, or across commands. Never keep a screenshot.
    """

    def __init__(self, *, measure_only: bool = False, deadline: float | None = None) -> None:
        self.measure_only = measure_only
        self.deadline = deadline
        self.reused = 0
        self._capture = 0.0
        self._recognition = 0.0
        self._measured = False
        self._last: tuple[Window, str, bytes, list[OcrToken]] | None = None

    def record_io(self, capture: float, recognition: float) -> None:
        self._capture += capture
        self._recognition += recognition
        self._measured = True

    def timing(self, preflight: float | None = None) -> dict[str, dict[str, int]]:
        if not self._measured:
            return {}
        fields = {
            "capture": round(1000 * self._capture),
            "recognition": round(1000 * self._recognition),
        }
        if preflight is not None:
            fields["preflight"] = round(1000 * preflight)
        return {"timing_ms": fields}

    def clear(self) -> None:
        self._last = None

    def read(
        self, path: Path | bytes, window: Window, command: str, recognize: Callable[[], list[OcrToken]]
    ) -> list[OcrToken]:
        if self.measure_only:
            return recognize()
        previous, self._last = self._last, None
        # Include all image data and metadata. A different encoding is a miss.
        digest = hashlib.sha256(path if isinstance(path, bytes) else path.read_bytes()).digest()
        if previous is not None and previous[:3] == (window, command, digest):
            self.reused += 1
            self._last = previous
            return deepcopy(previous[3])
        tokens = recognize()
        if tokens:
            # Some list subclasses carry mutable panel evidence.
            self._last = window, command, digest, deepcopy(tokens)
        return tokens
