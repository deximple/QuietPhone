"""Convert Vision-style normalized boxes to window-local points."""

from collections.abc import Callable

from quietphone.config import MIN_CONFIDENCE
from quietphone.models import OcrToken


def tokens_from_normalized(
    rows: list[tuple[str, float, float, float, float, float]],
    width: float,
    height: float,
) -> list[OcrToken]:
    tokens: list[OcrToken] = []
    for text, confidence, origin_x, origin_y, box_width, box_height in rows:
        center_x = (origin_x + box_width / 2) * width
        center_y = (1 - origin_y - box_height / 2) * height
        tokens.append(
            OcrToken(
                text=text,
                confidence=confidence,
                x=center_x,
                y=center_y,
                width=box_width * width,
                height=box_height * height,
            )
        )
    return tokens


def merge_detail(tokens: list[OcrToken], detail: list[OcrToken]) -> list[OcrToken]:
    """Keep details, including weak safety cues. Drop only same-place copies."""
    from quietphone.matching import normalized_label

    return [
        *tokens,
        *(
            t
            for t in detail
            if not any(
                normalized_label(orig.text) == normalized_label(t.text)
                and abs(orig.x - t.x) <= 4
                and abs(orig.y - t.y) <= 4
                for orig in tokens
            )
        ),
    ]


def profile_actions(
    text: str,
    confidence: float,
    measure: Callable[[int, int], tuple[float, float, float, float] | None],
) -> list[tuple[str, float, float, float, float, float]]:
    """Only separate a known control row when Vision supplies non-overlapping ranges."""
    labels = ("1:1 채팅", "보이스톡", "페이스톡")
    if text != " ".join(labels) or not confidence >= MIN_CONFIDENCE:
        return []
    rows = []
    last_edge = 0.0
    for label in labels:
        part = measure(text.index(label), len(label))
        if not part:
            return []
        left, bottom, width, height = part
        center = left + width / 2
        if not (
            0.095 <= width <= 0.245
            and 0.009 <= height <= 0.052
            and 0.045 <= bottom <= 0.25
            and 0.04 <= left
            and left + width <= 0.96
            and left >= last_edge
            and (rows or center < 0.38)
        ):
            return []
        if rows and (
            abs(rows[0][3] - bottom) > 0.012 or center - (rows[-1][2] + rows[-1][4] / 2) < 0.165
        ):
            return []
        last_edge = left + width
        rows.append((label, confidence, left, bottom, width, height))
    return rows
