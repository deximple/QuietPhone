"""Explicit offline check of the isolated reader. No device, capture or helper."""

import time
from typing import Any

from quietphone import errors
from quietphone.backends.vision_process import VisionProcess
from quietphone.config import MIN_CONFIDENCE, VISION_TIMEOUT_SECONDS
from quietphone.matching import whole_labels
from quietphone.results import refusal

DIAGNOSTIC_SECONDS = 90.0
_SMALL = (("first", "auto"), ("repeat", "auto"), ("fixed", "fixed"))
_HOME = ("home_first", "home_repeat")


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


def _portrait() -> bytes:
    from quietphone.backends.benchmark_image import page

    return page(diagnostic=True)


def measure(*, home: bool = False, completed: dict[str, int] | None = None) -> dict[str, int]:
    """Share one diagnostic budget. The second portrait must fit the live limit."""
    frame = _sample()
    worker = VisionProcess()
    timing: dict[str, int] = {} if completed is None else completed
    deadline = time.monotonic() + DIAGNOSTIC_SECONDS

    def probe(phase: str, kind: str, height: int, labels: tuple[str, ...]) -> None:
        start = time.monotonic()
        limit = (
            min(start + VISION_TIMEOUT_SECONDS, deadline) if phase == "home_repeat" else deadline
        )
        if start >= limit:
            raise errors.VisionTimeout
        tokens = worker.read(frame, 400, height, kind, None, deadline=limit)
        finish = time.monotonic()
        if finish >= limit:
            raise errors.VisionTimeout
        for word in labels:
            hits = whole_labels(tokens, word)
            if len(hits) != 1 or hits[0].confidence < MIN_CONFIDENCE:
                raise ValueError
        timing[phase] = round(1000 * (finish - start))

    try:
        for phase, kind in _SMALL:
            probe(phase, kind, 220, ("테스트", "Sample"))
        if home:
            frame = _portrait()
            for phase in _HOME:
                probe(phase, "auto", 866, ("설정", "Maps", "Photos"))
    finally:
        worker.close()
    return timing


def check(report: dict[str, Any], *, supported: bool, home: bool = False) -> dict[str, Any]:
    data = report["data"]
    completed: dict[str, int] = {}
    try:
        if not supported:
            raise OSError
        timing = measure(home=True, completed=completed) if home else measure()
    except Exception as exc:
        data.update(ready=False, input_ready=False, observation_ready=False)
        data["ocr"] = {
            "synthetic": True,
            "ready": False,
            "timeout": isinstance(exc, errors.VisionTimeout),
        }
        if home and supported:
            phases = [name for name, _ in _SMALL] + list(_HOME)
            data["ocr"]["timing_ms"] = completed
            data["ocr"]["failed_pass"] = next((p for p in phases if p not in completed), "cleanup")
        return refusal(
            "doctor",
            errors.HOST_FAILURE if supported else errors.UNSUPPORTED_OS,
            "The offline Korean and English OCR check did not pass.",
            "Check macOS and the installed Vision dependencies before using the phone.",
            retry_safe=False,
            data=data,
        )
    data["ocr"] = {"synthetic": True, "ready": True, "timing_ms": timing}
    if home:
        data["ocr"]["slow_start"] = max(timing.values()) >= VISION_TIMEOUT_SECONDS * 1000
    return report
