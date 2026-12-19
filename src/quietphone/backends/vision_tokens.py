"""Convert Vision-style normalized boxes to window-local points."""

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
