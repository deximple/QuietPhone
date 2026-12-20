"""Single-window image acquisition for guarded live and Home Screen checks. No desktop fallback."""

from functools import cached_property
from typing import Any

from quietphone.config import BUNDLE_ID
from quietphone.models import Window


class HomeFrame:
    """Keep the decoded image local to one capture, including any fallback."""

    def __init__(self, frame: bytes) -> None:
        self.frame = frame

    @cached_property
    def image(self) -> Any:
        from quietphone.backends.native_vision import image_data

        q: Any = __import__("Quartz")
        src = q.CGImageSourceCreateWithData(image_data(self.frame), None)
        image = q.CGImageSourceCreateImageAtIndex(src, 0, None) if src is not None else None
        if image is None:
            raise ValueError("Invalid home image")
        return image


def window_image(q: Any, window: Window) -> Any:
    ident = window.window_id
    if (
        type(ident) is not int
        or not 0 < ident < 2**32
        or window.bundle_id != BUNDLE_ID
        or window.pid <= 0
        or window.layer != 0
        or not 0 < window.width < window.height <= 4096
    ):
        raise ValueError("Invalid window")
    image = q.CGWindowListCreateImage(
        q.CGRectNull,
        q.kCGWindowListOptionIncludingWindow,
        ident,
        q.kCGWindowImageBoundsIgnoreFraming | q.kCGWindowImageBestResolution,
    )
    if image is None:
        raise ValueError("Window capture unavailable")
    width, height = q.CGImageGetWidth(image), q.CGImageGetHeight(image)
    if width * height > 15 * 1024 * 1024 or not any(
        abs(width - window.width * scale) <= 2 and abs(height - window.height * scale) <= 2
        for scale in (1, 2, 3)
    ):
        raise ValueError("Unexpected capture scale")
    return image


def encode_window(window: Window) -> bytes:
    q: Any = __import__("Quartz")
    foundation: Any = __import__("Foundation")
    objc: Any = __import__("objc")
    with objc.autorelease_pool():
        return encode_image(q, foundation, window_image(q, window))


def encode_live_window(window: Window) -> tuple[bytes, bool]:
    """Return the only frame and whether its entire image was doubled for OCR."""
    q: Any = __import__("Quartz")
    foundation: Any = __import__("Foundation")
    objc: Any = __import__("objc")
    with objc.autorelease_pool():
        return encode_live_image(q, foundation, window_image(q, window), window.width)


def encode_live_image(q: Any, foundation: Any, image: Any, points: float) -> tuple[bytes, bool]:
    width, height = q.CGImageGetWidth(image), q.CGImageGetHeight(image)
    # At 1x Vision can miss small Home Screen captions. Interpolate
    # the entire small portrait uniformly. The coordinate space stays in points.
    if width <= 512 and height <= 1280 and abs(width - points) <= 2:
        return encode_image(q, foundation, image, double=True), True
    # At native Retina scales preserve the color profile and original size.
    return _encode(q, foundation, image, "public.png"), False


def encode_image(q: Any, foundation: Any, image: Any, *, double: bool = False) -> bytes:
    """Normalize the display color profile and use lossless encoding."""
    width, height = q.CGImageGetWidth(image), q.CGImageGetHeight(image)
    if double:
        width, height = width * 2, height * 2
    context = q.CGBitmapContextCreate(
        None,
        width,
        height,
        8,
        width * 4,
        q.CGColorSpaceCreateWithName(q.kCGColorSpaceSRGB),
        q.kCGImageAlphaPremultipliedLast | q.kCGBitmapByteOrder32Big,
    )
    if context is None:
        raise ValueError("Missing image context")
    if double:
        q.CGContextSetInterpolationQuality(context, q.kCGInterpolationHigh)
    q.CGContextDrawImage(context, ((0, 0), (width, height)), image)
    normalized = q.CGBitmapContextCreateImage(context)
    if normalized is None:
        raise ValueError("Missing normalized image")
    return _encode(q, foundation, normalized, "public.tiff")


def _encode(q: Any, foundation: Any, image: Any, uti: str) -> bytes:
    buf = foundation.NSMutableData.data()
    dest = q.CGImageDestinationCreateWithData(buf, uti, 1, None)
    if dest is None:
        raise ValueError("Missing encoder")
    q.CGImageDestinationAddImage(dest, image, None)
    if not q.CGImageDestinationFinalize(dest):
        raise ValueError("Encoding failed")
    return bytes(buf)
