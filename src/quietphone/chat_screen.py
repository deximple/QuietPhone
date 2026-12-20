"""Recognize a narrow set of KakaoTalk screens without reporting conversation text."""

from __future__ import annotations

import unicodedata
from collections.abc import Callable

from quietphone.config import MIN_CONFIDENCE
from quietphone.matching import safe_local_point, screen_blocks_input
from quietphone.models import OcrToken, Window
from quietphone.search_screen import SearchView, valid_query
from quietphone.symbols import bounds, regions
from quietphone.text_input import written

Point = tuple[int, int]
_TABS = {"친구", "채팅", "더보기", "오픈채팅", "쇼핑", "지금", "숏폼", "소식"}
_FIELDS = {
    "검색",
    "Q 검색",
    "Q. 검색",
    "친구 검색",
    "친구, 채팅방, 채널 검색",
    "친구, 채팅방, 채널",
}
_SECTIONS = {
    "친구",
    "채팅방",
    "채널",
    "최근 검색",
    "최근 검색어",
    "추천 검색어",
    "오픈채팅",
    "전체",
    "프로필",
    "친구 목록",
}
_MARKS = (
    _TABS
    | _FIELDS
    | _SECTIONS
    | {
        "취소",
        "1:1 채팅",
        "보이스톡",
        "페이스톡",
        "카카오톡",
        "검색 결과가 없습니다",
        "메시지 입력",
        "전체보기",
        "전체 보기",
        "더보기",
        "전화",
        "나와의 채팅",
        "일반채팅",
    }
)


def valid_name(value: str) -> bool:
    return valid_query(value, letters_only=True) and value not in _MARKS


def valid_message(value: str) -> bool:
    return len(value) >= 2 and written(value, prose=True)


class ChatPanel(list[OcrToken]):
    def __init__(
        self,
        tokens: list[OcrToken],
        *,
        search: Point | None = None,
        back: Point | None = None,
        composer: Point | None = None,
        send: Point | None = None,
        outgoing: tuple[OcrToken, ...] = (),
        caret: Point | None = None,
    ):
        super().__init__(tokens)
        self.search = search
        self.back = back
        self.composer = composer
        self.caret = caret
        self.send = send
        self.outgoing = outgoing


def _lens(frame: bytearray, w: int, cy: int, scale: float) -> Point | None:
    """Find a hollow, round magnifier with a lower-right handle in a top bar."""
    luma = frame[1::4]
    if not 25 <= cy < len(luma) // w - 25:
        return None
    found = set()
    for reverse in (False, True):
        ink = {
            y * w + x
            for y in range(cy - 23, cy + 24)
            for x in range(round(w * 0.53), w - 5)
            if (luma[y * w + x] > 158 if reverse else luma[y * w + x] < 103)
        }
        for region in regions(ink, w, 60):
            a, t, b, d = bounds(region, w)
            if not (
                15 <= b - a <= 26
                and 15 <= d - t <= 26
                and abs(b - a - (d - t)) <= 3
                and abs((t + d) / 2 - cy) <= 10
                and len(region) < 0.54 * (b - a + 1) * (d - t + 1)
            ):
                continue
            mark = set(region)
            midx, midy = round(a + 0.43 * (b - a)), round(t + 0.43 * (d - t))
            if any(
                y * w + x in mark
                for x in range(midx - 3, midx + 4)
                for y in range(midy - 3, midy + 4)
            ):
                continue
            if not all(
                any((midy + dy * k) * w + midx + dx * k in mark for k in range(5, 13))
                for dx, dy in [(1, 0), (-1, 0), (0, 1), (0, -1)]
            ):
                continue
            if sum(1 for p in region if p % w >= b - 3 and p // w >= d - 3) < 4:
                continue
            if any(
                p % w <= a + 2 and p // w >= d - 2 or p % w >= b - 2 and p // w <= t + 2
                for p in region
            ):
                continue
            found.add((round((a + b) / 2 / scale), round((t + d) / 2 / scale)))
    return found.pop() if len(found) == 1 else None


def analyze_chat(
    tokens: list[OcrToken], frame: bytearray, width: float, height: float
) -> ChatPanel:
    from quietphone.home_icons import FRAME_WIDTH

    scale = FRAME_WIDTH / width
    titles = [
        t
        for t in tokens
        if t.text in {"친구", "채팅", "카카오톡"} and t.y < height * 0.23 and t.x < width * 0.48
    ]
    lens = (
        _lens(frame, FRAME_WIDTH, round(titles[0].y * scale), scale) if len(titles) == 1 else None
    )
    from quietphone.chat_controls import controls

    back, composer, send, outgoing, caret = controls(tokens, frame, FRAME_WIDTH, scale)
    return ChatPanel(
        tokens, search=lens, back=back, composer=composer, send=send, outgoing=outgoing, caret=caret
    )


def isolate_input(
    panel: ChatPanel,
    width: float,
    read: Callable[[tuple[float, float, float, float]], list[OcrToken]],
) -> ChatPanel:
    """Reject text merged with the adjacent plus until a separate crop confirms it.

    The crop is computed from measured controls, never from the requested
    message. Existing contradictory text is retained to block a send.
    """
    if not panel.composer or not (panel.caret or panel.send):
        return panel
    _, cy = panel.composer
    row = [t for t in panel if abs(t.y - cy) < 0.045 * width and 0.09 * width < t.x < 0.90 * width]
    merged = [t for t in row if t.text.startswith("+") and t.x - t.width / 2 <= 0.09 * width]
    if len(merged) != 1:
        return panel
    plus = merged[0]
    left = 0.12 * width
    right = panel.send[0] - 0.07 * width if panel.send else 0.855 * width
    isolated = read((left, cy - 0.05 * width, right - left, 0.10 * width))
    if screen_blocks_input(isolated):
        panel.extend(isolated)
        return panel
    if panel.send:
        if len(isolated) != 1 or not isolated[0].confidence >= MIN_CONFIDENCE:
            return panel
        word = isolated[0]
        if not (left < word.x < right and abs(word.y - cy) < 0.03 * width):
            return panel
        if plus.text == "+":
            other = [t for t in row if t is not plus]
            if (
                len(other) != 1
                or other[0].text != word.text
                or abs(other[0].x - word.x) > 0.04 * width
            ):
                return panel
        elif len(row) != 1 or abs(plus.x + plus.width / 2 - word.x - word.width / 2) > 0.05 * width:
            return panel
        elif (raw := plus.text[1:].lstrip()) != word.text:
            # A low-confidence joint reading may mistake a single letter.
            # A separate, wider crop must independently agree on every character.
            if (
                not plus.confidence <= MIN_CONFIDENCE
                or not word.confidence >= 0.9
                or len(raw) != len(word.text)
                or sum(a != b for a, b in zip(raw, word.text, strict=True)) != 1
            ):
                return panel
            extra = 0.02 * width
            check = read((left - extra, cy - 0.07 * width, right - left + extra, 0.14 * width))
            if screen_blocks_input(check):
                panel.extend(check)
                return panel
            if (
                len(check) != 1
                or check[0].text != word.text
                or not check[0].confidence >= 0.9
                or abs(check[0].x - word.x) > 0.02 * width
                or abs(check[0].y - cy) > 0.03 * width
            ):
                return panel
    elif isolated or len(row) != 1 or plus.text not in {"+", "+ 1", "+ I", "+ |"}:
        return panel
    panel[:] = [t for t in panel if t not in row] + isolated
    return panel


def classify_chat(
    tokens: list[OcrToken],
    window: Window,
    name: str,
    body: str | None = None,
    *,
    origin_verified: bool = False,
    draft_only: bool = False,
) -> SearchView:
    w, h = window.width, window.height
    if not isinstance(tokens, ChatPanel) or screen_blocks_input(tokens):
        return SearchView("unverified", ())
    good = [t for t in tokens if t.confidence >= MIN_CONFIDENCE and safe_local_point(t, window)]
    top = [t for t in good if t.y < 0.22 * h]
    tabs = {t.text for t in good if t.y > 0.87 * h and t.text in _TABS}
    titles = [t for t in top if t.text in {"친구", "채팅", "카카오톡"} and t.x < 0.48 * w]
    role_names = {
        "tabs": bool(tabs),
        "contact-tab": "친구" in tabs,
        "chat-tab": "채팅" in tabs,
        "title": bool(titles),
        "lens": bool(tokens.search),
        "search-field": any(t.text in _FIELDS for t in top),
        "cancel": any(t.text == "취소" for t in top),
        "contact-section": any(t.text == "친구" for t in good if 0.18 * h < t.y < 0.84 * h),
        "exact-name": any(unicodedata.normalize("NFC", t.text) == name for t in good),
        "one-to-one-control": any(t.text == "1:1 채팅" for t in good),
        "back": bool(tokens.back),
        "composer": bool(tokens.composer),
        "caret": bool(tokens.caret),
        "send-control": bool(tokens.send),
    }
    cues = tuple(key for key, value in role_names.items() if value)
    if (
        len(titles) == 1
        and len(tabs) >= 2
        and "채팅" in tabs
        and tabs & {"친구", "더보기", "오픈채팅"}
    ):
        return SearchView("contacts", cues, tokens.search)
    cancels = [t for t in top if t.text == "취소" and t.x > 0.76 * w]
    field = [t for t in top if t.text in _FIELDS and t.x < 0.7 * w]
    echo = [
        t
        for t in top
        if unicodedata.normalize("NFC", t.text) in {name, "Q " + name, "Q. " + name}
        and t.x < 0.7 * w
    ]
    specific = origin_verified or any(
        t.text in {"채팅방", "오픈채팅", "친구, 채팅방, 채널 검색", "친구, 채팅방, 채널"}
        for t in good
    )
    if len(cancels) == 1 and not tabs and specific:
        if (
            len(field) == 1
            and not echo
            and abs(field[0].y - cancels[0].y) < 0.04 * w
            and any(t.text in _SECTIONS and t.y > field[0].y + 0.06 * w for t in good)
        ):
            return SearchView("contact-search", cues, safe_local_point(field[0], window))
        if len(echo) == 1 and abs(echo[0].y - cancels[0].y) < 0.04 * w:
            headings = [
                t
                for t in good
                if t.text == "친구" and t.x < 0.38 * w and t.y > echo[0].y + 0.06 * w
            ]
            if len(headings) == 1:
                start = headings[0].y
                if any(
                    t.text in {"전체보기", "전체 보기", "더보기", "더 보기"}
                    and abs(t.y - start) < 0.06 * w
                    for t in tokens
                ):
                    return SearchView("ambiguous", cues)
                end = min(
                    (t.y for t in good if t.text in _SECTIONS and t.x < 0.45 * w and t.y > start),
                    default=h * 0.91,
                )
                people = [
                    t
                    for t in tokens
                    if unicodedata.normalize("NFC", t.text) == name and start < t.y < end
                ]
                if len(people) > 1:
                    return SearchView("ambiguous", cues)
                if len(people) == 1:
                    row = people[0]
                    if (
                        row.confidence >= MIN_CONFIDENCE
                        and 0.12 < row.x / w < 0.55
                        and 0.055 * w < row.y - start < 0.26 * w
                    ):
                        return SearchView(
                            "contact-found",
                            cues,
                            safe_local_point(row, window),
                            more=safe_local_point(cancels[0], window),
                            lines=(row, echo[0]),
                        )
            return SearchView("contact-results", cues)
    if not tabs and not cancels:
        return _direct(tokens, window, name, body, cues, draft_only=draft_only)
    return SearchView("unverified", cues)


def _direct(
    tokens: ChatPanel,
    window: Window,
    name: str,
    body: str | None,
    cues: tuple[str, ...],
    *,
    draft_only: bool,
) -> SearchView:
    """A named profile with its private chat control, or a measured 1:1 room."""
    w, h = window.width, window.height
    unknown = SearchView("unverified", cues)
    if any(
        any(
            bad in t.text
            for bad in (
                "오픈채팅",
                "나와의 채팅",
                "채널 채팅",
                "단체채팅",
                "전송 실패",
                "다시 보내기",
                "전송 취소",
                "보내지 못",
                "전송 중",
            )
        )
        for t in tokens
    ):
        return unknown
    people = [t for t in tokens if unicodedata.normalize("NFC", t.text) == name]
    if len(people) != 1 or not people[0].confidence >= MIN_CONFIDENCE:
        return unknown
    person = people[0]
    direct = [t for t in tokens if t.text == "1:1 채팅"]
    if (
        not tokens.composer
        and not tokens.send
        and len(direct) == 1
        and 0.37 * h < person.y < 0.84 * h
        and abs(person.x - 0.5 * w) < 0.16 * w
    ):
        action = direct[0]
        if (
            0.72 * h < action.y < 0.96 * h
            and action.y > person.y
            and action.confidence >= MIN_CONFIDENCE
            and any(
                t.text in {"보이스톡", "페이스톡", "통화"}
                and t.confidence >= MIN_CONFIDENCE
                and abs(t.y - action.y) < 0.042 * w
                for t in tokens
            )
        ):
            return SearchView(
                "profile", cues, safe_local_point(action, window), lines=(person, action)
            )
    if not tokens.back or not tokens.composer:
        return unknown
    bx, by = tokens.back
    cx, cy = tokens.composer
    if not (
        0.075 * h < person.y < 0.207 * h
        and abs(person.x - w * 0.5) < 0.13 * w
        and 0.025 * w < bx < 0.16 * w
        and abs(by - person.y) < w * 0.04
        and 0.15 * w < cx < 0.7 * w
        and 0.86 * h < cy < 0.967 * h
    ):
        return unknown
    others = [
        t
        for t in tokens
        if t != person and abs(t.y - person.y) < 0.052 * w and 0.17 * w < t.x < 0.8 * w
    ]
    if others:
        return unknown
    field = [t for t in tokens if 0.09 * w < t.x < 0.9 * w and abs(t.y - cy) < 0.045 * w]
    # Only a send needs to distinguish a new outgoing bubble from prior messages.
    identical = (
        []
        if draft_only
        else [t for t in tokens if t not in field and unicodedata.normalize("NFC", t.text) == body]
    )
    if not field and tokens.send is None:
        if identical:
            if len(identical) == 1 and identical[0] in tokens.outgoing:
                bubble = identical[0]
                if (
                    bubble.confidence >= MIN_CONFIDENCE
                    and 0.5 * w < bubble.x < 0.95 * w
                    and 0.025 * w < cy - bubble.y < 0.36 * w
                ):
                    return SearchView("outgoing", cues, tokens.back, lines=(person, bubble))
            return unknown
        return SearchView(
            "one-to-one",
            cues,
            tokens.composer,
            lines=(person,),
            more=tokens.back,
            field=tokens.caret,
        )
    if body and len(field) == 1 and not identical and tokens.send:
        draft = field[0]
        x, y = tokens.send
        if (
            0.855 * w < x < 0.98 * w
            and abs(y - cy) < 0.026 * w
            and unicodedata.normalize("NFC", draft.text) == body
            and draft.confidence >= MIN_CONFIDENCE
            and draft.x < x - 0.08 * w
        ):
            return SearchView("draft-ready", cues, tokens.send, lines=(person, draft))
    return unknown
