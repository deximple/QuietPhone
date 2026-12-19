"""Isolated Vision entry point. Only an inherited socket can supply image bytes."""

import json
import math
import select
import socket
import sys
from pathlib import Path
from typing import Any

if __name__ == "__main__":
    # -I excludes PYTHONPATH, user site and the working directory. Use this exact install.
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from quietphone.backends.vision_process import KINDS, MAX_FRAME, MAX_HEADER, MAX_REPLY, read_exact


def _warm() -> None:
    """A single local word exercises accurate recognition before any capture is available."""
    ct: Any = __import__("CoreText")
    q: Any = __import__("Quartz")
    foundation: Any = __import__("Foundation")

    vision: Any = __import__("Vision")
    ctx = q.CGBitmapContextCreate(
        None, 240, 96, 8, 240, q.CGColorSpaceCreateDeviceGray(), q.kCGImageAlphaNone
    )
    q.CGContextSetGrayFillColor(ctx, 1.0, 1.0)
    q.CGContextFillRect(ctx, ((0, 0), (240, 96)))
    font = ct.CTFontCreateWithName("Helvetica", 30.0, None)
    line = ct.CTLineCreateWithAttributedString(
        foundation.NSAttributedString.alloc().initWithString_attributes_(
            "Sample", {ct.kCTFontAttributeName: font}
        )
    )
    q.CGContextSetGrayFillColor(ctx, 0.0, 1.0)
    q.CGContextSetTextPosition(ctx, 30, 30)
    ct.CTLineDraw(line, ctx)
    image = q.CGBitmapContextCreateImage(ctx)
    req = vision.VNRecognizeTextRequest.alloc().init()
    req.setRecognitionLanguages_(["ko-KR", "en-US"])
    req.setRecognitionLevel_(vision.VNRequestTextRecognitionLevelAccurate)
    if hasattr(req, "setAutomaticallyDetectsLanguage_"):
        req.setAutomaticallyDetectsLanguage_(True)
    handler = vision.VNImageRequestHandler.alloc().initWithCGImage_options_(image, None)
    handler.performRequests_error_([req], None)


def _answer(channel: socket.socket, expected: int) -> None:
    from quietphone.backends.native_vision import recognize_words

    length = int.from_bytes(read_exact(channel, 4))
    if not 0 < length <= MAX_HEADER:
        raise ValueError
    seq, size, width, height, kind, box = json.loads(read_exact(channel, length))
    if (
        type(seq) is not int
        or seq != expected
        or type(size) is not int
        or not 0 < size <= MAX_FRAME
    ):
        raise ValueError
    if kind not in KINDS or not all(
        type(v) in (int, float) and 0 < v <= 16384 for v in (width, height)
    ):
        raise ValueError
    if box is not None and (
        kind not in ("caption", "detail")
        or not isinstance(box, list)
        or len(box) != 4
        or any(type(v) not in (int, float) or not math.isfinite(v) for v in box)
        or min(box) < 0
        or min(box[2:]) <= 0
    ):
        raise ValueError
    if kind == "caption" and box is None:
        raise ValueError
    region = (box[0], box[1], box[2], box[3]) if box is not None else None
    tokens = recognize_words(read_exact(channel, size), width, height, kind, region)
    rows = [[t.text, t.confidence, t.x, t.y, t.width, t.height] for t in tokens]
    response = json.dumps([seq, rows], allow_nan=False).encode("ascii")
    if len(response) > MAX_REPLY:
        raise ValueError
    channel.sendall(len(response).to_bytes(4) + response)


def serve(channel: socket.socket, warm: bool) -> None:
    import objc

    # A fast helper may finish while the frameworks are importing. In that
    # case the actual request takes precedence over the synthetic exercise.
    __import__("Vision")
    if warm and not select.select([channel], [], [], 0)[0]:
        with objc.autorelease_pool():
            try:
                _warm()
            except Exception:
                # Synthetic preparation is optional. Real OCR must succeed independently.
                pass
    seq = 0
    while True:
        seq += 1
        with objc.autorelease_pool():
            _answer(channel, seq)


if __name__ == "__main__":
    with socket.socket(fileno=int(sys.argv[1])) as sock:
        if sock.family != socket.AF_UNIX:
            raise SystemExit(2)
        try:
            serve(sock, sys.argv[2] == "warm")
        except ConnectionError:
            pass
