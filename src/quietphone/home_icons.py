"""Ground a Home Screen label in its own frame. No pixels leave this module.

The search ranges are proportions of a portrait window, expressed on a
400-unit-wide working image. They bound the edge search, never the tap point.
A label needs its own four measured sides and agreement with nearby cells.
"""

from collections.abc import Callable
from dataclasses import dataclass, replace

from quietphone.config import MIN_CONFIDENCE
from quietphone.models import IconBox, OcrToken

FRAME_WIDTH = 400
_COLUMNS = (60, 153, 247, 340)
_STRIDE = 4 * FRAME_WIDTH


def top_hit_heading(token: OcrToken, width: float, height: float) -> bool:
    return token.y < height * 0.22 and token.x < width * 0.55


def siri_heading(token: OcrToken, width: float, height: float) -> bool:
    return token.y < height * 0.26 and token.x < width * 0.5


@dataclass(frozen=True)
class _Cell:
    index: int
    x: int
    y: int
    column: int


def _cells(tokens: list[OcrToken], scale: float, height: int) -> list[_Cell]:
    cells = []
    for i, token in enumerate(tokens):
        x, y = round(token.x * scale), round(token.y * scale)
        if not (token.confidence >= MIN_CONFIDENCE and 102 <= y < 0.85 * height):
            continue
        if token.width * scale > 96 or token.height * scale > 23:
            continue
        column = min(_COLUMNS, key=lambda c: abs(c - x))
        if abs(column - x) <= 12:
            cells.append(_Cell(i, x, y, column))
    return cells


def _edge(frame: bytearray, lo: int, hi: int, center: int, *, vertical: bool) -> int | None:
    """Find a sustained straight boundary, discounting a logo or corner badge.

    At least 13 of 17 samples must show contrast. The color transition
    must also have a consistent direction along the edge. Absolute
    contrast alone accepts noise, where the direction keeps reversing.
    """
    step, along = (4, _STRIDE) if vertical else (_STRIDE, 4)
    best = 0
    location = None
    for pos in range(lo, hi + 1):
        start = pos * step + (center - 16) * along
        contrasts = []
        red = green = blue = strength = weak = 0
        for offset in range(start, start + 34 * along, 2 * along):
            a, b = offset - step, offset
            contrast = max(
                abs(frame[a] - frame[b]),
                abs(frame[a + 1] - frame[b + 1]),
                abs(frame[a + 2] - frame[b + 2]),
            )
            a, b = a - step, b + step
            dr = frame[a] - frame[b]
            dg = frame[a + 1] - frame[b + 1]
            db = frame[a + 2] - frame[b + 2]
            red += dr
            green += dg
            blue += db
            outer = max(abs(dr), abs(dg), abs(db))
            strength += outer
            total = outer + contrast
            if total < 30:
                weak += 1
                # The fifth-smallest contrast can no longer reach 30.
                # Only reject a candidate early. Winners still need all 17.
                if weak == 5:
                    break
            contrasts.append(total)
        if weak == 5 or strength < 17 * 10 or 2 * max(abs(red), abs(green), abs(blue)) < strength:
            continue
        contrasts.sort()
        score = contrasts[4] + contrasts[8]
        if contrasts[4] >= 30 and score > best:
            best, location = score, pos
    return location


def _box(frame: bytearray, cell: _Cell) -> IconBox | None:
    x, y = cell.x, cell.y
    bottom = _edge(frame, y - 20, y - 6, x, vertical=False)
    if bottom is None:
        return None
    left = _edge(frame, x - 40, x - 20, bottom - 30, vertical=True)
    right = _edge(frame, x + 20, x + 40, bottom - 30, vertical=True)
    if left is None or right is None:
        return None
    width = right - left
    cx = (left + right) / 2
    if not (50 <= width <= 72 and abs(cx - x) <= 7):
        return None
    top = _edge(frame, bottom - width - 4, bottom - width + 4, round(cx), vertical=False)
    if top is None:
        return None
    return IconBox(cx, (top + bottom) / 2, width, bottom - top)


def _nearby(cell: _Cell, other: _Cell) -> bool:
    dy = abs(cell.y - other.y)
    return dy <= 7 or any(90 * n <= dy <= 122 * n for n in (1, 2, 3))


def _supported(cell: _Cell, cells: list[_Cell], boxes: dict[int, IconBox]) -> bool:
    peers = [p for p in cells if p.index in boxes and _nearby(cell, p)]
    if len({p.column for p in peers}) < 3:
        return False
    same_row = [p for p in peers if abs(cell.y - p.y) <= 7]
    if not same_row and not any(p.column == cell.column for p in peers):
        return False
    if len(same_row) == len(peers):
        return len({p.column for p in peers}) == 4
    return any(a.column != b.column and abs(a.y - b.y) <= 7 for a in peers for b in peers)


def _consistent(cell: _Cell, cells: list[_Cell], boxes: dict[int, IconBox]) -> bool:
    """Reject a square that disagrees with the cell size and caption spacing of its peers."""
    own = boxes[cell.index]
    peers = set()
    for other in cells:
        box = boxes.get(other.index)
        if box is None or not _nearby(cell, other):
            continue
        if (
            abs(own.width - box.width) <= 5
            and abs(own.height - box.height) <= 6
            and abs((cell.y - own.y) - (other.y - box.y)) <= 6
        ):
            peers.add(other.column)
    return len(peers) >= 3


def _dock_row(frame: bytearray, rows: int) -> bool:
    """Require three aligned squares with matching dimensions below the Home pill."""
    for gap in (38, 46, 30, 54, 22, 14):
        boxes = [
            box
            for x in range(50, 360, 9)
            if (box := _box(frame, _Cell(0, x, rows - gap + 13, x))) is not None
        ]
        for box in boxes:
            columns = set()
            for other in boxes:
                center = min(_COLUMNS, key=lambda c: abs(c - other.x))
                if (
                    abs(other.x - center) <= 19
                    and abs(other.width - box.width) <= 4
                    and abs(other.y - box.y) <= 4
                    and abs(other.width - other.height) <= 4
                ):
                    columns.add(center)
            if len(columns) >= 3:
                return True
    return False


def annotate_icons(
    tokens: list[OcrToken],
    width: float,
    height: float,
    pixels: bytearray | Callable[[], bytearray],
) -> list[OcrToken]:
    """Return transient geometry only. Do not decode an image for ordinary text lists."""
    scale = FRAME_WIDTH / width
    rows = round(height * scale)
    headers = [
        t
        for t in tokens
        if t.text.casefold().strip() in {"가장 연관성 높은 항목", "top hit", "top hits"}
        and t.confidence >= MIN_CONFIDENCE
        and top_hit_heading(t, width, height)
    ]
    if len(headers) == 1:
        frame = pixels() if callable(pixels) else pixels
        if len(frame) != rows * _STRIDE:
            raise ValueError("Unexpected image size")
        result = list(tokens)
        from quietphone.symbols import clear_icon

        for i, token in enumerate(tokens):
            if 0.82 < token.y / height < 0.965 and 0.1 < token.x / width < 0.55:
                clear = clear_icon(frame, FRAME_WIDTH, round(token.y * scale), scale)
                if clear:
                    result[i] = replace(token, clear_icon=clear)
            if not (
                0.18 <= (token.y - headers[0].y) / width <= 0.31
                and 0.13 <= token.x / width <= 0.87
                and token.width < width * 0.29
                and token.height < width * 0.06
                and token.confidence >= MIN_CONFIDENCE
            ):
                continue
            x, y = round(token.x * scale), round(token.y * scale)
            if y < 102 or y > rows - 8:
                continue
            icon = _box(frame, _Cell(i, x, y, x))
            if icon:
                measured = IconBox(
                    icon.x / scale, icon.y / scale, icon.width / scale, icon.height / scale
                )
                result[i] = replace(token, spotlight_icon=measured)
        return result
    siri = [
        t
        for t in tokens
        if t.text.casefold().strip() in {"siri 제안", "siri suggestions"}
        and siri_heading(t, width, height)
        and t.confidence >= MIN_CONFIDENCE
    ]
    if len(siri) == 1:
        from quietphone.messages_icon import with_suggestions

        frame = pixels() if callable(pixels) else pixels
        if len(frame) != rows * _STRIDE:
            raise ValueError("Unexpected image size")
        return with_suggestions(tokens, frame, scale, siri[0].y)
    cells = _cells(tokens, scale, rows)
    pill = any(
        t.text.casefold().strip() in {"q 검색", "q. 검색", "q search", "q. search"}
        and 0.79 <= t.y / height <= 0.85
        and 0.46 <= t.x / width <= 0.54
        and t.confidence >= MIN_CONFIDENCE
        for t in tokens
    )
    if not pill and len({c.column for c in cells}) < 3:
        return tokens
    frame = pixels() if callable(pixels) else pixels
    if len(frame) != rows * _STRIDE:
        raise ValueError("Unexpected image size")
    boxes = {c.index: b for c in cells if (b := _box(frame, c)) is not None}
    result = list(tokens)
    for cell in cells:
        if not _supported(cell, cells, boxes):
            continue
        box = boxes.get(cell.index)
        icon = None
        if box is not None and _consistent(cell, cells, boxes):
            icon = IconBox(box.x / scale, box.y / scale, box.width / scale, box.height / scale)
        result[cell.index] = replace(tokens[cell.index], icon_grid=True, icon=icon)
    if sum(t.icon is not None for t in result) >= 3:
        from quietphone.messages_icon import with_dock

        return with_dock(result, frame, scale)
    if pill and _dock_row(frame, rows):
        from quietphone.messages_icon import with_dock

        sparse = with_dock(result, frame, scale)
        sparse.sparse = True
        return sparse
    return result
