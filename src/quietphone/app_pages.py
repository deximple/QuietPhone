"""Only a leftward Home page change, from an observed gap between apps."""

from dataclasses import dataclass

from quietphone.matching import normalized_label
from quietphone.models import OcrToken, Window
from quietphone.targets import resolve_target


@dataclass(frozen=True)
class PageTurn:
    start: int
    end: int
    y: int

    def fits(self, window: Window) -> bool:
        return (
            0.65 <= self.start / window.width <= 0.84
            and 0.16 <= self.end / window.width <= 0.35
            and 0.12 <= self.y / window.height <= 0.86
        )


def home_page(
    tokens: list[OcrToken],
    window: Window,
    search: OcrToken | None = None,
) -> tuple[PageTurn | None, frozenset[str]]:
    items = [
        (normalized_label(token.text), token.icon)
        for token in tokens
        if resolve_target(token, window, "home-icon") is not None
    ]
    names = frozenset(name for name, _ in items)
    boxes = sorted((box for _, box in items if box is not None), key=lambda box: box.x)
    for first in boxes:
        row = [b for b in boxes if abs(b.y - first.y) < 0.01 * window.width]
        if len(row) != 4:
            continue
        if not all(
            0.195 <= (b.x - a.x) / window.width <= 0.27
            and b.x - a.x - (a.width + b.width) / 2 >= 0.036 * window.width
            for a, b in zip(row, row[1:])
        ):
            continue
        turn = PageTurn(
            round((row[2].x + row[3].x) / 2),
            round((row[0].x + row[1].x) / 2),
            round(sum(b.y for b in row) / 4),
        )
        if turn.fits(window):
            return turn, names
    # Pages with widgets may not have one complete four-icon row. Require the
    # centred Home search pill and clear space on both sides of that same band.
    if (
        search is not None
        and 0.79 <= search.y / window.height <= 0.85
        and max((b.y + b.height / 2 for b in boxes), default=0) < search.y - 0.06 * window.width
        and search.width < 0.28 * window.width
        and not any(
            t is not search and abs(t.y - search.y) <= 0.06 * window.width + t.height / 2
            for t in tokens
        )
    ):
        half = window.width * 0.24
        turn = PageTurn(round(search.x + half), round(search.x - half), round(search.y))
        if turn.fits(window):
            return turn, names
    return None, names
