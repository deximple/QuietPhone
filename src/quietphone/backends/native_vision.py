"""Native text and box measurements for a supplied image. No window or input APIs."""

import os
from functools import cache
from typing import Any

from quietphone.backends.vision_process import Box
from quietphone.models import OcrToken

# VNRequestTextRecognitionLevelAccurate in VNRecognizeTextRequest.h.
_ACCURATE = 0


@cache
def _text_classes() -> tuple[Any, Any]:
    """The two public Vision classes needed for full-frame text from NSData."""
    # Only the arm64 binding was verified without the wrapper's BOOL metadata.
    # Other ABIs use the standard PyObjC method signatures from the start.
    if os.uname().machine == "arm64":
        try:
            foundation: Any = __import__("Foundation")
            objc: Any = __import__("objc")
            bundle = foundation.NSBundle.bundleWithPath_(
                "/System/Library/Frameworks/Vision.framework"
            )
            if bundle is not None and bundle.load():
                return objc.lookUpClass("VNRecognizeTextRequest"), objc.lookUpClass(
                    "VNImageRequestHandler"
                )
        except Exception:
            # Only binding lookup can fall back. Never reissue a failed request.
            pass
    vision: Any = __import__("Vision")
    return vision.VNRecognizeTextRequest, vision.VNImageRequestHandler


def _succeeded(result: object) -> bool:
    # PyObjC returns a BOOL before the full wrapper is loaded and (BOOL, NSError)
    # with its out-argument metadata. A tuple containing False is also truthy.
    return result is True or (
        isinstance(result, tuple) and len(result) == 2 and result[0] is True and result[1] is None
    )


def _profile_actions(candidate: Any) -> list[tuple[str, float, float, float, float, float]]:
    from quietphone.backends.vision_tokens import profile_actions

    def measure(start: int, length: int) -> tuple[float, float, float, float] | None:
        part, error = candidate.boundingBoxForRange_error_((start, length), None)
        if error or part is None:
            return None
        b = part.boundingBox()
        return float(b.origin.x), float(b.origin.y), float(b.size.width), float(b.size.height)

    return profile_actions(str(candidate.string()), float(candidate.confidence()), measure)


def image_data(frame: bytes | bytearray) -> Any:
    foundation: Any = __import__("Foundation")
    return foundation.NSData.dataWithBytes_length_(frame, len(frame))


def recognize_words(
    frame: bytes | bytearray,
    width: float,
    height: float,
    kind: str,
    box_local: Box | None,
) -> list[OcrToken]:
    image = image_data(frame)
    if kind in ("caption", "detail"):
        return _detail_vision(
            image, width, height, box_local, box_zoom=1 if kind == "caption" else 6
        )
    if kind in {"auto", "system", "fixed"}:
        request_type, handler_type = _text_classes()
    else:
        # Chat needs the range metadata in the full wrapper.
        vision: Any = __import__("Vision")
        request_type = vision.VNRecognizeTextRequest
        handler_type = vision.VNImageRequestHandler
    request = request_type.alloc().init()
    if kind != "system":
        request.setRecognitionLanguages_(["ko-KR", "en-US"])
    request.setRecognitionLevel_(_ACCURATE)
    if kind in {"auto", "system"} and hasattr(request, "setAutomaticallyDetectsLanguage_"):
        request.setAutomaticallyDetectsLanguage_(True)
    handler = handler_type.alloc().initWithData_options_(image, None)
    if not _succeeded(handler.performRequests_error_([request], None)):
        raise RuntimeError("Vision could not read the capture")
    from quietphone.backends.vision_tokens import tokens_from_normalized

    rows: list[tuple[str, float, float, float, float, float]] = []
    for observation in request.results() or []:
        top = observation.topCandidates_(1)
        if not top:
            continue
        if kind == "chat":
            parts = _profile_actions(top[0])
            if parts:
                rows.extend(parts)
                continue
        box = observation.boundingBox()
        rows.append(
            (
                str(top[0].string()),
                float(top[0].confidence()),
                float(box.origin.x),
                float(box.origin.y),
                float(box.size.width),
                float(box.size.height),
            )
        )
    return tokens_from_normalized(rows, width, height)


def _detail_vision(
    data: Any,
    width: float,
    height: float,
    box_local: tuple[float, float, float, float] | None = None,
    *,
    box_zoom: int = 6,
) -> list[OcrToken]:
    """Read a small control in the original image. No new capture or file write."""
    vision: Any = __import__("Vision")
    q: Any = __import__("Quartz")
    source = q.CGImageSourceCreateWithData(data, None)
    if source is None:
        raise RuntimeError("Unreadable control image")
    image = q.CGImageSourceCreateImageAtIndex(source, 0, None)
    if image is None:
        raise RuntimeError("Missing control image")
    iw, ih = q.CGImageGetWidth(image), q.CGImageGetHeight(image)
    top = round(ih * 0.29)
    bottom = round(ih * 0.802)
    left, span, zoom = 0, iw, 3
    if box_local:
        x, y, bw, bh = box_local
        left, top, span, bottom = (
            round(x * iw / width),
            round(y * ih / height),
            round(bw * iw / width),
            round((y + bh) * ih / height),
        )
        if left < 0 or left + span > iw or top < 0 or bottom > ih:
            return []
        zoom = box_zoom
    if span <= 0 or bottom <= top:
        raise ValueError("Empty control region")
    crop = q.CGImageCreateWithImageInRect(image, ((left, top), (span, bottom - top)))
    w, h = span * zoom, (bottom - top) * zoom
    if crop is None or w * h > 32 * 1024 * 1024:
        raise ValueError("Invalid control region")
    # The small read-only caption pass can encounter an intentionally empty cell.
    # Only a byte-identical solid fill can skip OCR. Keep all faint marks.
    pixels = bytearray(w * h * 4) if zoom == 1 else None
    ctx = q.CGBitmapContextCreate(
        pixels, w, h, 8, 4 * w, q.CGColorSpaceCreateDeviceRGB(), q.kCGImageAlphaPremultipliedLast
    )
    if ctx is None:
        raise RuntimeError("Missing control context")
    q.CGContextSetInterpolationQuality(ctx, q.kCGInterpolationHigh)
    q.CGContextDrawImage(ctx, ((0, 0), (w, h)), crop)
    if pixels is not None and pixels == pixels[:4] * (w * h):
        return []
    detail = q.CGBitmapContextCreateImage(ctx)
    request = vision.VNRecognizeTextRequest.alloc().init()
    request.setRecognitionLanguages_(["ko-KR", "en-US"])
    request.setRecognitionLevel_(vision.VNRequestTextRecognitionLevelAccurate)
    request.setMinimumTextHeight_(0.005)
    handler = vision.VNImageRequestHandler.alloc().initWithCGImage_options_(detail, None)
    ok, _ = handler.performRequests_error_([request], None)
    if not ok:
        raise RuntimeError("Could not read small controls")
    result = []
    for observation in request.results() or []:
        labels = observation.topCandidates_(1)
        if not labels:
            continue
        box = observation.boundingBox()
        result.append(
            OcrToken(
                str(labels[0].string()),
                float(labels[0].confidence()),
                (left + (box.origin.x + box.size.width / 2) * span) * width / iw,
                (top + (1 - box.origin.y - box.size.height / 2) * (bottom - top)) * height / ih,
                box.size.width * span * width / iw,
                box.size.height * (bottom - top) * height / ih,
            )
        )
    return result
