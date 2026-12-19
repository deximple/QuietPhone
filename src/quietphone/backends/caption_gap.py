"""At most one independent crop for an isolated hole in a regular text layout."""

import re
from collections.abc import Callable
from dataclasses import replace
from statistics import median

from quietphone.config import MIN_CONFIDENCE
from quietphone.matching import screen_blocks_input
from quietphone.models import OcrToken

Box = tuple[float, float, float, float]


def _axis(points: list[float], tolerance: float) -> list[float]:
    clusters: list[list[float]] = []
    for point in sorted(points):
        if not clusters or point - clusters[-1][0] > tolerance:
            clusters.append([])
        clusters[-1].append(point)
    return [median(group) for group in clusters]


def _regular(points: list[float], low: float, high: float, unit: float) -> bool:
    deltas = [b - a for a, b in zip(points, points[1:])]
    step = median(deltas)
    return low * unit <= step <= high * unit and all(abs(d - step) <= 4 * unit for d in deltas)


def _hole(items: list[OcrToken], unit: float) -> tuple[float, float] | None:
    xs = _axis([t.x for t in items], 4 * unit)
    ys = _axis([t.y for t in items], 4 * unit)
    if len(xs) == 1 and len(ys) == len(items):
        gaps = [b - a for a, b in zip(ys, ys[1:])]
        i = gaps.index(max(gaps))
        if i == 0 or i == len(gaps) - 1:
            return None
        y = (ys[i] + ys[i + 1]) / 2
        if _regular(sorted([*ys, y]), 38, 112, unit):
            return xs[0], y
    if len(xs) != 4 or len(ys) < 3 or len(items) + 1 != len(xs) * len(ys):
        return None
    if not _regular(xs, 72, 108, unit) or not _regular(ys, 70, 142, unit):
        return None
    empty = []
    for x in xs:
        for y in ys:
            matches = [t for t in items if abs(t.x - x) <= 4 * unit and abs(t.y - y) <= 4 * unit]
            if not matches:
                empty.append((x, y))
            elif len(matches) > 1:
                return None
    return empty[0] if len(empty) == 1 else None


def supplement(
    tokens: list[OcrToken], width: float, height: float, read: Callable[[Box], list[OcrToken]]
) -> list[OcrToken]:
    """Only the pixels can supply a word. No query or target is available here."""
    if not 6 <= len(tokens) <= 40 or width <= 0:
        return tokens
    unit = width / 400
    items = [
        t
        for t in tokens
        if t.confidence >= MIN_CONFIDENCE
        and 6 * unit <= t.height <= 22 * unit
        and 4 * unit <= t.width <= 85 * unit
        and 65 * unit < t.y < height - 45 * unit
    ]
    if len(items) < 6 or not (point := _hole(items, unit)):
        return tokens
    x, y = point
    if not 36 * unit <= x <= width - 36 * unit:
        return tokens
    # Even a weak existing reading at this location vetoes recovery.
    if any(
        abs(t.x - x) <= t.width / 2 + 22 * unit and abs(t.y - y) <= t.height / 2 + 6 * unit
        for t in tokens
    ):
        return tokens
    if screen_blocks_input(tokens):
        return tokens
    detail = read((x - 36 * unit, y - 16 * unit, 72 * unit, 32 * unit))
    if screen_blocks_input(detail):
        return [*tokens, *(replace(t, detail_only=True) for t in detail)]
    if len(detail) != 1:
        return tokens
    word = detail[0]
    if (
        word.confidence >= MIN_CONFIDENCE
        and re.fullmatch("[가-힣]{2,8}", word.text)
        and abs(word.x - x) <= 6 * unit
        and abs(word.y - y) <= 5 * unit
        and 9 * unit <= word.width <= 66 * unit
        and 6 * unit <= word.height <= 22 * unit
    ):
        return [*tokens, replace(word, detail_only=True)]
    return tokens
