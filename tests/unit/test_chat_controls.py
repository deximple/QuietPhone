"""Programmatic UI samples, no retained device frames."""

import pytest
from tests.unit.test_operating_path import tok

from quietphone.chat_screen import analyze_chat
from quietphone.symbols import clear_icon

W, H = 400, 880
INK = (20, 20, 20)
FILL = (255, 235, 25)


def canvas():
    img = bytearray(bytes((250, 250, 250, 255)) * (W * H))

    def pixel(x, y, c=INK):
        i = (y * W + x) * 4
        img[i : i + 3] = bytes(c)

    return img, pixel


@pytest.mark.parametrize("handle,ready", [(False, False), (True, True)])
def test_header_requires_one_magnifying_glass(handle, ready):
    img, pixel = canvas()
    for y in range(-10, 11):
        for x in range(-10, 11):
            if 7**2 <= x * x + y * y <= 9**2:
                pixel(305 + x, 130 + y)
    if handle:
        for i in range(6, 13):
            for dx in (-1, 0, 1):
                pixel(305 + i + dx, 130 + i)
    tokens = analyze_chat([tok("친구", 50, 130)], img, W, H)
    assert bool(tokens.search) is ready


@pytest.mark.parametrize("cross,ready", [(True, True), (False, False)])
def test_clear_requires_a_disk_with_cross(cross, ready):
    img, pixel = canvas()
    for y in range(-10, 11):
        for x in range(-10, 11):
            if x * x + y * y <= 8**2 and not (cross and abs(x) == abs(y) <= 3):
                pixel(330 + x, 811 + y)
    assert bool(clear_icon(img, W, 811, 1)) is ready


def room_image(*, angle=True, plus=True, content=False, send=False, arrow=True, bubble=False):
    img, pixel = canvas()
    if angle:
        for dy in range(-9, 10):
            for dx in (-1, 0, 1):
                pixel(20 + abs(dy) + dx, 130 + dy)
    if plus:
        for i in range(-8, 9):
            for j in (-1, 0, 1):
                pixel(26 + i, 822 + j)
                pixel(26 + j, 822 + i)
    if content:
        for i in range(85, 142):
            for j in range(817, 825):
                pixel(i, j)
    if send:
        for y in range(-19, 20):
            for x in range(-19, 20):
                if x * x + y * y < 17**2:
                    pixel(370 + x, 822 + y, FILL)
                if arrow and (
                    (abs(x) <= 1 and -7 <= y <= 7) or (abs(abs(x) - y - 7) <= 1 and -7 <= y <= -1)
                ):
                    pixel(370 + x, 822 + y)
    if bubble:
        for y in range(743, 778):
            for x in range(245, 382):
                pixel(x, y, FILL)
    return img


def test_chat_measures_back_and_composer_and_refuses_non_empty_field():
    base = [tok("Example", 200, 130)]
    panel = analyze_chat(base, room_image(), W, H)
    assert panel.back and panel.composer and not panel.send
    assert not analyze_chat(base, room_image(angle=False), W, H).back
    assert not analyze_chat(base, room_image(plus=False), W, H).composer
    assert not analyze_chat(base, room_image(content=True), W, H).composer


def test_send_needs_measured_dark_up_arrow_and_exact_outgoing_on_yellow():
    base = [tok("Example", 200, 130), tok("Lunch", 120, 822)]
    panel = analyze_chat(base, room_image(content=True, send=True), W, H)
    assert panel.send and panel.composer
    assert not analyze_chat(base, room_image(content=True, send=True, arrow=False), W, H).send
    base = [tok("Example", 200, 130), tok("Lunch", 310, 760)]
    assert analyze_chat(base, room_image(bubble=True), W, H).outgoing == (base[1],)
    assert not analyze_chat(base, room_image(), W, H).outgoing


def test_only_a_vertical_insertion_bar_in_the_empty_input_marks_it_focused():
    img = room_image()
    base = [tok("Example", 200, 130)]
    assert not analyze_chat(base, img, W, H).caret
    for y in range(813, 832):
        i = (y * W + 72) * 4
        img[i : i + 3] = bytes(INK)
    panel = analyze_chat(base, img, W, H)
    assert panel.caret and panel.composer
    for y in range(813, 832):
        i = (y * W + 83) * 4
        img[i : i + 3] = bytes(INK)
    panel = analyze_chat(base, img, W, H)
    assert not panel.caret and not panel.composer


def test_separate_components_across_opposite_frame_edges():
    from quietphone.symbols import regions

    mask = {6, 7, 8, 9, 10, 11}
    assert {tuple(sorted(v)) for v in regions(mask, 8, 2)} == {(6, 7), (8, 9, 10, 11)}
