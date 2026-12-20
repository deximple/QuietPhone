"""Deterministic, offline examples for the end-to-end reader benchmark."""

from typing import Any


def page(
    *,
    scale: int = 2,
    dark: bool = True,
    grid: bool = True,
    restored: bool = False,
    diagnostic: bool = False,
) -> bytes:
    ct: Any = __import__("CoreText")
    q: Any = __import__("Quartz")
    foundation: Any = __import__("Foundation")

    width, height = 400 * scale, 866 * scale
    ctx = q.CGBitmapContextCreate(
        None,
        width,
        height,
        8,
        width * 4,
        q.CGColorSpaceCreateDeviceRGB(),
        q.kCGImageAlphaPremultipliedLast,
    )
    q.CGContextScaleCTM(ctx, scale, scale)
    bg = 0.08 if dark else 0.93
    fg = 1.0 if dark else 0.03
    q.CGContextSetRGBFillColor(ctx, bg, bg, bg, 1.0)
    q.CGContextFillRect(ctx, ((0, 0), (400, 866)))
    ink = q.CGColorCreateGenericRGB(fg, fg, fg, 1)
    font = ct.CTFontCreateWithName("AppleSDGothicNeo-SemiBold", 13, None)
    names = [
        "Maps",
        "Notes",
        "Clock",
        "Files",
        "Music",
        "설정",
        "Books",
        "Store",
        "Home",
        "Mail",
        "Health",
        "Photos",
    ]
    if restored:
        names[5] = "About"
    for i, text in enumerate(names):
        x = (60, 153, 247, 340)[i % 4] if grid else 85
        y = 866 - (128 + 106 * (i // 4) if grid else 82 + 58 * i)
        if grid:
            q.CGContextSetRGBFillColor(ctx, 0.62, 0.46, 0.70, 1)
            rect = q.CGPathCreateWithRoundedRect(((x - 30, y - 30), (60, 60)), 14, 14, None)
            q.CGContextAddPath(ctx, rect)
            q.CGContextFillPath(ctx)
            q.CGContextSetRGBFillColor(ctx, 0.9, 0.9, 0.9, 1)
            q.CGContextFillEllipseInRect(ctx, ((x - 14, y - 14), (28, 28)))
        label = foundation.NSAttributedString.alloc().initWithString_attributes_(
            text,
            {ct.kCTFontAttributeName: font, ct.kCTForegroundColorAttributeName: ink},
        )
        line = ct.CTLineCreateWithAttributedString(label)
        advance = ct.CTLineGetTypographicBounds(line, None, None, None)[0]
        q.CGContextSetTextPosition(ctx, x - advance / 2, y - 48)
        ct.CTLineDraw(line, ctx)
    if diagnostic:
        # Span the full portrait even when most of the grid is empty.
        from quietphone.backends.window_image import encode_image

        q.CGContextSetRGBFillColor(ctx, 0.4, 0.55, 0.72, 1)
        for y in (16, 846):
            q.CGContextFillEllipseInRect(ctx, ((20, y), (5, 5)))
        return encode_image(q, foundation, q.CGBitmapContextCreateImage(ctx))
    data = foundation.NSMutableData.data()
    dest = q.CGImageDestinationCreateWithData(data, "public.png", 1, None)
    q.CGImageDestinationAddImage(dest, q.CGBitmapContextCreateImage(ctx), None)
    if not q.CGImageDestinationFinalize(dest):
        raise RuntimeError("Generated image could not be encoded")
    return bytes(data)
