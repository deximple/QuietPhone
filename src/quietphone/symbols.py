"""Small visual controls. Return only measured points for a known screen."""

from collections.abc import Iterator

from quietphone.models import IconBox


def regions(mask: set[int], w: int, minimum: int) -> Iterator[list[int]]:
    """Consume a flat mask with four-way connectivity, excluding row wraps."""
    while mask:
        points = [mask.pop()]
        for p in points:
            column = p % w
            for neighbor in (
                p - 1 if column else -1,
                p + 1 if column + 1 < w else -1,
                p - w,
                p + w,
            ):
                if neighbor in mask:
                    mask.remove(neighbor)
                    points.append(neighbor)
        if len(points) >= minimum:
            yield points


def bounds(region: list[int], w: int) -> tuple[int, int, int, int]:
    xs = [p % w for p in region]
    ys = [p // w for p in region]
    return min(xs), min(ys), max(xs), max(ys)


def clear_icon(frame: bytearray, w: int, cy: int, scale: float) -> IconBox | None:
    """Filled disk containing two diagonals with a contrasting background."""
    h = len(frame) // (4 * w)
    if cy < 21 or cy > h - 22:
        return None
    luma = frame[1::4]
    hits = []
    for y in range(cy - 5, cy + 6):
        for x in range(round(0.62 * w), round(0.96 * w)):
            mid = y * w + x
            sides = [luma[mid + k] for k in (4, -4, 4 * w, -4 * w, 5, -5, 5 * w, -5 * w)]
            avg = sum(sides) / 8
            if max(sides) - min(sides) > 40 or abs(avg - luma[mid]) < 40:
                continue
            dark = 1 if avg > luma[mid] else -1
            crosses = [
                (avg - luma[mid + i * w + j]) * dark
                for i in (-2, -1, 1, 2)
                for j in (-abs(i), abs(i))
            ]
            if min(crosses) < 15 or sum(crosses) / 8 < 38:
                continue
            for r in range(6, 13):
                offsets = (1, -1, w, -w)
                inside = [luma[mid + k * (r - 2)] for k in offsets]
                outside = [luma[mid + k * (r + 2)] for k in offsets]
                if (
                    max(abs(a - avg) for a in inside) < 32
                    and min((avg - a) * dark for a in outside) > 36
                ):
                    hits.append((x, y, r))
                    break
    if not hits:
        return None
    xs, ys, rs = zip(*hits, strict=True)
    if max(xs) - min(xs) > 3 or max(ys) - min(ys) > 3:
        return None
    size = 2 * max(rs) / scale
    return IconBox(sum(xs) / len(xs) / scale, sum(ys) / len(ys) / scale, size, size)
