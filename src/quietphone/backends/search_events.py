"""Fixed Home chord, a single Unicode pair, and one downward results step.

Key events are PID-directed. The wheel is routed by WindowServer at an
exposed point, so it has a separate ownership check before *each* record.
No public command accepts a key code, modifier, pixel delta, or point.
"""

from collections.abc import Callable
from typing import Protocol

from quietphone.app_pages import PageTurn
from quietphone.backends.skylight import (
    RecordPoster,
    _prepare,
    _release,
    encode_mouse_record,
    guarded_delay,
)
from quietphone.config import MOUSE_DOWN, MOUSE_UP
from quietphone.errors import (
    HOST_FAILURE,
    TARGET_CHANGED,
    TARGET_UNVERIFIED,
    UNSUPPORTED_ACTION,
    DeliveryUnknownError,
    NotDeliveredError,
)
from quietphone.models import Window


class SearchEvents(Protocol):
    def keyboard(self, key: int, down: bool, command: bool, text: str | None) -> object: ...
    def post_key(self, pid: int, event: object) -> None: ...
    def wheel(self, x: float, y: float) -> object: ...
    def post_wheel(self, event: object) -> None: ...


HitAt = Callable[[float, float], int | None]


def results_point(window: Window, hit_at: HitAt) -> tuple[float, float] | None:
    """Stay well inside the results list, away from either search bar."""
    for ry in (0.5, 0.4, 0.6, 0.32, 0.68):
        for rx in (0.5, 0.33, 0.67, 0.2, 0.8):
            point = (window.x + window.width * rx, window.y + window.height * ry)
            if hit_at(*point) == window.window_id:
                return point
    return None


def _scroll(
    events: SearchEvents,
    window: Window,
    hit_at: HitAt,
    probe: Callable[[], None],
    wait: Callable[[float], None],
) -> None:
    point = results_point(window, hit_at)
    if point is None:
        raise NotDeliveredError(TARGET_UNVERIFIED, "No exposed results area.")
    wheels = (events.wheel(*point), events.wheel(*point))
    started = False
    try:
        for event in wheels:
            probe()
            if hit_at(*point) != window.window_id:
                raise NotDeliveredError(TARGET_CHANGED, "The list is now covered.")
            started = True
            events.post_wheel(event)
            wait(0.04)
        wait(0.65)
    except (Exception, KeyboardInterrupt) as exc:
        if started:
            raise DeliveryUnknownError("The list may have moved.") from exc
        raise


def _keys(
    events: SearchEvents,
    pid: int,
    text: str | None,
    probe: Callable[[], None],
    wait: Callable[[float], None],
    *,
    spotlight: bool = False,
) -> None:
    # Construct *all* releases first. A veto after a down still releases it.
    shortcut = text is None
    key = (20 if spotlight else 18) if shortcut else 0
    up = events.keyboard(key, False, shortcut, text)
    down = events.keyboard(key, True, shortcut, text)
    chord = (
        (events.keyboard(55, True, True, None), events.keyboard(55, False, False, None))
        if shortcut
        else None
    )
    probe()
    try:
        try:
            if chord is not None:
                events.post_key(pid, chord[0])
                wait(0.04)
            try:
                events.post_key(pid, down)
                wait(0.04)
            finally:
                events.post_key(pid, up)
        finally:
            if chord is not None:
                events.post_key(pid, chord[1])
        wait(0.20)
    except (Exception, KeyboardInterrupt) as exc:
        raise DeliveryUnknownError("A key may have reached the mirror.") from exc


def post_search(
    events: SearchEvents,
    window: Window,
    action: str,
    value: str | None,
    probe: Callable[[], None],
    *,
    open_poster: Callable[[], RecordPoster],
    hit_at: HitAt,
    pause: Callable[[float], None],
    monotonic: Callable[[], float],
    taken_over: Callable[[], bool],
) -> None:
    from quietphone.chat_screen import valid_message, valid_name
    from quietphone.search_screen import valid_app, valid_query
    from quietphone.text_input import valid_draft

    def wait(seconds: float) -> None:
        guarded_delay(seconds, probe, pause, monotonic)

    try:
        if action == "scroll" and value is None:
            _scroll(events, window, hit_at, probe, wait)
        elif action in {"home", "app-search"} and value is None:
            _keys(events, window.pid, None, probe, wait, spotlight=action == "app-search")
        elif value is not None and (
            (action == "query" and valid_query(value))
            or (action == "recipient" and valid_name(value))
            or (action == "draft" and valid_message(value))
            or (action == "field-text" and valid_draft(value))
            or (action == "app-name" and valid_app(value))
            or (action == "locate" and value in {"메시지", "Messages"})
        ):
            poster = open_poster()
            serial = poster.process_serial(window.pid)
            probe()
            try:
                _prepare(poster, serial, window.window_id, wait)
                _keys(events, window.pid, value, probe, wait)
            finally:
                _release(poster, serial, window.window_id, taken_over)
        else:
            raise NotDeliveredError(UNSUPPORTED_ACTION, "Unsupported search input.")
    except (NotDeliveredError, DeliveryUnknownError):
        raise
    except Exception as exc:
        raise NotDeliveredError(HOST_FAILURE, "Search preparation failed.") from exc


def post_turn(
    poster: RecordPoster,
    window: Window,
    turn: PageTurn,
    probe: Callable[[], None],
    *,
    pause: Callable[[float], None],
    monotonic: Callable[[], float],
    taken_over: Callable[[], bool],
) -> None:
    """Press only in a measured inter-icon gap. End a partial gesture in place."""
    if not turn.fits(window):
        raise NotDeliveredError(TARGET_UNVERIFIED, "No safe app page gesture.")

    def wait(seconds: float) -> None:
        guarded_delay(seconds, probe, pause, monotonic)

    def record(kind: int, x: float) -> bytes:
        return encode_mouse_record(
            kind, window.window_id, window.x + x, window.y + turn.y, x, turn.y
        )

    serial = poster.process_serial(window.pid)
    probe()
    try:
        _prepare(poster, serial, window.window_id, wait)
        x = float(turn.start)
        try:
            try:
                poster.post_record(serial, record(MOUSE_DOWN, x))
                for step in range(1, 7):
                    wait(0.018)
                    x = turn.start + (turn.end - turn.start) * step / 6
                    poster.post_record(serial, record(6, x))
                wait(0.018)
            finally:
                poster.post_record(serial, record(MOUSE_UP, x))
            wait(0.4)
        except (Exception, KeyboardInterrupt) as exc:
            raise DeliveryUnknownError("A page change may have started.") from exc
    finally:
        _release(poster, serial, window.window_id, taken_over)
