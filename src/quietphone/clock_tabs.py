"""Read-only destination proof for a live Clock open. No input targeting."""

import math
from typing import Any

from quietphone import errors
from quietphone.config import MIN_CONFIDENCE
from quietphone.expectations import Verification
from quietphone.matching import safe_local_point, whole_label_groups
from quietphone.models import OcrToken, Window
from quietphone.voice import DESTINATIONS

CLOCK_TABS = {name: DESTINATIONS[name] for name in ("Clock", "시계")}


class ClockVerification(Verification):
    """Require the complete ordered tab bar twice. A heading cannot anchor Home."""

    def __init__(self, labels: tuple[str, ...], window: Window):
        super().__init__(labels, True)
        self.window = window
        self._positions: tuple[tuple[float, float], ...] = ()

    def observe(self, tokens: list[OcrToken]) -> str | None:
        groups = whole_label_groups(tokens, self.labels)
        duplicate = any(len(group) > 1 for group in groups)
        previous, positions = self.previous, self._positions
        self.previous = self.matched = self._positions = ()
        evidence = self._row(groups)
        if evidence is None:
            return errors.TARGET_AMBIGUOUS if duplicate else None
        self.previous, self._positions = evidence
        if previous == self.previous and all(
            math.dist(a, b) <= 2 for a, b in zip(positions, self._positions, strict=True)
        ):
            self.matched = tuple(name for name in self.previous if name in previous)
        return None

    def _row(
        self, groups: list[list[OcrToken]]
    ) -> tuple[tuple[str, ...], tuple[tuple[float, float], ...]] | None:
        width, height = self.window.width, self.window.height
        anchors = []
        tabs = []
        for label, group in zip(self.labels, groups, strict=True):
            if not 1 <= len(group) <= 2 or any(
                t.icon_grid
                or not t.confidence >= MIN_CONFIDENCE
                or safe_local_point(t, self.window) is None
                for t in group
            ):
                return None
            ordered = sorted(group, key=lambda t: t.y)
            if len(ordered) == 2:
                if not 0.05 <= ordered[0].y / height <= 0.30:
                    return None
            else:
                anchors.append(label)
            tab = ordered[-1]
            if not 0.86 <= tab.y / height <= 0.985:
                return None
            tabs.append(tab)
        if len(anchors) < 3 or len(tabs) != 4:
            return None
        if tabs[0].x > 0.26 * width or tabs[-1].x < 0.74 * width:
            return None
        if max(t.y for t in tabs) - min(t.y for t in tabs) > 0.025 * height:
            return None
        if any(not 0.13 <= (b.x - a.x) / width <= 0.31 for a, b in zip(tabs, tabs[1:])):
            return None
        return tuple(anchors), tuple((t.x, t.y) for t in tabs)

    def report(self, reason: str | None) -> dict[str, Any]:
        return {**super().report(reason), "policy": "clock-tabs"}
