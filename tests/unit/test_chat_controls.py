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


def test_a_separate_draft_crop_must_preserve_contradictions_and_security_cues():
    from quietphone.chat_screen import ChatPanel, isolate_input
    from quietphone.matching import screen_blocks_input
    from quietphone.models import OcrToken

    plus = OcrToken("+", 0.75, 43, 821, 50, 20)
    typed = OcrToken("Hello", 1, 124, 822, 52, 18)

    def panel(*row):
        return ChatPanel(list(row), composer=(115, 822), send=(370, 822))

    for crop in (
        [],
        [tok("Other", 124, 822)],
        [typed, typed],
        [tok("Hello", 201, 822)],
        [tok("Hello", 125, 822, 0.2)],
    ):
        assert isolate_input(panel(plus, typed), 400, lambda _: crop) == [plus, typed]
    assert isolate_input(panel(plus, typed), 400, lambda _: [typed]) == [typed]
    blocked = isolate_input(panel(plus, typed), 400, lambda _: [tok("Passcode", 129, 821)])
    assert screen_blocks_input(blocked) == "sensitive"
    merged = OcrToken("+ Hello", 0.75, 85, 822, 150, 21)
    assert isolate_input(panel(merged), 400, lambda _: [typed]) == [typed]
    assert isolate_input(panel(merged, typed), 400, lambda _: [typed]) == [merged, typed]


def test_an_existing_integer_is_not_discarded_as_a_caret():
    from quietphone.chat_screen import ChatPanel, isolate_input
    from quietphone.models import OcrToken

    merged = OcrToken("+ 1", 0.77, 45, 822, 65, 22)
    panel = ChatPanel([merged], composer=(115, 822), caret=(72, 822))
    assert isolate_input(panel, 400, lambda _: [tok("1", 72, 822)]) == [merged]
    assert isolate_input(panel, 400, lambda _: []) == []
    assert not analyze_chat([tok("Example", 200, 130)], room_image(content=True), W, H).caret


def test_merged_draft_cannot_hide_a_suffix_or_contradict_a_confident_read():
    from quietphone.chat_screen import ChatPanel, isolate_input
    from quietphone.matching import screen_blocks_input
    from quietphone.models import OcrToken

    def merged(text, confidence):
        return ChatPanel(
            [OcrToken("+ " + text, confidence, 85, 822, 150, 20)],
            composer=(115, 822),
            send=(370, 822),
        )

    crop = OcrToken("Hello", 1, 130, 822, 60, 20)
    for text, confidence in [("Hello!", 0.5), ("Hallo", 1), ("Other", 0.5)]:
        panel = merged(text, confidence)
        assert isolate_input(panel, 400, lambda _: [crop])[0].text == "+ " + text

    first = merged("Hellb", 0.5)
    reads = iter([[crop], [tok("Hellb", 130, 822)]])
    assert isolate_input(first, 400, lambda _: next(reads))[0].text == "+ Hellb"
    boxes = set()

    def read(box):
        boxes.add(box)
        return [crop]

    assert isolate_input(merged("Hellb", 0.5), 400, read) == [crop]
    assert len(boxes) == 2
    reads = iter([[crop], [tok("Passcode", 130, 822)]])
    blocked = isolate_input(merged("Hellb", 0.5), 400, lambda _: next(reads))
    assert screen_blocks_input(blocked) == "sensitive"
