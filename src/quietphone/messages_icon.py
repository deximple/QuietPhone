"""Identify a single Messages mark in the Dock of an established Home grid.

Only the bottom strip of the same 400-point RGBA working image is examined.
The app icon must have a saturated green surround or interior, a solid oval of
the expected proportions and a lower-left tail. No fixed Dock slot.
"""

from quietphone.models import IconBox, OcrToken
from quietphone.symbols import regions

_WIDTH = 400


class Suggestions(list[OcrToken]):
    def __init__(self, tokens: list[OcrToken], mark: IconBox | None, state: str):
        super().__init__(tokens)
        self.mark = mark
        self.state = state


class HomeFrame(list[OcrToken]):
    def __init__(self, tokens: list[OcrToken], dock: IconBox | None, state: str):
        super().__init__(tokens)
        self.dock = dock
        self.dock_state = state
        self.sparse = False


def _bubble(component: list[int], surround: set[int]) -> tuple[IconBox | None, int]:
    xs = [p % _WIDTH for p in component]
    ys = [p // _WIDTH for p in component]
    left, right, top, bottom = min(xs), max(xs), min(ys), max(ys)
    width = right - left + 1
    if not (34 <= width <= 52 and 0.76 <= (bottom - top + 1) / width <= 1.05):
        return None, 1
    cx = (left + right) // 2
    middle = [y for x, y in zip(xs, ys, strict=True) if abs(x - cx) <= 1]
    if not middle:
        return None, 1
    cy = (min(middle) + max(middle)) // 2
    height = max(middle) - min(middle) + 1
    if not 0.69 <= height / width <= 0.88:
        return None, 2
    # Check both missing pixels and excess fill against the detected oval.
    predicted = {
        _WIDTH * (cy + dy) + cx + dx
        for dy in range(-height // 2, height // 2 + 1)
        for dx in range(-width // 2, width // 2 + 1)
        if (2 * dx / width) ** 2 + (2 * dy / height) ** 2 <= 1
    }
    if len(predicted.intersection(component)) < 0.9 * max(len(predicted), len(component)):
        return None, 3
    # The tail projects outside the lower left of the ellipse.
    tail = sum(
        x < cx - width * 0.18
        and y > cy + height * 0.37
        and ((x - cx) * 2 / width) ** 2 + ((y - cy) * 2 / height) ** 2 > 1.12
        for x, y in zip(xs, ys, strict=True)
    )
    if tail < 5:
        return None, 4
    side = round(width / 0.71)
    margins = [
        [(cx + dx) + (cy + dy) * _WIDTH for dx in (-r, r) for dy in range(-10, 11)]
        + [(cx + dx) + (cy + dy) * _WIDTH for dx in range(-10, 11) for dy in (-r, r)]
        for r in (round(side * 0.40), round(side * 0.43))
    ]
    if any(sum(p in surround for p in ring) < len(ring) * 0.80 for ring in margins):
        return None, 5
    return IconBox(cx, cy, side, side), 6


def _recognize(frame: bytearray, scale: float, start: int, end: int) -> tuple[IconBox | None, str]:
    rows = len(frame) // (4 * _WIDTH)
    start, end = max(start, 0), min(end, rows)
    first, stop = start * _WIDTH, end * _WIDTH
    rgb = tuple(frame[first * 4 + i : stop * 4 : 4] for i in range(3))
    # Both supported styles require green, either in the mark or around it.
    # Exclude an impossible strip before flood-filling a large white background.
    green = {
        p
        for p, (r, g, b) in enumerate(zip(*rgb, strict=True), first)
        if g >= 125 and g - r >= 50 and g - b >= 32
    }
    if not green:
        return None, "no-mark"
    white, dark = set(), set()
    for p, (r, g, b) in enumerate(zip(*rgb, strict=True), first):
        if r >= 209 and g >= 209 and b >= 209 and max(r, g, b) - min(r, g, b) <= 40:
            white.add(p)
        if r <= 100 and g <= 100 and b <= 100:
            dark.add(p)
    best = 0
    matches = []
    for mask, surround in ((white, green), (green, dark)):
        for component in regions(mask, _WIDTH, 600):
            if len(component) > 2100:
                continue
            box, stage = _bubble(component, surround)
            best = max(best, stage)
            if box and 35 <= box.x <= 365 and 30 <= end - box.y and box.y - start >= 30:
                matches.append(
                    IconBox(box.x / scale, box.y / scale, box.width / scale, box.height / scale)
                )
    if len(matches) == 1:
        return matches[0], "measured"
    reason = ("no-mark", "bounds", "proportion", "shape", "tail", "surround", "ambiguous")[best]
    return None, reason


def with_dock(tokens: list[OcrToken], frame: bytearray, scale: float) -> HomeFrame:
    rows = len(frame) // (4 * _WIDTH)
    return HomeFrame(tokens, *_recognize(frame, scale, max(round(rows * 0.845), rows - 130), rows))


def with_suggestions(
    tokens: list[OcrToken],
    frame: bytearray,
    scale: float,
    header_y: float,
) -> Suggestions:
    start = round(header_y * scale) + 10
    return Suggestions(tokens, *_recognize(frame, scale, start, start + 205))
