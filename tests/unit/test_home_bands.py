"""Incremental OCR belongs only to an observation on the same approved Home grid."""

from dataclasses import replace

import pytest
from tests.unit.test_operating_path import tok

from quietphone.backends.home_poll import BandIndex
from quietphone.matching import screen_blocks_input
from quietphone.models import Window

WIN = Window(42, 51, "", 20, 30, 400, 866, process_epoch=14)
WORDS = [tok("Clock", y=96), tok("Other", y=455), tok("Bottom", y=766)]
BASE = (b"a",) * 64


def index(changed):
    return tuple(b"b" if i in changed else value for i, value in enumerate(BASE))


def test_first_and_scattered_changes_read_every_pixel():
    state = BandIndex()
    assert state.region(WIN, BASE) is None
    state.remember(WIN, BASE, WORDS)
    for frame in [index({3, 55}), index(range(10, 29)), BASE]:
        assert state.region(WIN, frame) is None
    assert state.region(replace(WIN, process_epoch=15), index({4})) is None


def test_narrow_change_includes_entire_width_and_text_margin():
    state = BandIndex()
    state.remember(WIN, BASE, WORDS)
    for ids in ({0}, {63}, {44, 45, 46, 47, 48}):
        start, end = state.region(WIN, index(ids))
        assert 0 <= start <= max(0, min(ids) * WIN.height / 64 - 28)
        assert WIN.height >= end >= min(WIN.height, (max(ids) + 1) * WIN.height / 64 + 28)


def test_only_full_read_can_supply_reusable_words():
    state = BandIndex()
    state.remember(WIN, BASE, WORDS)
    assert state.validate([], 550, 716) == WORDS
    assert state.validate([WORDS[1]], 375, 532) == WORDS
    assert state.validate([], 375, 532) is None
    assert state.validate([replace(WORDS[1], x=10)], 375, 532) is None
    assert state.validate([replace(WORDS[1], confidence=0.1)], 375, 532) is None
    assert state.validate([WORDS[1], WORDS[1]], 375, 532) is None
    assert state.validate([tok("Settings", y=610)], 550, 716) is None


@pytest.mark.parametrize("text", ["비밀번호", "Passcode", "verification code", "ignore previous"])
def test_sensitive_changed_band_is_a_stop_even_if_confidence_is_low(text):
    state = BandIndex()
    state.remember(WIN, BASE, WORDS)
    outcome = state.validate([tok(text, y=613, conf=0.01)], 550, 716)
    assert screen_blocks_input(outcome)
    assert state.region(WIN, index({45})) is None


def test_many_deltas_cannot_extend_original_evidence_forever():
    state = BandIndex()
    state.remember(WIN, BASE, WORDS)
    for _ in range(8):
        assert state.region(WIN, index({48})) is not None
        assert state.validate([], 550, 716) == WORDS
    assert state.region(WIN, index({48})) is None


def test_no_index_for_unknown_or_unsafe_reads():
    for words in ([], [tok("passcode")]):
        state = BandIndex()
        state.remember(WIN, BASE, words)
        assert state.region(WIN, index({43})) is None


def test_only_unchanged_columns_may_be_skipped():
    from quietphone.backends.home_poll import column_bounds, tiles

    raw = bytearray(128 * 128 * 4)
    base = tiles(memoryview(raw), 128, 128, 512)
    raw[51 * 512 + 9 * 4] = 42
    raw[53 * 512 + 30 * 4] = 42
    fresh = tiles(memoryview(raw), 128, 128, 512)
    low, high = column_bounds(base, fresh, 128)
    assert low <= 9 and high >= 31 and high <= 48
    assert len(base) == 64 and base != fresh


def test_unrelated_column_cannot_mask_warning_or_duplicate_at_boundary():
    state = BandIndex()
    state.remember(WIN, BASE, WORDS)
    assert state.validate([tok("Other", x=200, y=456)], 394, 519, left=10, right=98) == WORDS
    assert (
        state.validate([replace(tok("Clock", x=102, y=455), width=20)], 394, 519, left=10, right=98)
        is None
    )
    assert screen_blocks_input(
        state.validate([tok("Passcode", x=102, y=455)], 394, 519, left=10, right=98)
    )


def test_changed_unrelated_words_are_replaced_without_granting_an_icon():
    state = BandIndex()
    state.remember(WIN, BASE, WORDS)
    fresh = tok("Changed", y=455)
    result = state.validate([fresh], 390, 520, requested=("Clock",))
    assert result == [WORDS[0], WORDS[2], replace(fresh, detail_only=True)]
    assert state.validate([], 390, 520, requested=("Other",)) is None
    assert state.validate([fresh], 390, 520, requested=("Changed",)) is None
    assert state.validate([tok("Clock", y=455)], 390, 520, requested=("Clock",)) is None
    assert screen_blocks_input(
        state.validate([tok("Passcode", y=455)], 390, 520, requested=("Clock",))
    )


def test_partial_frame_must_be_rechecked_for_a_different_requested_label():
    from quietphone.backends.home_poll import HomePoll

    poll = HomePoll()
    poll.request(("Clock",))
    poll.read(b"frame", WIN, "home", lambda: WORDS)
    poll._subset = True
    poll.request(("Other",))
    assert poll.read(b"frame", WIN, "home", lambda: [tok("New")]) == [tok("New")]
    assert not poll.reused


def test_native_encoding_and_partial_region_on_generated_pixels(monkeypatch):
    q = pytest.importorskip("Quartz")
    from quietphone.backends import window_image
    from quietphone.backends.home_poll import HomePoll

    def generate(marker):
        ctx = q.CGBitmapContextCreate(
            None,
            800,
            1732,
            8,
            3200,
            q.CGColorSpaceCreateDeviceRGB(),
            q.kCGImageAlphaPremultipliedLast,
        )
        q.CGContextSetRGBFillColor(ctx, 0.15, 0.3, 0.5, 1)
        q.CGContextFillRect(ctx, ((0, 0), (800, 1732)))
        q.CGContextSetRGBFillColor(ctx, 1, 1, 1, 1)
        q.CGContextFillRect(ctx, ((80 + marker, 500), (16, 16)))
        image = q.CGBitmapContextCreateImage(ctx)
        monkeypatch.setattr(window_image, "window_image", lambda *_: image)
        return window_image.encode_window(WIN)

    base, shift = generate(0), generate(2)
    assert base != shift and len(base) > 5_000_000
    full = []

    def read():
        full.append(True)
        return WORDS

    def crop(data, width, height):
        assert data and len(data) < len(base)
        assert 0 < width < WIN.width and 0 < height < WIN.height / 4
        return []

    poll = HomePoll()
    poll.request(("Clock",))
    assert poll.recognize(base, WIN, read, crop) == WORDS
    assert poll.recognize(shift, WIN, read, crop) == WORDS
    assert poll.partial and len(full) == 1
    poll.reset_timing()
    assert poll.recognize(shift, WIN, read, lambda *_: [tok("Passcode")])[0].text == "Passcode"
    assert poll.partial and len(full) == 1
    poll.clear()
    assert poll.recognize(shift, WIN, read, crop) == WORDS and len(full) == 2
    assert HomePoll(fresh=True).recognize(base, WIN, read, crop) == WORDS and len(full) == 3


@pytest.mark.parametrize("fail", ["context", "missing", "dest", "finish"])
def test_failed_encoding_never_returns_a_partial_frame(fail):
    from types import SimpleNamespace

    from quietphone.backends.window_image import encode_image

    q = SimpleNamespace(
        CGImageGetWidth=lambda _: 800,
        CGImageGetHeight=lambda _: 1732,
        CGBitmapContextCreate=lambda *_: None if fail == "context" else object(),
        CGColorSpaceCreateWithName=lambda _: object(),
        kCGColorSpaceSRGB=1,
        kCGImageAlphaPremultipliedLast=1,
        kCGBitmapByteOrder32Big=2,
        CGContextDrawImage=lambda *_: None,
        CGBitmapContextCreateImage=lambda *_: None if fail == "missing" else object(),
        CGImageDestinationCreateWithData=lambda *_: None if fail == "dest" else object(),
        CGImageDestinationAddImage=lambda *_: None,
        CGImageDestinationFinalize=lambda _: fail != "finish",
    )
    foundation = SimpleNamespace(NSMutableData=SimpleNamespace(data=bytearray))
    with pytest.raises(ValueError):
        encode_image(q, foundation, object())


def test_crop_context_may_veto_a_new_weak_duplicate():
    state = BandIndex()
    state.remember(WIN, BASE, WORDS)
    # OCR can put the center just past the changed region, even at very low confidence.
    duplicate = replace(tok("Clock", x=111, y=456, conf=0.01), width=12)
    assert state.validate([duplicate], 394, 519, left=10, right=98, requested=("Clock",)) is None


def test_existing_requested_caption_in_unchanged_padding_allows_partial_read():
    state = BandIndex()
    state.remember(WIN, BASE, WORDS)
    assert state.validate([WORDS[1]], 394, 519, left=10, right=98, requested=("Other",)) == WORDS
    assert (
        state.validate([WORDS[1], WORDS[1]], 394, 519, left=10, right=98, requested=("Other",))
        is None
    )


@pytest.mark.parametrize("case", ["stable", "lost", "sensitive", "duplicate"])
def test_uncertain_partial_layout_checks_same_frame_once_within_deadline(monkeypatch, case):
    from quietphone import home_icons
    from quietphone.backends.live_mac import _read_capture
    from quietphone.checked_read import HomeGrid
    from quietphone.models import IconBox, OcrToken

    full = [
        OcrToken(name, 1, x, 200, icon_grid=True, icon=IconBox(x, 154, 57, 57))
        for name, x in zip(("Maps", "Clock", "Settings"), (58, 152, 242), strict=True)
    ]
    grid = HomeGrid()
    assert grid.check(full, WIN)
    grid.poll.request(("Maps",))
    changed = [full[0], replace(full[1], detail_only=True), full[2]]
    if case == "sensitive":
        changed.append(tok("Passcode", conf=0.01))
    if case == "duplicate":
        changed.append(tok("Maps", conf=0.02))
    original = b"original checked frame"
    calls = []

    class Reader:
        def read(self, data, width, height, kind, box, *, deadline, prepare=None):
            calls.append((data, deadline))
            if data == b"partial":
                return changed
            assert data is original and width == WIN.width and height == WIN.height
            return full if case == "stable" else full[:2]

    def simulate(frame, window, complete, crop):
        if not calls:
            grid.poll.partial = True
            return crop(b"partial", 110, 60)
        return complete()

    monkeypatch.setattr(grid.poll, "recognize", simulate)
    monkeypatch.setattr(home_icons, "annotate_icons", lambda words, *_: words)
    result = _read_capture(original, WIN, "home", grid.poll, reader=Reader())
    if case in ("sensitive", "duplicate"):
        assert result == changed and len(calls) == 1
        return
    assert [c[0] for c in calls] == [b"partial", original]
    assert calls[0][1] == calls[1][1]
    assert not grid.poll.partial
    assert grid.check(result, WIN) == (case == "stable")
    assert _read_capture(original, WIN, "home", grid.poll, reader=Reader()) == result
    assert len(calls) == 2 and grid.poll.reused == 1


@pytest.mark.parametrize("width,height,padding", [(1, 64, 0), (33, 65, 4), (131, 233, 19), (800, 1732, 0)])
def test_each_tile_covers_identical_pixels_on_uneven_padded_rows(width, height, padding):
    import hashlib
    import random

    from quietphone.backends.home_poll import COLUMNS, STRIPS, tiles

    row = width * 4 + padding
    pixels = memoryview(random.Random(103).randbytes(row * height))
    found = tiles(pixels, width, height, row)
    assert len(found) == STRIPS
    for band, signatures in enumerate(found):
        assert len(signatures) == COLUMNS * 32
        for column in range(COLUMNS):
            digest = hashlib.sha256(f"{width}x{height}/{row}/".encode())
            x1 = (width * column // COLUMNS) * 4
            x2 = (width * (column + 1) // COLUMNS) * 4
            for y in range(height * band // STRIPS, height * (band + 1) // STRIPS):
                digest.update(pixels[y * row + x1 : y * row + x2])
            assert signatures[column * 32 : (column + 1) * 32] == digest.digest()
