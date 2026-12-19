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


def card(path, labels, scale, dark):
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
    for label, x, y, size in labels:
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
def test_generated_screen_uses_production_ocr(tmp_path, scale, dark, screen):
    from quietphone.backends.live_mac import _read_vision

    window = Window(312, 219, "", 0, 0, 400, 866)
    path = tmp_path / "generated.png"
    card(path, cases[screen], scale, dark)
    chat = screen in ("contact-found", "profile")
    tokens = _read_vision(path, 400, 866, chat=chat)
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
