"""Compare all pixels with a recent full Home read. No action uses this evidence."""

import hashlib
import math
import struct
from collections.abc import Callable
from dataclasses import replace
from typing import Any

from quietphone.backends.frame_poll import FramePoll
from quietphone.backends.window_image import HomeFrame
from quietphone.config import MIN_CONFIDENCE
from quietphone.matching import normalized_label, screen_blocks_input, whole_label_groups
from quietphone.models import OcrToken, Window

STRIPS = 64
MAX_SPAN = 8
MAX_PARTIAL = 8
MARGIN = 32
COLUMNS = 16


def tiles(raw: memoryview, width: int, height: int, row: int) -> tuple[bytes, ...]:
    """Include every pixel and the format. Keep only fixed-size fingerprints."""
    layout = f"{width}x{height}/{row}/".encode()
    # Unpack one horizontal band at a time. Each field is one column of
    # pixels in a scanline. Preserve the original byte order and skip padding.
    edges = [width * i // COLUMNS * 4 for i in range(COLUMNS + 1)]
    scanline = "".join(f"{edges[i + 1] - edges[i]}s" for i in range(COLUMNS))
    scanline += f"{row - width * 4}x"
    # A nonintegral height needs just two layouts, one scanline apart.
    sizes = {height // STRIPS, (height + STRIPS - 1) // STRIPS}
    unpackers = {size: struct.Struct(scanline * size) for size in sizes}
    strips = []
    for i in range(STRIPS):
        start, end = i * height // STRIPS, (i + 1) * height // STRIPS
        fields = unpackers[end - start].unpack_from(raw, start * row)
        parts = [
            hashlib.sha256(b"".join((layout, *fields[c::COLUMNS]))).digest()
            for c in range(COLUMNS)
        ]
        strips.append(b"".join(parts))
    return tuple(strips)


def column_bounds(
    previous: tuple[bytes, ...], current: tuple[bytes, ...], width: int
) -> tuple[int, int]:
    columns = {
        c
        for a, b in zip(previous, current, strict=True)
        if a != b
        for c in range(COLUMNS)
        if a[32 * c : 32 * (c + 1)] != b[32 * c : 32 * (c + 1)]
    }
    if not columns:
        return 0, width
    return min(columns) * width // COLUMNS, (max(columns) + 1) * width // COLUMNS


class BandIndex:
    def __init__(self) -> None:
        self.window: Window | None = None
        self.signatures: tuple[bytes, ...] = ()
        self.words: tuple[OcrToken, ...] = ()
        self.count = 0

    def remember(
        self, window: Window, signatures: tuple[bytes, ...], words: list[OcrToken]
    ) -> None:
        if not words or screen_blocks_input(words):
            self.window = None
            self.words = ()
            self.signatures = ()
            return
        self.window = window
        self.words = tuple(words)
        self.signatures = signatures
        self.count = 0

    def region(self, window: Window, signatures: tuple[bytes, ...]) -> tuple[float, float] | None:
        if (
            self.window != window
            or len(signatures) != STRIPS
            or len(self.signatures) != STRIPS
            or self.count >= MAX_PARTIAL
        ):
            return None
        changed = [i for i, s in enumerate(signatures) if self.signatures[i] != s]
        if not changed or changed[-1] - changed[0] >= MAX_SPAN:
            return None
        h = window.height
        return max(0, math.floor(changed[0] * h / STRIPS) - MARGIN), min(
            h, math.ceil((changed[-1] + 1) * h / STRIPS) + MARGIN
        )

    def validate(
        self,
        words: list[OcrToken],
        top: float,
        bottom: float,
        *,
        left: float = 0,
        right: float = math.inf,
        requested: tuple[str, ...] = (),
    ) -> list[OcrToken] | None:
        if screen_blocks_input(words):
            self.window = None
            self.words = ()
            return words
        if self.window is None:
            return None
        # Exclude only the cut boundaries, outside the changed rows. A different,
        # missing, weak, newly visible or moved word requires whole-picture OCR.
        low = top + 12 if top > 0 else 0
        high = bottom - 12 if bottom < self.window.height else bottom

        def overlaps(t: OcrToken) -> bool:
            # Unchanged padding is context. An isolated non-word decoration
            # cannot match a two-character label or supply a keypad digit.
            text = normalized_label(t.text)
            if len(text) < 2 and not text.isalnum():
                return False
            if t.x + t.width / 2 < left or t.x - t.width / 2 > right:
                return False
            return low <= t.y <= high or (
                t.y + t.height / 2 >= top + MARGIN and t.y - t.height / 2 <= bottom - MARGIN
            )

        previous = [t for t in self.words if overlaps(t)]
        if requested:
            # Discard affected words. A crop may veto, but never confirm an icon.
            # Refresh fully for a new, missing or duplicate requested label.
            incoming = [t for t in words if overlaps(t)]
            targets = {normalized_label(name) for name in requested}
            if any(normalized_label(t.text) in targets for t in (*previous, *incoming)):
                return None
            # Padding can expose a second, even very weak, instance of a requested
            # caption. It may only reproduce a single existing caption in place.
            seen = set()
            for token in words:
                name = normalized_label(token.text)
                if name not in targets:
                    continue
                anchors = [t for t in self.words if normalized_label(t.text) == name]
                if name in seen or len(anchors) != 1:
                    return None
                if math.dist((token.x, token.y), (anchors[0].x, anchors[0].y)) > 2:
                    return None
                seen.add(name)
            self.count += 1
            return [t for t in self.words if not overlaps(t)] + [
                replace(t, detail_only=True) for t in incoming
            ]
        for token in words:
            if not overlaps(token):
                continue
            matches = [
                p
                for p in previous
                if (
                    normalized_label(token.text) == normalized_label(p.text)
                    and (p.confidence >= MIN_CONFIDENCE) == (token.confidence >= MIN_CONFIDENCE)
                    and math.dist((token.x, token.y), (p.x, p.y)) <= 2
                    and abs(token.width - p.width) <= 4
                    and abs(token.height - p.height) <= 3
                )
            ]
            if len(matches) != 1:
                return None
            previous.remove(matches[0])
        if previous:
            return None
        self.count += 1
        return list(self.words)


class HomePoll(FramePoll):
    """Owned by one home-only request stream. Never used by normal find or tap."""

    def __init__(
        self,
        *,
        fresh: bool = False,
        layout_check: Callable[[list[OcrToken], Window], bool] | None = None,
    ) -> None:
        super().__init__(measure_only=fresh)
        self.index = BandIndex()
        self._older: BandIndex | None = None
        self._layout_check = layout_check
        self._requested: tuple[str, ...] = ()
        self._subset = False

    def request(self, labels: tuple[str, ...]) -> None:
        if labels != self._requested:
            self._older = None
            if self._subset:
                super().clear()
        self._requested = labels

    def reset_timing(self) -> None:
        super().reset_timing()
        self.partial = False
        self.alternate = False

    def clear(self) -> None:
        super().clear()
        self.index = BandIndex()
        self._older = None
        self.partial = self.alternate = self._subset = False

    def _same_targets(self, words: list[OcrToken]) -> bool:
        """Require agreement on every queried label, including absence and weak copies."""
        before = whole_label_groups(list(self.index.words), self._requested)
        after = whole_label_groups(words, self._requested)
        matched = False
        for a, b in zip(before, after, strict=True):
            if not a and not b:
                continue
            if len(a) != 1 or len(b) != 1:
                return False
            if any(t.detail_only or t.confidence < MIN_CONFIDENCE for t in (a[0], b[0])):
                return False
            if math.dist((a[0].x, a[0].y), (b[0].x, b[0].y)) > 2:
                return False
            matched = True
        return matched

    def remember_full(
        self, window: Window, signatures: tuple[bytes, ...], words: list[OcrToken]
    ) -> None:
        # A second complete read may describe the same layout in a different
        # appearance. Retain only fingerprints and OCR evidence, never images.
        current = BandIndex()
        current.remember(window, signatures, words)
        self._older = None
        if (
            current.window == window == self.index.window
            and self.index.count + 1 < MAX_PARTIAL
            and self._same_targets(words)
        ):
            self.index.count += 1
            self._older = self.index
        self.index = current
        self._subset = False

    def select(self, window: Window, key: tuple[bytes, ...]) -> BandIndex | None:
        # Choose before OCR. A crop that fails validation always goes to a full
        # read, never to another reference or a second crop.
        if self.index.region(window, key) is not None:
            return self.index
        if (
            self._older is not None
            and self.index.window == window
            and self.index.count < MAX_PARTIAL
            and self.index.signatures != key
            and self._older.region(window, key) is not None
        ):
            return self._older
        return None

    def accept_partial(self, state: BandIndex) -> None:
        alternate = state is not self.index
        # validate() counted this update on the selected reference. Age both
        # together so switching between appearances can never extend a reading.
        if state.window is None:
            self.clear()
        elif alternate:
            self.index.count += 1
        elif self._older is not None:
            self._older.count += 1
        self.alternate = alternate
        self._subset = self.partial = True

    def needs_full_layout(self, words: list[OcrToken], window: Window) -> bool:
        # A partial read may remove one of only three layout anchors.
        # Never use a second pass to override a warning or ambiguous target.
        if not self.partial or self._layout_check is None or screen_blocks_input(words):
            return False
        if any(len(group) > 1 for group in whole_label_groups(words, self._requested)):
            return False
        return not self._layout_check(words, window)

    def recognize(
        self,
        frame: HomeFrame | bytes,
        window: Window,
        full: Callable[[], list[OcrToken]],
        crop: Callable[[bytes, float, float], list[OcrToken]],
    ) -> list[OcrToken]:
        if self.measure_only:
            return full()
        from quietphone.backends.window_image import encode_image

        q: Any = __import__("Quartz")
        image = (HomeFrame(frame) if isinstance(frame, bytes) else frame).image
        w, h = q.CGImageGetWidth(image), q.CGImageGetHeight(image)
        row = q.CGImageGetBytesPerRow(image)
        raw = memoryview(q.CGDataProviderCopyData(q.CGImageGetDataProvider(image)))
        if (
            h < STRIPS
            or row < w * 4
            or len(raw) != h * row
            or q.CGImageGetBitsPerPixel(image) != 32
        ):
            self.clear()
            return full()
        key = tiles(raw, w, h, row)
        state = self.select(window, key)
        if state is not None and (region := state.region(window, key)) is not None:
            ratio = h / window.height
            y1 = max(0, math.floor(region[0] * ratio))
            y2 = min(h, math.ceil(region[1] * ratio))
            xratio = w / window.width
            left, right = column_bounds(state.signatures, key, w)
            x1 = max(0, left - math.ceil(56 * xratio))
            x2 = min(w, right + math.ceil(56 * xratio))
            strip = q.CGImageCreateWithImageInRect(image, ((x1, y1), (x2 - x1, y2 - y1)))
            if strip is None:
                raise ValueError("Invalid changed region")
            small = encode_image(q, __import__("Foundation"), strip)
            rows = crop(small, (x2 - x1) / xratio, (y2 - y1) / ratio)
            aligned = [replace(t, x=t.x + x1 / xratio, y=t.y + y1 / ratio) for t in rows]
            checked = state.validate(
                aligned,
                y1 / ratio,
                y2 / ratio,
                left=left / xratio - 4,
                right=right / xratio + 4,
                requested=self._requested,
            )
            if checked is not None:
                self.accept_partial(state)
                return checked
        words = full()
        self.remember_full(window, key, words)
        return words
