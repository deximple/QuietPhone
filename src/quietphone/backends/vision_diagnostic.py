"""Explicit offline check of the isolated reader. No device, capture or helper."""

import time
from typing import Any

from quietphone import errors
from quietphone.backends.vision_process import VisionProcess
from quietphone.config import MIN_CONFIDENCE
from quietphone.matching import whole_labels
from quietphone.results import refusal

DIAGNOSTIC_SECONDS = 90.0


def _sample() -> bytes:
    ct: Any = __import__("CoreText")
    q: Any = __import__("Quartz")
    foundation: Any = __import__("Foundation")
    ctx = q.CGBitmapContextCreate(
        None, 400, 220, 8, 400, q.CGColorSpaceCreateDeviceGray(), q.kCGImageAlphaNone
    )
    q.CGContextSetGrayFillColor(ctx, 1.0, 1.0)
    q.CGContextFillRect(ctx, ((0, 0), (400, 220)))
    q.CGContextSetGrayFillColor(ctx, 0.0, 1.0)
    font = ct.CTFontCreateWithName("AppleSDGothicNeo-SemiBold", 32, None)
    for i, word in enumerate(("테스트", "Sample")):
        line = ct.CTLineCreateWithAttributedString(
            foundation.NSAttributedString.alloc().initWithString_attributes_(
                word, {ct.kCTFontAttributeName: font}
            )
        )
        q.CGContextSetTextPosition(ctx, 60, 146 - i * 90)
        ct.CTLineDraw(line, ctx)
    data = foundation.NSMutableData.data()
    target = q.CGImageDestinationCreateWithData(data, "public.png", 1, None)
    q.CGImageDestinationAddImage(target, q.CGBitmapContextCreateImage(ctx), None)
    if not q.CGImageDestinationFinalize(target):
        raise RuntimeError
    return bytes(data)


def measure() -> dict[str, int]:
    """Allow extra time for first-use model initialization on a synthetic picture."""
    frame = _sample()
    worker = VisionProcess()
    timing: dict[str, int] = {}
    deadline = time.monotonic() + DIAGNOSTIC_SECONDS
    try:
        for phase, kind in (("first", "auto"), ("repeat", "auto"), ("fixed", "fixed")):
            start = time.monotonic()
            tokens = worker.read(frame, 400, 220, kind, None, deadline=deadline)
            timing[phase] = round(1000 * (time.monotonic() - start))
            for word in ("테스트", "Sample"):
                hits = whole_labels(tokens, word)
                if len(hits) != 1 or hits[0].confidence < MIN_CONFIDENCE:
                    raise ValueError
    finally:
        worker.close()
    return timing


def check(report: dict[str, Any], *, supported: bool) -> dict[str, Any]:
    data = report["data"]
    try:
        if not supported:
            raise OSError
        timing = measure()
    except Exception as exc:
        data.update(ready=False, input_ready=False, observation_ready=False)
        data["ocr"] = {
            "synthetic": True,
            "ready": False,
            "timeout": isinstance(exc, errors.VisionTimeout),
        }
        return refusal(
            "doctor",
            errors.HOST_FAILURE if supported else errors.UNSUPPORTED_OS,
            "The offline Korean and English OCR check did not pass.",
            "Check macOS and the installed Vision dependencies before using the phone.",
            retry_safe=False,
            data=data,
        )
    data["ocr"] = {"synthetic": True, "ready": True, "timing_ms": timing}
    return report
