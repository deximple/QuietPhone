"""End-to-end OCR of invented pixels. This neither captures nor posts to any window."""

import sys

import pytest

from quietphone.models import Window

pytestmark = pytest.mark.skipif(sys.platform != "darwin", reason="Requires Vision")


def synthetic_page(path, *, scale=2, dark=True, grid=True, restored=False):
    import CoreText as ct
    import Quartz as q
    from Foundation import NSURL, NSAttributedString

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
        label = NSAttributedString.alloc().initWithString_attributes_(
            text,
            {ct.kCTFontAttributeName: font, ct.kCTForegroundColorAttributeName: ink},
        )
        line = ct.CTLineCreateWithAttributedString(label)
        advance = ct.CTLineGetTypographicBounds(line, None, None, None)[0]
        q.CGContextSetTextPosition(ctx, x - advance / 2, y - 48)
        ct.CTLineDraw(line, ctx)
    url = NSURL.fileURLWithPath_(str(path))
    dest = q.CGImageDestinationCreateWithURL(url, "public.png", 1, None)
    q.CGImageDestinationAddImage(dest, q.CGBitmapContextCreateImage(ctx), None)
    assert q.CGImageDestinationFinalize(dest)


@pytest.mark.parametrize("dark,scale", [(True, 2), (False, 3)])
def test_vision_maps_korean_label_to_its_own_icon(tmp_path, dark, scale):
    from quietphone.backends.live_mac import _read_capture

    path = tmp_path / "invented.png"
    synthetic_page(path, dark=dark, scale=scale)
    tokens = _read_capture(path, Window(1, 2, "", 0, 0, 400, 866), "find")
    settings = [t for t in tokens if t.text == "설정"]
    assert len(settings) == 1, tokens
    label = settings[0]
    assert label.confidence >= 0.5 and label.y > 265
    assert label.icon_grid and label.icon is not None
    assert abs(label.icon.x - 153) <= 2 and abs(label.icon.y - 234) <= 2


def test_native_list_does_not_become_a_home_screen(tmp_path):
    from quietphone.backends.live_mac import _read_capture

    path = tmp_path / "invented.png"
    synthetic_page(path, grid=False)
    tokens = _read_capture(path, Window(1, 2, "", 0, 0, 400, 866), "find")
    assert tokens and not any(t.icon_grid or t.icon for t in tokens)


def test_real_vision_and_cli_with_a_simulated_window_and_event_sink(tmp_path):
    from tests.unit.test_operating_path import World, busy_mac

    from quietphone.backends.live_mac import _read_capture

    before = tmp_path / "grid.png"
    after = tmp_path / "list.png"
    synthetic_page(before)
    synthetic_page(after, grid=False, restored=True)
    world = World(tmp_path, window=Window(582, 271, "iPhone", 83, 169, 400, 866)).armed()
    world.real_time = True
    world.hooks["focus"] = busy_mac
    images = []

    def recognize(window):
        path = after if world.kinds == [1, 2] and world.records[0][4] == (153, 234) else before
        images.append(path)
        return _read_capture(path, window, "tap")

    world.platform._services.recognize = recognize
    result, code = world.run(
        "tap", "--text", "설정", "--target", "home-icon", "--expect-any", "Bluetooth", "About"
    )
    assert code == 0 and result["effect"] == "verified", result
    assert result["data"]["verification"]["matched"] == ["About"]
    assert world.kinds == [1, 2] and images == [before, before, after, after]
    assert result["focus"]["human_activity_observed"]


@pytest.mark.parametrize("command", ["wait", "verify"])
def test_read_only_labels_skip_icon_pixels_and_keep_confidence(tmp_path, monkeypatch, command):
    from quietphone.backends import live_mac

    path = tmp_path / "grid.png"
    synthetic_page(path)
    window = Window(1, 2, "", 0, 0, 400, 866)
    reference = live_mac._read_capture(path, window, "find")
    assert any(t.icon for t in reference)

    def unexpected(*args):
        pytest.fail("No icon target is used for a text-only observation")

    monkeypatch.setattr(live_mac, "_icon_pixels", unexpected)
    tokens = live_mac._read_capture(path, window, command)
    assert not any(t.icon or t.icon_grid for t in tokens)
    assert [(t.text, t.confidence) for t in tokens] == [(t.text, t.confidence) for t in reference]


def test_restores_independent_korean_list_label_for_readers_only(tmp_path):
    from quietphone.backends.live_mac import _read_capture
    from quietphone.matching import whole_labels
    from quietphone.targets import resolve_target

    path = tmp_path / "mixed-light.png"
    synthetic_page(path, grid=False, dark=False)
    window = Window(1, 2, "", 0, 0, 400, 866)
    for command in ("find", "verify", "wait"):
        hits = whole_labels(_read_capture(path, window, command), "설정")
        assert len(hits) == 1 and hits[0].confidence >= 0.5
        if hits[0].detail_only:
            assert resolve_target(hits[0], window) is None
    assert not any(t.detail_only for t in _read_capture(path, window, "tap"))


def test_empty_caption_crop_does_not_open_a_vision_request(tmp_path, monkeypatch):
    import Vision
    from Foundation import NSURL

    from quietphone.backends import live_mac

    path = tmp_path / "blank-band.png"
    synthetic_page(path, grid=False)
    url = NSURL.fileURLWithPath_(str(path))

    class Unexpected:
        @staticmethod
        def alloc():
            pytest.fail("Uniform background should not open another text request")

    monkeypatch.setattr(Vision, "VNRecognizeTextRequest", Unexpected)
    assert live_mac._detail_vision(url, 400, 866, (230, 400, 72, 32), box_zoom=1) == []
