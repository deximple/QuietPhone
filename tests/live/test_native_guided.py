"""Opt-in Vision compatibility check with invented labels and no input."""

import os
import sys

import pytest

from quietphone.chat_screen import classify_chat
from quietphone.models import Window
from quietphone.search_screen import classify

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(
        sys.platform != "darwin" or os.environ.get("QUIETPHONE_LIVE_READONLY") != "1",
        reason="Opt-in native Vision check",
    ),
]


@pytest.fixture(scope="module")
def read_generated():
    from quietphone.backends.live_mac import _read_capture
    from quietphone.backends.vision_process import VisionProcess

    worker = VisionProcess()

    def read(path, window, command, poll=None):
        return _read_capture(path.read_bytes(), window, command, poll, reader=worker)

    try:
        yield read
    finally:
        worker.close()


def card(path, labels, scale, dark, state=None):
    import CoreText as ct
    import Quartz as q
    from Foundation import NSURL, NSAttributedString

    w, h = 400 * scale, 866 * scale
    ctx = q.CGBitmapContextCreate(
        None, w, h, 8, w * 4, q.CGColorSpaceCreateDeviceRGB(), q.kCGImageAlphaPremultipliedLast
    )
    q.CGContextScaleCTM(ctx, scale, scale)
    bg, fg = (0.08, 0.98) if dark else (0.94, 0.02)
    q.CGContextSetRGBFillColor(ctx, bg, bg, bg, 1.0)
    q.CGContextFillRect(ctx, ((0, 0), (400, 866)))
    if state:

        def rect(x, y, w, h, c):
            q.CGContextSetRGBFillColor(ctx, *c, 1.0)
            q.CGContextFillRect(ctx, ((x, 866 - y - h), (w, h)))

        ink = (fg, fg, fg)
        yellow = (1, 0.92, 0.10)
        for dy in range(-9, 10):
            rect(19 + abs(dy), 130 + dy, 3, 1, ink)
        rect(18, 821, 17, 3, ink)
        rect(25, 814, 3, 17, ink)
        if state == "focused":
            rect(71, 813, 2, 19, ink)
        if state == "draft-ready":
            q.CGContextSetRGBFillColor(ctx, *yellow, 1.0)
            q.CGContextFillEllipseInRect(ctx, ((353, 866 - 839), (34, 34)))
            for y in range(-7, 0):
                rect(369 - (y + 7), 822 + y, 3, 1, (0.05, 0.05, 0.05))
                rect(369 + (y + 7), 822 + y, 3, 1, (0.05, 0.05, 0.05))
            rect(369, 815, 3, 15, (0.05, 0.05, 0.05))
        if state == "outgoing":
            rect(214, 735, 171, 43, yellow)
    for label, x, y, size in labels:
        if state == "outgoing" and y > 700:
            fg = 0.04
        ink = q.CGColorCreateGenericRGB(fg, fg, fg, 1)
        font = ct.CTFontCreateWithName("AppleSDGothicNeo-SemiBold", size, None)
        text = NSAttributedString.alloc().initWithString_attributes_(
            label, {ct.kCTFontAttributeName: font, ct.kCTForegroundColorAttributeName: ink}
        )
        line = ct.CTLineCreateWithAttributedString(text)
        adv = ct.CTLineGetTypographicBounds(line, None, None, None)[0]
        q.CGContextSetTextPosition(ctx, x - adv / 2, 866 - y - size * 0.33)
        ct.CTLineDraw(line, ctx)
    url = NSURL.fileURLWithPath_(str(path))
    dest = q.CGImageDestinationCreateWithURL(url, "public.png", 1, None)
    q.CGImageDestinationAddImage(dest, q.CGBitmapContextCreateImage(ctx), None)
    assert q.CGImageDestinationFinalize(dest)


cases = {
    "results": [
        ("메시지", 78, 131, 22),
        ("취소", 353, 809, 17),
        ("회의", 95, 809, 17),
        ("오늘 회의 장소", 153, 310, 16),
        ("회의 자료 확인", 168, 432, 16),
    ],
    "empty-search": [
        ("최근 검색", 86, 135, 20),
        ("대화", 53, 285, 19),
        ("취소", 353, 809, 17),
        ("검색", 96, 809, 17),
    ],
    "contact-found": [
        ("테스트", 98, 134, 17),
        ("취소", 347, 134, 17),
        ("친구", 50, 196, 16),
        ("테스트", 108, 250, 18),
        ("채팅방", 61, 463, 16),
    ],
    "profile": [
        ("테스트", 193, 531, 21),
        ("1:1 채팅", 104, 754, 16),
        ("보이스톡", 198, 754, 16),
        ("페이스톡", 290, 754, 16),
    ],
}


@pytest.mark.parametrize("scale", [2, 3])
@pytest.mark.parametrize("dark", [False, True])
@pytest.mark.parametrize("screen", list(cases))
def test_generated_screen_uses_production_ocr(tmp_path, scale, dark, screen, read_generated):

    window = Window(312, 219, "", 0, 0, 400, 866)
    path = tmp_path / "generated.png"
    card(path, cases[screen], scale, dark)
    chat = screen in ("contact-found", "profile")
    tokens = read_generated(path, window, "chat" if chat else "search")
    view = (
        classify_chat(tokens, window, "테스트")
        if chat
        else classify(tokens, window, "회의" if screen == "results" else None)
    )
    assert view.screen == screen
    if screen == "results":
        assert len(view.matches) == 2
    if screen == "profile":
        assert view.point and abs(view.point[0] - 104) < 22 and abs(view.point[1] - 754) < 8


@pytest.mark.parametrize("scale", [2, 3])
@pytest.mark.parametrize("dark", [False, True])
@pytest.mark.parametrize("state", ["one-to-one", "focused", "draft-ready", "outgoing"])
@pytest.mark.parametrize("body", ["회의 준비?", "hello there"])
def test_generated_private_room_never_confuses_the_plus_or_caret_with_a_draft(
    tmp_path, scale, dark, state, body, read_generated
):

    path = tmp_path / "room.png"
    window = Window(312, 219, "", 0, 0, 400, 866)
    labels = [("테스트", 200, 130, 18)]
    if state == "outgoing":
        labels.append((body, 305, 756, 16))
    if state == "draft-ready":
        labels.append((body, 132, 822, 16))
    card(path, labels, scale, dark, state)
    tokens = read_generated(path, window, "chat")
    view = classify_chat(tokens, window, "테스트", body)
    if state == "focused":
        assert view.screen == "one-to-one" and view.field is not None
    else:
        assert view.screen == state
    if state == "draft-ready":
        assert view.point and abs(view.point[0] - 370) < 3
        assert classify_chat(tokens, window, "테스트", body + ".").screen == "unverified"
    if state == "outgoing":
        assert classify_chat(tokens, window, "테스트", body + ".").screen != "outgoing"


@pytest.mark.parametrize("warning", ["비밀번호", "Passcode", "결제", "인증번호"])
@pytest.mark.parametrize("dark", [False, True])
def test_repeated_general_frame_never_hides_a_new_barrier(tmp_path, warning, dark, read_generated):
    from quietphone.backends.frame_poll import FramePoll
    from quietphone.matching import screen_blocks_input

    window = Window(312, 219, "", 0, 0, 400, 866)
    poll = FramePoll()
    first, second = tmp_path / "first.png", tmp_path / "second.png"
    labels = [("General", 86, 135, 20), ("검색", 84, 205, 17), ("Continue", 110, 402, 17)]
    card(first, labels, 2, dark)
    second.write_bytes(first.read_bytes())
    tokens = read_generated(first, window, "tap", poll)
    assert tokens and not screen_blocks_input(tokens)
    assert read_generated(second, window, "tap", poll) == tokens and poll.reused == 1
    card(second, [*labels, (warning, 185, 310, 20)], 2, dark)
    assert screen_blocks_input(read_generated(second, window, "tap", poll)) == "sensitive"
    assert poll.reused == 1
