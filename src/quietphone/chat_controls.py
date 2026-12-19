"""Measure the controls in a portrait, Korean KakaoTalk private chat."""

from collections.abc import Iterator
from statistics import median

from quietphone.models import OcrToken
from quietphone.symbols import bounds, regions

Point = tuple[int, int]


def _marks(luma: bytearray, w: int, x0: int, x1: int, y0: int, y1: int) -> Iterator[list[int]]:
    for dark in (True, False):
        mask = {
            y * w + x
            for y in range(y0, y1)
            for x in range(x0, x1)
            if (luma[y * w + x] < 110 if dark else luma[y * w + x] > 168)
        }
        yield from regions(mask, w, 24)


def _back(luma: bytearray, w: int, h: int) -> Point | None:
    arrows = []
    for region in _marks(luma, w, 6, round(0.13 * w), round(0.112 * h), round(0.205 * h)):
        a, t, b, d = bounds(region, w)
        if not (7 <= b - a <= 16 and 14 <= d - t <= 27 and 0.44 <= (b - a) / (d - t) <= 0.86):
            continue
        cy = (t + d) / 2
        if all(abs(p % w - a - abs(p // w - cy)) <= 3.5 for p in region):
            arrows.append((round((a + b) / 2), round(cy)))
    return arrows[0] if len(arrows) == 1 else None


def _plus(luma: bytearray, w: int, h: int) -> Point | None:
    crosses = []
    for region in _marks(luma, w, 8, round(0.116 * w), round(0.862 * h), round(0.965 * h)):
        a, t, b, d = bounds(region, w)
        if not (12 <= b - a <= 24 and 12 <= d - t <= 24 and abs(b - a - (d - t)) <= 3):
            continue
        x, y = round((a + b) / 2), round((t + d) / 2)
        if all(abs(p % w - x) <= 2 or abs(p // w - y) <= 2 for p in region) and all(
            y * w + x + i in region and (y + i) * w + x in region for i in range(-5, 6)
        ):
            crosses.append((x, y))
    return crosses[0] if len(crosses) == 1 else None


def _yellow(frame: bytearray, p: int) -> bool:
    r, g, b = frame[p * 4 : p * 4 + 3]
    return r >= 209 and g >= 178 and g - b >= 95 and r - b >= 108 and -8 <= r - g <= 55


def _send(frame: bytearray, luma: bytearray, w: int, y: int) -> Point | None:
    fill = {
        j * w + i
        for j in range(y - 24, y + 25)
        for i in range(round(0.835 * w), w)
        if _yellow(frame, j * w + i)
    }
    marks = []
    for region in regions(fill, w, 312):
        a, t, b, d = bounds(region, w)
        if not (
            25 <= b - a <= 43
            and abs(b - a - (d - t)) <= 3
            and 0.6 <= len(region) / ((b - a + 1) * (d - t + 1)) <= 0.83
        ):
            continue
        cx, cy = round((a + b) / 2), round((t + d) / 2)
        if abs(cy - y) > 4:
            continue
        dark = {
            (x, j)
            for x in range(-10, 11)
            for j in range(-10, 11)
            if luma[(cy + j) * w + cx + x] < 106
        }
        if not 20 <= len(dark) <= 105:
            continue
        if (
            all(any((x, j) in dark for x in range(-2, 3)) for j in range(-5, 6))
            and all(any((x, j) in dark for j in range(-5, 2)) for x in (-5, -4, 4, 5))
            and not any(abs(x) > 3 and j >= 3 for x, j in dark)
        ):
            marks.append((cx, cy))
    return marks[0] if len(marks) == 1 else None


def _blank(luma: bytearray, w: int, y: int) -> tuple[bool, Point | None]:
    # A caret can cover two pixels plus an antialiased edge. Refuse a draft
    # even if Vision missed it. Never type over a photograph or a saved reply.
    strip = range(round(0.15 * w), round(0.735 * w))
    colors = [luma[y * w + x] for x in strip]
    bg = median(colors)
    ink = {x for x in strip if any(abs(luma[j * w + x] - bg) > 28 for j in range(y - 9, y + 10))}
    if not ink:
        return True, None
    if len(ink) > 3 or min(ink) >= 0.21 * w or max(ink) - min(ink) != len(ink) - 1:
        return False, None
    if len(ink) == 3:
        edges = [abs(luma[y * w + i] - bg) for i in (min(ink), max(ink))]
        if min(edges) > 0.46 * abs(luma[y * w + min(ink) + 1] - bg):
            return False, None
    if all(abs(luma[j * w + x] - bg) > 28 for x in ink for j in range(y - 7, y + 8)):
        return True, (min(ink), y)
    return False, None


def _outgoing(
    tokens: list[OcrToken], frame: bytearray, w: int, scale: float, cy: int
) -> tuple[OcrToken, ...]:
    bubbles = []
    for token in tokens:
        x, y = round(token.x * scale), round(token.y * scale)
        if not (w * 0.5 < x < w * 0.937 and cy - 0.36 * w < y < cy - 10):
            continue
        dx = round(token.width * scale / 2) + 5
        dy = round(token.height * scale / 2) + 4
        if (
            x + dx >= w
            or x - dx < 0.18 * w
            or y + dy >= cy
            or y - dy < 0
            or not all(
                _yellow(frame, (y + j) * w + x + i)
                for i, j in ((0, -dy), (0, dy), (-dx, 0), (dx, 0))
            )
        ):
            continue
        if all(_yellow(frame, (y + j) * w + round(0.936 * w)) for j in (-3, 0, 3)):
            bubbles.append(token)
    return tuple(bubbles)


def controls(tokens: list[OcrToken], frame: bytearray, w: int, scale: float):
    h = len(frame) // (w * 4)
    luma = frame[1::4]
    back = _back(luma, w, h)
    plus = _plus(luma, w, h)

    def point(p: Point | None) -> Point | None:
        return (round(p[0] / scale), round(p[1] / scale)) if p else None

    if not back or not plus:
        return point(back), None, None, (), None
    cx, cy = plus
    send = _send(frame, luma, w, cy)
    blank, caret = _blank(luma, w, cy)
    composer = (cx + round(0.225 * w), cy) if send or blank else None
    return (
        point(back),
        point(composer),
        point(send),
        _outgoing(tokens, frame, w, scale, cy),
        point(caret),
    )
