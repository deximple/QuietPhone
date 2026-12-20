"""Pixel fixtures are made in memory. No phone, screenshots, or image dependencies."""

from dataclasses import replace
from random import Random

import pytest

from quietphone.home_icons import annotate_icons
from quietphone.models import OcrToken

CENTERS = [60, 153, 247, 340]
ROWS = [128, 234, 340]
NAMES = [
    "Maps",
    "Notes",
    "Clock",
    "Files",
    "Music",
    "설정",
    "Books",
    "Store",
    "Home",
    "Mail",
    "Health",
    "Photos",
]
DARK = (17, 28, 43, 255)
LIGHT = (218, 230, 245, 255)


def draw_icon(frame, x, y, width, height, color):
    for dy in range(-height // 2, height // 2):
        for dx in range(-width // 2, width // 2):
            if max(0, abs(dx) - width // 3) ** 2 + max(0, abs(dy) - height // 3) ** 2 > 12**2:
                continue
            offset = 4 * ((y + dy) * 400 + x + dx)
            frame[offset : offset + 4] = bytes(color)


def grid(
    *,
    scale=1.0,
    bg=DARK,
    fg=LIGHT,
    size=60,
    gap=13,
    blanks=(),
    offset=(0, 0),
    target_width=None,
    target_height=None,
    noisy=False,
):
    frame = bytearray(bytes(bg) * (400 * 866))
    labels = []
    if noisy:
        random = Random(13)
        for index in range(0, len(frame), 4):
            frame[index] = random.randrange(0, 64)
    for i, name in enumerate(NAMES):
        x, y = CENTERS[i % 4], ROWS[i // 4]
        dx, dy = offset if name == "설정" else (0, 0)
        if i not in blanks:
            width = (target_width or size) if name == "설정" else size
            height = (target_height or size) if name == "설정" else size
            draw_icon(frame, x + dx, y + dy, width, height, fg)
            draw_icon(frame, x + dx, y + dy, 24, 24, bg)
        labels.append(OcrToken(name, 0.97, scale * x, scale * (y + size / 2 + gap)))
    return labels, frame


def annotated(scale=1.0, **kwargs):
    labels, frame = grid(scale=scale, **kwargs)
    return annotate_icons(labels, 400 * scale, 866 * scale, frame)


@pytest.mark.parametrize("scale", [0.64, 0.98, 1.0, 1.5])
@pytest.mark.parametrize("size,gap", [(52, 10), (60, 12), (68, 17)])
def test_icon_centers_measured_not_constant_offset(scale, size, gap):
    tokens = annotated(scale=scale, size=size, gap=gap)
    assert all(token.icon_grid for token in tokens)
    for i, label in enumerate(tokens):
        assert label.icon is not None
        assert label.icon.x == pytest.approx(CENTERS[i % 4] * scale, abs=1)
        assert label.icon.y == pytest.approx(ROWS[i // 4] * scale, abs=1)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"bg": LIGHT, "fg": DARK},
        {"noisy": True},
        {"blanks": (0, 3, 7, 9, 11)},
        {"offset": (-3, 3)},
    ],
)
def test_grid_evidence_survives_unrelated_blank_cells_and_color_variations(kwargs):
    label = annotated(**kwargs)[5]
    assert label.icon is not None and label.icon_grid
    dx, dy = kwargs.get("offset", (0, 0))
    assert abs(label.icon.x - 153 - dx) <= 1 and abs(label.icon.y - 234 - dy) <= 1


@pytest.mark.parametrize(
    "kwargs",
    [
        {"blanks": [5]},
        {"offset": (20, 0)},
        {"offset": (0, -26)},
        {"target_width": 32},
        {"target_height": 22},
        {"target_width": 88},
        {"target_height": 80},
    ],
)
def test_grid_with_missing_misaligned_or_non_square_target_is_not_tappable(kwargs):
    label = annotated(**kwargs)[5]
    assert label.icon_grid and label.icon is None


def test_no_icon_from_a_list_single_square_or_text_alone():
    tokens, frame = grid()
    for selection in ([tokens[5]], tokens[1::4], tokens[4:6]):
        assert not any(t.icon_grid or t.icon for t in annotate_icons(selection, 400, 866, frame))
    assert not any(t.icon or t.icon_grid for t in annotated(blanks=range(12)))
    assert not any(t.icon or t.icon_grid for t in annotated(blanks=set(range(12)) - {5}))


def test_large_titles_and_low_confidence_text_do_not_supply_grid_evidence():
    labels, frame = grid()
    for changes in ({"confidence": 0.1}, {"width": 135}, {"height": 38}):
        others = [replace(t, **changes) if i != 5 else t for i, t in enumerate(labels)]
        assert not any(t.icon for t in annotate_icons(others, 400, 866, frame))


def test_malformed_pixels_fail_before_any_target_is_returned():
    tokens, frame = grid()
    with pytest.raises(ValueError):
        annotate_icons(tokens, 400, 866, frame[:300])


def test_staggered_unrelated_cards_do_not_supply_home_grid_evidence():
    # Three different card sizes and three different rows do not make an app grid.
    frame = bytearray(bytes(DARK) * (400 * 866))
    labels = []
    for column, row, side in [(60, 128, 52), (153, 234, 60), (247, 340, 68)]:
        draw_icon(frame, column, row, side, side, LIGHT)
        labels.append(OcrToken("card", 0.9, column, row + side / 2 + 12))
    assert not any(t.icon for t in annotate_icons(labels, 400, 866, frame))


def test_sizes_must_agree_with_peers_even_if_one_cell_looks_square():
    tokens, frame = grid(blanks=(5,), size=52)
    draw_icon(frame, 153, 226, 68, 68, LIGHT)
    label = annotate_icons(tokens, 400, 866, frame)[5]
    assert label.icon_grid and label.icon is None


@pytest.mark.parametrize("seed", range(5))
def test_random_texture_above_grid_shaped_text_is_not_a_set_of_icons(seed):
    tokens, _ = grid()
    frame = bytearray(Random(seed).randbytes(4 * 400 * 866))
    frame[3::4] = bytes([255]) * (400 * 866)
    assert not any(t.icon for t in annotate_icons(tokens, 400, 866, frame))


def test_textured_fill_in_one_missing_icon_does_not_borrow_other_cells_evidence():
    tokens, frame = grid(blanks=(5,))
    texture = Random(42)
    for y in range(175, 270):
        start = (y * 400 + 110) * 4
        frame[start : start + 86 * 4] = texture.randbytes(86 * 4)
    result = annotate_icons(tokens, 400, 866, frame)
    assert result[5].icon is None and result[5].icon_grid
    assert result[0].icon is not None


@pytest.mark.parametrize("vertical", [True, False])
@pytest.mark.parametrize("weak", [0, 4, 5, 17])
@pytest.mark.parametrize("threshold", [14, 15, 16])
def test_edge_requires_thirteen_of_seventeen_contrasts(vertical, weak, threshold):
    from quietphone.home_icons import _edge

    frame = bytearray(400 * 100 * 4)
    step, along = (4, 1600) if vertical else (1600, 4)
    for i in range(weak, 17):
        start = 40 * step + (60 - 16 + 2 * i) * along
        frame[start] = frame[start + step] = threshold
    expected = 40 if weak <= 4 and 2 * threshold >= 30 else None
    assert _edge(frame, 40, 40, 60, vertical=vertical) == expected
