"""Single-window image acquisition for a read-only home check. No desktop fallback."""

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


def encode_image(q: Any, foundation: Any, image: Any) -> bytes:
    """Normalize the display color profile. Full color, no resampling or lossy compression."""
    width, height = q.CGImageGetWidth(image), q.CGImageGetHeight(image)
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
    q.CGContextDrawImage(context, ((0, 0), (width, height)), image)
    normalized = q.CGBitmapContextCreateImage(context)
    if normalized is None:
        raise ValueError("Missing normalized image")
    buf = foundation.NSMutableData.data()
    dest = q.CGImageDestinationCreateWithData(buf, "public.tiff", 1, None)
    if dest is None:
        raise ValueError("Missing encoder")
    q.CGImageDestinationAddImage(dest, normalized, None)
    if not q.CGImageDestinationFinalize(dest):
        raise ValueError("Encoding failed")
    return bytes(buf)
