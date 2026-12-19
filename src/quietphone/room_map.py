"""Transient visual evidence for a room selector. Never export the frame."""

from quietphone.matching import safe_local_point
from quietphone.models import OcrToken, Window
from quietphone.symbols import bounds, regions
from quietphone.targets import TapTarget


class RoomPanel(list[OcrToken]):
    def __init__(self, tokens: list[OcrToken], evidence: dict):
        super().__init__(tokens)
        self.evidence = evidence


def _triangle(region: list[int], w: int) -> bool:
    left, top, right, bottom = bounds(region, w)
    if not 15 <= right - left <= 26 or not 16 <= bottom - top <= 27:
        return False
    xs = [p % w for p in region]
    return (
        0.48 <= len(region) / ((right - left + 1) * (bottom - top + 1)) <= 0.77
        and sum(x < (left + right) / 2 for x in xs) > len(xs) * 0.58
        and max(xs) - min(xs) >= 15
    )


def annotate_panel(tokens: list[OcrToken], frame: bytearray, w: int) -> RoomPanel:
    h = len(frame) // (4 * w)
    map_blue, underline, play, ring, other = set(), set(), set(), set(), set()
    for p in range(round(0.29 * h) * w, round(0.98 * h) * w):
        y = p // w
        r, g, b = frame[p * 4 : p * 4 + 3]
        if y < 0.78 * h:
            if b - r > 60 and b - g > 12:
                map_blue.add(p)
            elif max(r, g, b) > 177 and max(r, g, b) - min(r, g, b) > 50:
                other.add(p)
        elif 0.83 * h < y < 0.88 * h and b - r > 100 and b - g > 20:
            underline.add(p)
        if 0.86 * h < y < 0.97 * h and 0.35 * w < p % w < 0.65 * w and b - r > 60 and b - g > 12:
            if b > 165:
                play.add(p)
            ring.add(p)
    badges = []
    area = 0
    for region in regions(map_blue, w, 245):
        a, t, b, d = bounds(region, w)
        if (
            18 <= b - a <= 30
            and 18 <= d - t <= 30
            and abs(b - a - (d - t)) <= 4
            and len(region) >= 0.56 * (b - a) * (d - t)
        ):
            badges.append(((a + b) / 2, (t + d) / 2))
        if len(region) >= 2000:
            area += sum(frame[p * 4 + 2] > 208 for p in region)
    tabs = []
    for region in regions(underline, w, 8):
        a, t, b, d = bounds(region, w)
        if 5 <= b - a <= 21 and d - t <= 5:
            tabs.append(((a + b) / 2, (t + d) / 2))
    triangles = []
    circles = []
    for region in regions(ring, w, 110):
        a, t, b, d = bounds(region, w)
        if (
            62 <= b - a <= 84
            and abs(b - a - (d - t)) <= 5
            and len(region) < 0.51 * (b - a) * (d - t)
        ):
            circles.append(((a + b) / 2, (t + d) / 2))
        if _triangle(region, w) and len(play.intersection(region)) >= len(region) * 0.75:
            triangles.append(((a + b) / 2, (t + d) / 2))
    confirmed_play = None
    if len(triangles) == len(circles) == 1 and all(
        abs(a - b) < 4 for a, b in zip(triangles[0], circles[0], strict=True)
    ):
        confirmed_play = triangles[0]
    # A floor plan contains several colors even with one room selected.
    # Look for additional numbered circles of ANY hue, including on darkened rooms.
    extra = False
    for region in regions(other, w, 160):
        a, t, b, d = bounds(region, w)
        if 14 <= b - a <= 35 and 14 <= d - t <= 35 and abs(b - a - (d - t)) <= 6:
            extra = True
    # Require the white vertical stroke of the first selection index.
    first = False
    if len(badges) == 1:
        cx, cy = map(round, badges[0])
        marks = [
            (dx, dy)
            for dx in range(-6, 7)
            for dy in range(-5, 6)
            if min(frame[4 * ((cy + dy) * w + cx + dx) : 4 * ((cy + dy) * w + cx + dx) + 3]) >= 190
        ]
        first = (
            6 <= len(marks) <= 22
            and len({y for _, y in marks}) >= 6
            and all(abs(x) <= 2 for x, _ in marks)
        )
    return RoomPanel(
        tokens,
        {
            "number_one": first,
            "additional_badge": extra,
            "badges": badges,
            "tabs": tabs,
            "play": confirmed_play,
            "highlight": area > 2000,
            "width": w,
        },
    )


def room_target(tokens: list[OcrToken], token: OcrToken, window: Window) -> TapTarget | None:
    if not isinstance(tokens, RoomPanel):
        return None
    evidence = tokens.evidence
    if (
        len(evidence["badges"]) != 1
        or len(evidence["tabs"]) != 1
        or not evidence["play"]
        or not evidence["highlight"]
        or evidence["additional_badge"]
        or not evidence["number_one"]
    ):
        return None
    controls = {}
    for label in ("방", "모두", "구역", "맞춤 설정", "도크", "빠른 명령"):
        matches = [t for t in tokens if t.text.strip() == label]
        if len(matches) != 1 or not matches[0].confidence >= 0.5:
            return None
        controls[label] = matches[0]
    scale = evidence["width"] / window.width
    tx, ty = evidence["tabs"][0]
    bx, by = evidence["badges"][0]
    px, py = evidence["play"]
    room = controls["방"]
    if not (
        abs(room.x * scale - tx) < 6
        and 4 <= ty - room.y * scale <= 15
        and controls["모두"].x < room.x < controls["구역"].x
        and abs(token.x * scale - bx) <= 10
        and 16 <= token.y * scale - by <= 40
        and controls["맞춤 설정"].x * scale < px < controls["도크"].x * scale
        and abs(px - 200) < 10
        and 0.88 < py / scale / window.height < 0.95
    ):
        return None
    point = safe_local_point(OcrToken("", 1, px / scale, py / scale), window)
    anchor = safe_local_point(token, window)
    return TapTarget("room-start", point, anchor) if point and anchor else None
