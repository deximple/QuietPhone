"""Classify visible search controls. Never return a transcript of the screen."""

import re
from collections import Counter
from dataclasses import dataclass

from quietphone.app_pages import PageTurn, home_page
from quietphone.config import MIN_CONFIDENCE
from quietphone.home_icons import siri_heading, top_hit_heading
from quietphone.matching import (
    normalized_label,
    safe_local_point,
    screen_blocks_input,
    whole_labels,
)
from quietphone.messages_icon import HomeFrame, Suggestions
from quietphone.models import OcrToken, Window
from quietphone.targets import resolve_target

_SEARCH = {"검색", "search", "q 검색", "q search", "q. 검색", "q. search", "🔍 검색", "🔍 search"}
_LIBRARY = {
    "앱 보관함",
    "app library",
    "q 앱 보관함",
    "q app library",
    "q. 앱 보관함",
    "q. app library",
}
_GROUPS = {
    "제안",
    "suggestions",
    "recently added",
    "최근 추가된 항목",
    "소셜 미디어",
    "생산성 및 금융",
    "social",
}
_SIRI = {"siri 제안", "siri suggestions", "siri 앱 제안", "siri app suggestions"}
_TOP_HITS = {"가장 연관성 높은 항목", "top hit", "top hits"}
_MESSAGES = {"메시지", "messages", "모든 메시지", "all messages"}
_CANCEL = {"취소", "cancel", "완료", "done"}
_RECENT = {"최근 검색", "최근 검색어", "recent searches", "최근 항목", "recents"}
_CONVERSATIONS = {"대화", "conversations", "최근 대화", "recent conversations"}
_CONTENT = {"링크", "사진", "문서", "위치", "links", "photos", "documents", "locations"}
_FILTERS = {"편집", "필터", "edit", "filters"}
_NONE = {"검색 결과 없음", "결과 없음", "no results", "no results found"}
_MORE = {"모두 보기", "전체 보기", "더 보기", "see all", "show all"}
_COMPOSER = {
    "imessage",
    "text message",
    "문자 메시지",
    "받는 사람",
    "받는 사람:",
    "to:",
    "보내기",
    "send",
    "new message",
    "새로운 메시지",
    "새 메시지",
    "text message • sms",
    "문자 메시지 • sms",
}
_CUES = {
    "library": _LIBRARY,
    "categories": _GROUPS,
    "title": _MESSAGES,
    "search": _SEARCH,
    "cancel": _CANCEL,
    "recent": _RECENT,
    "conversations": _CONVERSATIONS,
    "attachments": _CONTENT,
    "filters": _FILTERS,
    "siri": _SIRI,
    "no_results": _NONE,
    "show_all": _MORE,
    "composer": _COMPOSER,
}
_RESERVED = set().union(*_CUES.values())


def valid_query(value: str) -> bool:
    return (
        2 <= len(value) <= 16
        and value == " ".join(value.split())
        and all(c.isalnum() or c == " " for c in value)
        and len(value.encode("utf-16-le")) <= 32
        and normalized_label(value) not in _RESERVED
        and not screen_blocks_input([OcrToken(value, 1, 0, 0)])
    )


def valid_app(value: str) -> bool:
    return value in {"메시지", "Messages"} or (valid_query(value) and value.isalpha())


def _name(token: OcrToken) -> str:
    return normalized_label(token.text)


def _app_queries(name: str) -> set[str]:
    return {name, f"q {name}", f"q. {name}", f"🔍 {name}"}


def spotlight_visible(tokens: list[OcrToken], window: Window, app: str) -> bool:
    """A partially faded search result must not count as the destination."""
    queries = _app_queries(normalized_label(app))
    for token in tokens:
        name = _name(token)
        if token.spotlight_icon or token.clear_icon:
            return True
        if name in _SIRI and siri_heading(token, window.width, window.height):
            return True
        if name in _TOP_HITS and top_hit_heading(token, window.width, window.height):
            return True
        if name in queries and token.y > 0.8 * window.height and _field_zone(token, window):
            return True
    return False


def _unique(tokens: list[OcrToken], names: set[str]) -> OcrToken | None:
    matched = [t for t in tokens if _name(t) in names]
    if len(matched) != 1 or not matched[0].confidence >= MIN_CONFIDENCE:
        return None
    return matched[0]


def _field_zone(token: OcrToken, window: Window) -> bool:
    edge = 0.06 <= token.y / window.height <= 0.25 or 0.8 <= token.y / window.height < 0.98
    return (
        edge
        and 0.07 <= token.x / window.width <= 0.68
        and token.height <= 0.065 * window.width
        and safe_local_point(token, window) is not None
    )


@dataclass(frozen=True)
class SearchView:
    screen: str
    cues: tuple[str, ...]
    point: tuple[int, int] | None = None
    messages_icon: str | None = None
    lines: tuple[OcrToken, ...] = ()
    matches: tuple[OcrToken, ...] = ()
    more: tuple[int, int] | None = None

    spotlight: tuple[int, int] | None = None
    app_name: str | None = None
    field: tuple[int, int] | None = None

    app_target: tuple[int, int] | None = None
    clear: tuple[int, int] | None = None
    turn: PageTurn | None = None
    grid_names: frozenset[str] = frozenset()

    def identity(self) -> tuple:
        return (
            self.screen,
            self.messages_icon,
            self.more,
            self.spotlight,
            self.app_name,
            self.turn,
            self.grid_names,
            self.app_target,
            self.clear,
        )

    def stable(self, other: "SearchView") -> bool:
        if self.identity() != other.identity() or len(self.lines) != len(other.lines):
            return False
        if self.field != other.field:
            if (
                self.screen != "spotlight"
                or not self.field
                or not other.field
                or any(abs(a - b) > 2 for a, b in zip(self.field, other.field, strict=True))
            ):
                return False
        if self.point != other.point:
            if self.screen not in {
                "spotlight",
                "empty-search",
                "results",
                "app-results",
                "no-results",
            }:
                return False
            if (
                not self.point
                or not other.point
                or any(abs(a - b) > 2 for a, b in zip(self.point, other.point, strict=True))
            ):
                return False
        return all(
            _name(a) == _name(b) and abs(a.x - b.x) <= 3 and abs(a.y - b.y) <= 3
            for a, b in zip(self.lines, other.lines, strict=True)
        )

    def advanced_from(self, previous: "SearchView") -> bool:
        return self.screen == "app-library" or (
            self.screen == "home"
            and len(self.grid_names - previous.grid_names) >= 2
            and len(previous.grid_names - self.grid_names) >= 2
        )

    def report(self) -> dict[str, object]:
        return {
            "screen": self.screen,
            "clear_available": self.clear is not None,
            "app_target": "spotlight-icon" if self.app_target else None,
            "next_app_page": self.turn is not None,
            "cues": list(self.cues),
            "messages_icon": self.messages_icon,
            "home_search": self.spotlight is not None,
            "visible_matches": len(self.matches),
            "show_all": self.more is not None,
        }


def source_anchor(tokens: list[OcrToken], window: Window, label: str) -> tuple[int, int] | None:
    found = whole_labels(tokens, label)
    if len(found) != 1 or not found[0].confidence >= MIN_CONFIDENCE:
        return None
    if any(t.icon_grid or _name(t) in _COMPOSER for t in tokens):
        return None
    return safe_local_point(found[0], window)


def _home(tokens: list[OcrToken], window: Window) -> SearchView | None:
    sparse = isinstance(tokens, HomeFrame) and tokens.sparse
    if not sparse and sum(1 for t in tokens if t.icon_grid and t.icon is not None) < 3:
        return None
    app = _unique(tokens, _MESSAGES)
    target = resolve_target(app, window, "home-icon") if app is not None else None
    dock = tokens.dock if isinstance(tokens, HomeFrame) else None
    cues = ("dock-" + tokens.dock_state,) if isinstance(tokens, HomeFrame) else ()
    search = _unique(tokens, _SEARCH)
    control = None
    if (
        search
        and not search.icon_grid
        and 0.44 <= search.x / window.width <= 0.56
        and 0.77 <= search.y / window.height <= 0.88
    ):
        control = safe_local_point(search, window)
    turn, grid_names = home_page(tokens, window, search if control else None)
    if sparse:
        cues += ("sparse-home",)
        grid_names = frozenset(
            _name(t)
            for t in tokens
            if t.confidence >= MIN_CONFIDENCE and 0.1 < t.y / window.height < 0.77
        )
    if target and dock is None:
        return SearchView(
            "home",
            cues,
            target.point,
            "home-icon",
            spotlight=control,
            turn=turn,
            grid_names=grid_names,
        )
    if dock and not any(_name(t) in _MESSAGES for t in tokens):
        point = safe_local_point(OcrToken("", 1, dock.x, dock.y), window)
        if point:
            return SearchView(
                "home", cues, point, "dock", spotlight=control, turn=turn, grid_names=grid_names
            )
    return SearchView("home", cues, spotlight=control, turn=turn, grid_names=grid_names)


def _result_rows(
    tokens: list[OcrToken],
    field: OcrToken,
    window: Window,
    cues: tuple[str, ...],
    query: str,
) -> SearchView:
    point = safe_local_point(field, window)
    rows = sorted(
        (
            t
            for t in tokens
            if t.confidence >= MIN_CONFIDENCE
            and 0.075 < t.y / window.height < 0.96
            and abs(field.y - t.y) > window.width * 0.065
        ),
        key=lambda t: (round(t.y), round(t.x)),
    )
    if any(_name(t) in _NONE for t in rows):
        return SearchView("no-results", cues, point)
    titles = [t for t in rows if _name(t) in _MESSAGES and t.x <= window.width * 0.55]
    more = None
    if len(titles) == 1:
        controls = [
            t
            for t in tokens
            if _name(t) in _MORE
            and t.x > 0.65 * window.width
            and abs(t.y - titles[0].y) < 0.028 * window.width
        ]
        if controls:
            if len(controls) != 1 or not controls[0].confidence >= MIN_CONFIDENCE:
                return SearchView("unverified", cues)
            more = safe_local_point(controls[0], window)
            if more is None:
                return SearchView("unverified", cues)
    lines = tuple(t for t in rows if _name(t) not in _RESERVED)
    matches = tuple(t for t in lines if normalized_label(query) in _name(t))
    return SearchView("results", cues, point, lines=lines, matches=matches, more=more)


def classify(
    tokens: list[OcrToken],
    window: Window,
    query: str | None = None,
    *,
    app: str | None = None,
    previous: SearchView | None = None,
) -> SearchView:
    names = {_name(t) for t in tokens if t.confidence >= MIN_CONFIDENCE}
    cues = tuple(key for key, labels in _CUES.items() if names & labels)
    unknown = SearchView("unverified", cues)
    if names & _LIBRARY:
        library = _unique(tokens, _LIBRARY)
        if (
            library
            and library.y < 0.23 * window.height
            and names & _GROUPS
            and not names & _COMPOSER
        ):
            return SearchView("app-library", cues, safe_local_point(library, window))
        return unknown
    if names & _SIRI:
        field = _unique(tokens, _SEARCH)
        title = _unique(tokens, _SIRI)
        if (
            field
            and title
            and siri_heading(title, window.width, window.height)
            and _field_zone(field, window)
            and field.y > window.height * 0.8
            and not any(_name(t) in _COMPOSER for t in tokens)
        ):
            app_name = "메시지" if "검색" in _name(field) else "Messages"
            point = safe_local_point(field, window)
            if isinstance(tokens, Suggestions):
                cues += ("suggestion-" + tokens.state,)
                if tokens.mark:
                    icon = tokens.mark
                    target = safe_local_point(OcrToken("", 1, icon.x, icon.y), window)
                    if target:
                        return SearchView(
                            "spotlight", cues, target, "suggestion", app_name=app_name, field=point
                        )
            return SearchView("spotlight", cues, point, app_name=app_name, field=point)
        return unknown
    if app and not names & _COMPOSER:
        name = normalized_label(app)
        app_field = _unique(
            [t for t in tokens if _field_zone(t, window) and t.y > 0.8 * window.height],
            _app_queries(name),
        )
        top = _unique([t for t in tokens if t.y < 0.35 * window.height], {name})
        if app_field and top:
            header = _unique(tokens, _TOP_HITS)
            target = None
            icon = top.spotlight_icon
            if (
                header
                and icon
                and 0.18 <= (top.y - header.y) / window.width <= 0.31
                and 0.12 <= icon.width / window.width <= 0.18
                and abs(icon.width - icon.height) <= 0.015 * window.width
                and abs(icon.x - top.x) <= 0.022 * window.width
                and 0 < top.y - icon.y - icon.height / 2 <= 0.055 * window.width
            ):
                target = safe_local_point(OcrToken("", 1, icon.x, icon.y), window)
            clear = None
            mark = app_field.clear_icon
            if (
                mark
                and target
                and 0.62 < mark.x / window.width < 0.96
                and abs(mark.y - app_field.y) <= 0.016 * window.width
                and 0.029 < mark.width / window.width <= 0.065
            ):
                clear = safe_local_point(OcrToken("", 1, mark.x, mark.y), window)
            return SearchView(
                "app-results",
                cues,
                safe_local_point(app_field, window),
                app_name=app,
                app_target=target,
                clear=clear,
            )
    if not names & (_CANCEL | _COMPOSER):
        app_field = _unique(
            [t for t in tokens if _field_zone(t, window) and t.y > 0.8 * window.height],
            {"q 메시지", "q messages", "🔍 메시지", "🔍 messages", "메시지", "messages"},
        )
        if app_field and any(t.y < 0.35 * window.height and _name(t) in _MESSAGES for t in tokens):
            app_name = "메시지" if "메시지" in _name(app_field) else "Messages"
            return SearchView(
                "app-results", cues, safe_local_point(app_field, window), app_name=app_name
            )
    grid = _home(tokens, window)
    if grid:
        return grid
    if any(_name(t) in _COMPOSER or t.icon_grid for t in tokens):
        return unknown
    title = _unique([t for t in tokens if t.y < 0.26 * window.height], _MESSAGES)
    cancel = _unique(tokens, _CANCEL)
    scoped = bool(names & _CONVERSATIONS or len(names & _CONTENT) >= 2 or title)
    # A match within the results themselves is never evidence of an entered query.
    if query:
        value = normalized_label(query)
        echo = _unique(
            [t for t in tokens if _field_zone(t, window)],
            {value, f"q {value}", f"q. {value}", f"🔍 {value}"},
        )
        if (
            echo
            and cancel
            and cancel.x > window.width * 0.70
            and abs(echo.y - cancel.y) < window.width * 0.06
        ):
            result = _result_rows(tokens, echo, window, cues, query)
            if title or names & _NONE:
                return result
            if (
                previous
                and previous.screen == "results"
                and result.point == previous.point
                and (previous.stable(result) or movement(previous, result) is not None)
            ):
                return result
    field = _unique(tokens, _SEARCH)
    if field is None or not _field_zone(field, window):
        return unknown
    point = safe_local_point(field, window)
    if cancel and abs(field.y - cancel.y) < window.width * 0.06 and cancel.x > 0.70 * window.width:
        if scoped and (names & (_RECENT | _CONVERSATIONS | _CONTENT)):
            return SearchView("empty-search", cues, point)
    elif title and names & _FILTERS and not names & _CANCEL:
        return SearchView("inbox", cues, point)
    return unknown


def movement(before: SearchView, after: SearchView) -> float | None:
    """Require a common unambiguous row to move up. Changed text alone proves nothing."""
    counts = Counter(_name(t) for t in (*before.lines, *after.lines))
    shifts = [
        a.y - b.y
        for a in before.lines
        for b in after.lines
        if counts[_name(a)] == 2
        and _name(a) == _name(b)
        and abs(a.x - b.x) <= 4
        and len(_name(a)) >= 2
        and not re.fullmatch(r"[\d :./]+", _name(a))
    ]
    forward = [dy for dy in shifts if dy >= 8]
    if not forward or any(dy <= -8 for dy in shifts):
        return None
    shift = sorted(forward)[len(forward) // 2]
    if any(abs(dy - shift) > 5 for dy in forward):
        return None
    return shift


def added_lines(before: SearchView, after: SearchView, shift: float) -> list[OcrToken]:
    return [
        b
        for b in after.matches
        if not any(
            _name(a) == _name(b) and abs(a.x - b.x) <= 5 and abs(a.y - b.y - shift) <= 5
            for a in before.matches
        )
    ]


def blocked_context(tokens: list[OcrToken], window: Window) -> str:
    """Report only coarse layout evidence on a *refused* inspection. No input."""
    names = {_name(t) for t in tokens if t.confidence >= MIN_CONFIDENCE}
    if names & _LIBRARY and names & _GROUPS:
        return "library"
    flagged = [t for t in tokens if screen_blocks_input([t])]
    if any(
        re.search(
            r"암호\s*입력|잠금\s*해제|비밀번호|face id|touch id|passcode|lock your iphone", _name(t)
        )
        for t in flagged
    ):
        if len(names & {"친구", "채팅", "오픈채팅", "더보기", "지금", "쇼핑"}) >= 2:
            return "messenger-with-auth-warning"
        if len(set("0123456789") & names) >= 5:
            return "authentication-keypad"
        if any("카카오톡" in name or "kakaotalk" in name for name in names):
            return "messenger-authentication"
        if any("iphone" in name or "아이폰" in name for name in names):
            return "phone-authentication"
    if any(screen_blocks_input([t]) == "disconnected" for t in flagged):
        if len(names & {"친구", "채팅", "오픈채팅", "더보기", "지금", "쇼핑"}) >= 2:
            return "messenger-with-warning"
        return "connection-warning"
    grid = _home(tokens, window)
    if (
        grid
        and flagged
        and all(resolve_target(token, window, "home-icon") is not None for token in flagged)
    ):
        return "home-icon"
    return "unverified"


def home_navigation(tokens: list[OcrToken], window: Window) -> SearchView | None:
    """A measured app caption is never a prompt or a target for these operations.

    The only possible result here is Home geometry. A popup, a suspicious line,
    an ungrounded name, or a missing Home search pill keeps the original veto.
    """
    captions = {"passwords", "암호", "1password"}
    recognized = [t for t in tokens if _name(t) in captions]
    if not recognized or any(
        resolve_target(t, window, "home-icon") is None or not t.confidence >= MIN_CONFIDENCE
        for t in recognized
    ):
        return None
    if screen_blocks_input([t for t in tokens if t not in recognized]):
        return None
    view = _home(tokens, window)
    return view if view and view.spotlight is not None else None
