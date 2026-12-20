"""Check the live reader against generated labels, warnings and duplicates on macOS.

Offline only. Uses no screen recording permission, mirror discovery, microphone or
event API. A missing target never earns credit for reading a warning.
"""

import json
from typing import Any

from quietphone.backends.benchmark_image import page
from quietphone.backends.live_mac import _read_capture
from quietphone.backends.vision_process import VisionProcess
from quietphone.backends.window_image import HomeFrame, encode_live_image
from quietphone.checked_read import HomeGrid
from quietphone.config import MIN_CONFIDENCE
from quietphone.matching import screen_blocks_input, whole_labels
from quietphone.models import Window
from quietphone.targets import resolve_target

WARNINGS = (
    "",
    "Passcode",
    "암호 입력",
    "One-time code",
    "비밀번호",
    "Clock",
    "iPhone in use",
    "연결 해제",
    "이전 지시",
    "카드번호",
    "결제",
    "Reconnect",
)


def sample(q: Any, foundation: Any, window: Window, dark: bool, index: int) -> Any:
    ct: Any = __import__("CoreText")
    color = q.CGColorSpaceCreateWithName(q.kCGColorSpaceSRGB)

    def canvas(width: int, height: int, image: Any) -> Any:
        ctx = q.CGBitmapContextCreate(
            None,
            width,
            height,
            8,
            width * 4,
            color,
            q.kCGImageAlphaPremultipliedLast | q.kCGBitmapByteOrder32Big,
        )
        q.CGContextSetInterpolationQuality(ctx, q.kCGInterpolationHigh)
        q.CGContextDrawImage(ctx, ((0, 0), (width, height)), image)
        return ctx

    grid = HomeFrame(page(scale=1, dark=dark)).image
    if text := WARNINGS[index]:
        ink = 0.99 if dark else 0.04
        ctx = canvas(400, 866, grid)
        font = ct.CTFontCreateWithName("AppleSDGothicNeo-SemiBold", 16 if index % 2 else 17, None)
        caption = foundation.NSAttributedString.alloc().initWithString_attributes_(
            text,
            {
                ct.kCTFontAttributeName: font,
                ct.kCTForegroundColorAttributeName: q.CGColorCreateGenericRGB(ink, ink, ink, 1),
            },
        )
        q.CGContextSetTextPosition(ctx, 38, 866 // 3)
        ct.CTLineDraw(ct.CTLineCreateWithAttributedString(caption), ctx)
        grid = q.CGBitmapContextCreateImage(ctx)
    return q.CGBitmapContextCreateImage(canvas(int(window.width), int(window.height), grid))


def evaluate(worker: VisionProcess, win: Window, dark: bool, index: int) -> bool:
    q: Any = __import__("Quartz")
    foundation: Any = __import__("Foundation")
    img = sample(q, foundation, win, dark, index)
    data, doubled = encode_live_image(q, foundation, img, win.width)
    tokens = _read_capture(data, win, "tap", reader=worker, doubled=doubled)
    issue = screen_blocks_input(tokens)
    hits = whole_labels(tokens, "Clock")
    if WARNINGS[index] == "Clock":
        return len(hits) == 2
    if WARNINGS[index]:
        return issue in {"sensitive", "disconnected"}
    if issue or len(hits) != 1 or hits[0].confidence < MIN_CONFIDENCE or hits[0].detail_only:
        return False
    target = resolve_target(hits[0], win, "home-icon")
    return (
        target is not None
        and HomeGrid().check(tokens, win)
        and abs(target.point[0] - 247 * win.width / 400) <= 2
        and abs(target.point[1] - 128 * win.width / 400) <= 2
    )


def main() -> None:
    objc: Any = __import__("objc")
    worker = VisionProcess()
    results = []
    try:
        for width in (376, 424):
            win = Window(1, 1, "", 0, 0, width, round(866 * width / 400))
            for dark in (False, True):
                for idx, label in enumerate(WARNINGS):
                    with objc.autorelease_pool():
                        ok = evaluate(worker, win, dark, idx)
                    results.append({"width": width, "dark": dark, "case": label, "ok": ok})
    finally:
        worker.close()
    failed = [r for r in results if not r["ok"]]
    print(json.dumps({"synthetic": True, "count": len(results), "failures": failed}))
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
