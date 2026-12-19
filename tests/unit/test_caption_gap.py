"""An empty position suggests only where to run OCR. It supplies no text or input."""

from dataclasses import replace

import pytest

from quietphone.backends.caption_gap import supplement
from quietphone.matching import safe_local_point, screen_blocks_input, whole_labels
from quietphone.models import OcrToken, Window
from quietphone.targets import resolve_target


def token(x, y, text="item", conf=0.75):
    return OcrToken(text, conf, x, y, 30, 14)


def column():
    return [token(85, 120 + i * 58) for i in range(10) if i != 5]


def grid():
    return [
        token(60 + i * 93, 160 + j * 110) for i in range(4) for j in range(3) if (i, j) != (2, 1)
    ]


@pytest.mark.parametrize("rows,x,y", [(column, 85, 410), (grid, 246, 270)])
def test_only_independently_recognized_words_are_added(rows, x, y):
    source = rows()
    boxes = []

    def recognize(rect):
        boxes.append(rect)
        return [token(x + 1, y - 1, "알림")]

    merged = supplement(source, 400, 866, recognize)
    assert len(boxes) == 1 and len(merged) == len(source) + 1
    left, top, w, h = boxes[0]
    assert left + w / 2 == pytest.approx(x) and top + h / 2 == pytest.approx(y)
    assert merged[:-1] == source and merged[-1].text == "알림"
    window = Window(1, 2, "", 0, 0, 400, 866)
    assert safe_local_point(merged[-1], window) is None
    assert resolve_target(merged[-1], window) is None


@pytest.mark.parametrize(
    "source",
    [
        column()[:4],
        column() + [token(85, 410, conf=0.1)],
        column()[1:4] + column()[5:],
        column() + [token(85, 410)],
        grid()[1:],
        grid() + [token(246, 270)],
        grid() + [token(246, 270, conf=0.1)],
        column() + [token(80, 50, "Passcode")],
        [replace(t, x=14) for t in column()],
        [replace(t, y=t.y + 6 * i * i) for i, t in enumerate(column())],
    ],
)
def test_no_crop_for_uncertain_or_filled_layouts(source):
    assert supplement(source, 400, 866, lambda _: pytest.fail("unexpected crop")) == source


@pytest.mark.parametrize(
    "detail",
    [
        [],
        [token(85, 410, "설정", 0.1)],
        [token(85, 410, "설정"), token(91, 409, "도구")],
        [token(110, 410, "설정")],
        [token(85, 426, "설정")],
        [token(85, 410, "A123")],
        [replace(token(85, 410, "설정"), width=90)],
        [token(85, 410, "설")],
    ],
)
def test_no_guess_for_empty_weak_or_misaligned_crops(detail):
    assert supplement(column(), 400, 866, lambda _: detail) == column()


def test_extra_duplicate_remains_ambiguous_and_safety_cues_are_not_dropped():
    tokens = column()
    tokens[0] = replace(tokens[0], text="알림")
    merged = supplement(tokens, 400, 866, lambda _: [token(85, 410, "알림")])
    assert len(whole_labels(merged, "알림")) == 2
    blocked = supplement(
        tokens, 400, 866, lambda _: [token(85, 410, "Passcode", 0.1), token(85, 410, "도구")]
    )
    assert screen_blocks_input(blocked)
