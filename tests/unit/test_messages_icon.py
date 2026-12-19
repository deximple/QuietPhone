"""Synthetic Dock shapes only, with no captured icons."""

import pytest
from tests.unit.test_icon_targets import DARK, LIGHT, draw_icon, grid

from quietphone.home_icons import annotate_icons
from quietphone.models import Window
from quietphone.search_screen import classify

GREEN = (44, 211, 83, 255)
WHITE = (250, 252, 250, 255)


def mark(frame, x, y, *, radius=21, height=17, tail=True, outer=GREEN, inner=WHITE, hole=False):
    draw_icon(frame, x, y, 60, 60, outer)
    for dy in range(-25, 25):
        for dx in range(-25, 25):
            ellipse = (dx / radius) ** 2 + (dy / height) ** 2 <= 1
            if (tail and 10 <= dy <= 20 and -dy + 3 <= dx <= 24 - 1.9 * dy) or ellipse:
                if hole and abs(dx) < 13 and abs(dy) < 11:
                    continue
                pos = 4 * (400 * (y + dy) + x + dx)
                frame[pos : pos + 4] = bytes(inner)


def read(labels, pixels, scale=1):
    tokens = annotate_icons(labels, 400 * scale, 866 * scale, pixels)
    return classify(tokens, Window(10, 12, "", 50, 20, 400 * scale, 866 * scale))


@pytest.mark.parametrize("scale", [0.78, 1, 1.2])
def test_only_measured_messages_bubble_in_dock_is_a_target(scale):
    labels, pixels = grid(scale=scale)
    mark(pixels, 245, 804)
    view = read(labels, pixels, scale)
    assert view.screen == "home" and view.messages_icon == "dock"
    assert abs(view.point[0] - scale * 245) <= 2 and abs(view.point[1] - scale * 804) <= 2


@pytest.mark.parametrize(
    "changes",
    [
        {"tail": False},
        {"hole": True},
        {"height": 22},
        {"height": 12},
        {"outer": (35, 124, 245, 255)},
        {"inner": DARK},
        {"outer": LIGHT},
    ],
)
def test_similar_dock_icons_are_not_targets(changes):
    labels, pixels = grid()
    mark(pixels, 245, 804, **changes)
    assert read(labels, pixels).messages_icon is None


def test_duplicate_or_unanchored_bubbles_are_never_tapped():
    labels, pixels = grid()
    mark(pixels, 245, 804)
    assert read(labels[:1], pixels).messages_icon is None
    mark(pixels, 155, 804)
    assert read(labels, pixels).messages_icon is None


def test_dark_mode_green_bubble_requires_dark_background():
    labels, pixels = grid(bg=LIGHT, fg=DARK)
    mark(pixels, 160, 804, outer=DARK, inner=GREEN)
    assert read(labels, pixels).messages_icon == "dock"
    mark(pixels, 160, 804, outer=WHITE, inner=GREEN)
    assert read(labels, pixels).messages_icon is None


def test_siri_suggestion_requires_unique_green_bubble_with_lower_left_tail():
    from tests.unit.test_operating_path import tok

    labels, pixels = grid()
    header = [tok("Siri 제안", 45, 125), tok("Q. 검색", 77, 800)]
    mark(pixels, 157, 193)
    assert read(header, pixels).screen == "spotlight"
    assert read(header, pixels).messages_icon == "suggestion"
    assert read(header, pixels).point == (157, 193)
    assert read(header[1:], pixels).messages_icon is None
    mark(pixels, 250, 278)
    assert read(header, pixels).messages_icon is None


def test_sparse_home_with_verified_dock_and_search_can_turn_without_granting_taps():
    from tests.unit.test_operating_path import tok

    labels, pixels = grid()
    labels = [*labels[:2], tok("Q 검색", 200, 710)]
    assert read(labels, pixels).screen == "unverified"
    for x in (67, 155, 245, 333):
        draw_icon(pixels, x, 797, 60, 60, LIGHT)
    view = read(labels, pixels)
    assert view.screen == "home" and view.turn and view.point is None
    assert not any(t.icon for t in annotate_icons(labels, 400, 866, pixels))
    assert read(labels[:2], pixels).screen == "unverified"


@pytest.mark.parametrize(
    "color", [DARK, LIGHT, (75, 124, 92, 255), (206, 255, 223, 255), (205, 255, 224, 255)]
)
def test_dock_without_a_green_pixel_skips_connectivity_analysis(monkeypatch, color):
    from quietphone import messages_icon

    def unexpected(*_args):
        pytest.fail("Neither supported bubble style is possible without green pixels")

    monkeypatch.setattr(messages_icon, "regions", unexpected)
    pixels = bytearray(color * (400 * 130))
    assert messages_icon.with_dock([], pixels, 1).dock is None


@pytest.mark.parametrize("color", [(75, 125, 93, 255), (205, 255, 223, 255)])
def test_dock_inclusive_green_thresholds_are_kept(color):
    from quietphone.messages_icon import with_dock

    _, pixels = grid()
    mark(pixels, 245, 804, outer=color)
    assert with_dock([], pixels, 1).dock is not None
