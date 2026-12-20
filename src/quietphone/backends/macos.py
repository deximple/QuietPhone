"""macOS platform composed from injected services. Live adapters live in live_mac.py."""

import math
from collections.abc import Callable, Iterator
from contextlib import contextmanager, suppress
from dataclasses import dataclass, replace
from time import perf_counter_ns
from typing import Any, TypeVar

from quietphone.app_pages import PageTurn
from quietphone.backends.frame_poll import FramePoll
from quietphone.backends.locking import FileLock
from quietphone.backends.search_events import (
    HitAt,
    SearchEvents,
    post_search,
    post_turn,
)
from quietphone.backends.skylight import RecordPoster, post_tap
from quietphone.discovery import select_mirror
from quietphone.errors import HOST_FAILURE, TARGET_CHANGED, NotDeliveredError
from quietphone.focus import focus_known, mirror_has_focus
from quietphone.models import FocusSample, OcrToken, Permissions, Window

T = TypeVar("T")


def _no_session_clear() -> None:
    return None


def _no_session_reason(_window: Window | None) -> str | None:
    return "missing"


def _hit_testing_unavailable() -> bool:
    return False


def _pointer_window_unknown() -> int | None:
    return None


def _mirror_visibility_unknown(_window: Window) -> bool | None:
    return None


def _without_sampling(work: Callable[[], Any], _tick: Callable[[], None]) -> Any:
    return work()


@dataclass
class MacServices:
    process_running: Callable[[], bool]
    list_windows: Callable[[], list[Window]]
    permissions: Callable[[], Permissions]
    idle_seconds: Callable[[], float]
    sample_focus: Callable[[], FocusSample]
    recognize: Callable[[Window], list[OcrToken]]
    confirm_window: Callable[[Window], str]
    open_poster: Callable[[], RecordPoster]
    lock: FileLock
    monotonic: Callable[[], float]
    sleep: Callable[[float], None]
    doctor_readers: Callable[[], dict[str, Callable[[], Any]]]
    session_get: Callable[[], tuple[int, int, float, float, float, float] | None]
    session_accept: Callable[[Window], None]
    session_clear: Callable[[], None] = _no_session_clear
    end_observation: Callable[[], None] = _no_session_clear
    recognize_chat: Callable[[Window], list[OcrToken]] | None = None
    session_reason: Callable[[Window | None], str | None] = _no_session_reason
    pointer_window_id: Callable[[], int | None] = _pointer_window_unknown
    hit_testing_available: Callable[[], bool] = _hit_testing_unavailable
    mirror_on_screen: Callable[[Window], bool | None] = _mirror_visibility_unknown
    open_search: Callable[[], SearchEvents] | None = None
    hit_at: HitAt | None = None
    while_busy: Callable[[Callable[[], Any], Callable[[], None]], Any] = _without_sampling
    recognize_frame: Callable[[Window, str, FramePoll | None], list[OcrToken]] | None = None
    recognize_live_frame: Callable[[Window, str, FramePoll | None], list[OcrToken]] | None = None
    process_epoch: Callable[[], float] | None = None
    preload_reader: Callable[[], None] | None = None
    prepare_reader: Callable[[], None] | None = None
    interrupt_reader: Callable[[], None] | None = None
    interrupt_confirmation: Callable[[], None] | None = None


class MacPlatform:
    """Live or injected macOS services. This class does not activate applications."""

    supported = True

    def __init__(self, services: MacServices) -> None:
        self._services = services
        self.submitted_count = 0
        self.window_checks = 0
        self.window_check_ns = 0
        self._last_sample: FocusSample | None = None

    def process_running(self) -> bool:
        return self._services.process_running()

    def list_windows(self) -> list[Window]:
        return self._services.list_windows()

    def permissions(self) -> Permissions:
        return self._services.permissions()

    def idle_seconds(self) -> float:
        return self._services.idle_seconds()

    def sample_focus(self) -> FocusSample:
        # A failed read must not authorize deactivation using a stale owner.
        self._last_sample = None
        self._last_sample = self._services.sample_focus()
        return self._last_sample

    def recognize(self, window: Window) -> list[OcrToken]:
        return self._services.recognize(window)

    def recognize_chat(self, window: Window) -> list[OcrToken]:
        return (self._services.recognize_chat or self._services.recognize)(window)

    def recognize_frame(
        self, window: Window, command: str, poll: FramePoll | None
    ) -> list[OcrToken]:
        if self._services.recognize_frame:
            return self._services.recognize_frame(window, command, poll)
        return self.recognize_chat(window) if command == "chat" else self.recognize(window)

    def interrupt_reader(self) -> None:
        if self._services.interrupt_reader is not None:
            self._services.interrupt_reader()

    def interrupt_confirmation(self) -> None:
        if self._services.interrupt_confirmation is not None:
            self._services.interrupt_confirmation()

    def preload_reader(self) -> None:
        if self._services.preload_reader is not None:
            self._services.preload_reader()

    def prepare_reader(self) -> None:
        if self._services.prepare_reader is not None:
            self._services.prepare_reader()

    def confirm_window(self, window: Window) -> str:
        started = perf_counter_ns()
        self.window_checks += 1
        try:
            return self._services.confirm_window(window)
        finally:
            self.window_check_ns += perf_counter_ns() - started

    def try_lock(self) -> bool:
        return self._services.lock.try_lock()

    def end_observation(self) -> None:
        self._services.end_observation()

    @contextmanager
    def observation_scope(
        self, *, window_id: int | None = None, stopped: Callable[[], bool] | None = None,
        live_frames: bool = False,
    ) -> Iterator["MacPlatform"]:
        """Scope only the helper lifetime. Every request owns its own device lock."""
        try:
            services = self._services
            if live_frames and window_id is not None and services.recognize_live_frame is not None:
                # Scope the private in-memory reader to this conversation only.
                services = replace(services, recognize_frame=services.recognize_live_frame)
            yield _ObservationReader(services, window_id, stopped)
        finally:
            with suppress(Exception):
                self.end_observation()

    def release_lock(self) -> None:
        try:
            self.end_observation()
        except (Exception, KeyboardInterrupt):
            # Cleanup cannot change a delivered input into a refusal.
            pass
        finally:
            self._services.lock.release_lock()

    def monotonic(self) -> float:
        return self._services.monotonic()

    def sleep(self, seconds: float) -> None:
        self._services.sleep(seconds)

    def doctor_readers(self) -> dict[str, Callable[[], Any]]:
        return self._services.doctor_readers()

    def input_checks(self) -> dict[str, bool]:
        from quietphone.hostfacts import collect

        report = collect(self.doctor_readers())
        return dict(report["dependencies"]["required_for_input"])

    def session_target(self) -> tuple[int, int, float, float, float, float] | None:
        return self._services.session_get()

    def accept_target(self, window: Window) -> None:
        self._services.session_accept(window)

    def clear_target(self) -> None:
        self._services.session_clear()

    def session_block_reason(self, window: Window | None) -> str | None:
        return self._services.session_reason(window)

    def hit_testing_available(self) -> bool:
        return self._services.hit_testing_available()

    def pointer_window_id(self) -> int | None:
        return self._services.pointer_window_id()

    def mirror_on_screen(self, window: Window) -> bool | None:
        return self._services.mirror_on_screen(window)

    def while_busy(self, work: Callable[[], T], tick: Callable[[], None]) -> T:
        return self._services.while_busy(work, tick)

    def _taken_over(self, window: Window) -> bool:
        """The caller's last sample. A failed focus read also blocks deactivation."""
        sample = self._last_sample
        return sample is None or not focus_known(sample) or mirror_has_focus(sample, window.pid)

    def submit_turn(self, window: Window, turn: PageTurn, probe: Callable[[], None]) -> None:
        try:
            poster = self._services.open_poster()
            post_turn(
                poster,
                window,
                turn,
                probe,
                pause=self._services.sleep,
                monotonic=self._services.monotonic,
                taken_over=lambda: self._taken_over(window),
            )
        except NotDeliveredError:
            raise
        except (Exception, KeyboardInterrupt):
            self.submitted_count += 1
            raise
        self.submitted_count += 1

    def submit_search(
        self, window: Window, action: str, value: str | None, probe: Callable[[], None]
    ) -> None:
        services = self._services
        try:
            current, _code = select_mirror(
                self.list_windows(), process_running=self.process_running()
            )
            if current != window:
                raise NotDeliveredError(TARGET_CHANGED, "The mirror changed before posting")
            if services.open_search is None or services.hit_at is None:
                raise NotDeliveredError(HOST_FAILURE, "Search input is unavailable")
            events = services.open_search()
        except NotDeliveredError:
            raise
        except Exception as exc:
            raise NotDeliveredError(HOST_FAILURE, "Search preparation failed") from exc
        try:
            post_search(
                events,
                window,
                action,
                value,
                probe,
                open_poster=services.open_poster,
                hit_at=services.hit_at,
                pause=services.sleep,
                monotonic=services.monotonic,
                taken_over=lambda: self._taken_over(window),
            )
        except NotDeliveredError:
            raise
        except (Exception, KeyboardInterrupt):
            self.submitted_count += 1
            raise
        self.submitted_count += 1

    def submit_tap(self, window: Window, local_x: int, local_y: int, probe: object = None) -> int:
        try:
            current, _code = select_mirror(self.list_windows(), process_running=self.process_running())
            if current != window:
                raise NotDeliveredError(TARGET_CHANGED, "The mirror changed before posting")
            poster = self._services.open_poster()
        except NotDeliveredError:
            raise
        except Exception as exc:
            raise NotDeliveredError(HOST_FAILURE, "A macOS call failed before posting") from exc

        try:
            up_ns = post_tap(
                poster,
                window.pid,
                window.window_id,
                window.x + local_x,
                window.y + local_y,
                float(local_x),
                float(local_y),
                probe,  # type: ignore[arg-type]
                pause=self._services.sleep,
                monotonic=self._services.monotonic,
                taken_over=lambda: self._taken_over(window),
            )
        except NotDeliveredError:
            raise
        except Exception:  # Something may have been posted.
            self.submitted_count += 1
            raise
        else:
            self.submitted_count += 1
            return up_ns


class _ObservationReader(MacPlatform):
    """Reuse the helper across reads. All live service queries remain dynamic."""

    def __init__(self, services: MacServices, window_id: int | None, stopped: Callable[[], bool] | None) -> None:
        super().__init__(services)
        self._window_id = window_id
        self.requires_live_session = window_id is not None
        self._stopped = stopped
        self._anchor: Window | None = None
        self._confirmed = False

    def release_lock(self) -> None:
        # The owner of observation_scope closes the helper, including on EOF.
        self._services.lock.release_lock()

    def list_windows(self) -> list[Window]:
        # Recheck launch time along with geometry after the helper AND after OCR.
        windows = super().list_windows()
        # Never filter multiple windows into a seemingly unique match.
        if self._stopped is not None and self._stopped():
            return []
        if self._window_id is not None:
            chosen, _ = select_mirror(windows, process_running=True)
            if chosen is not None and chosen.window_id != self._window_id:
                return []
        if not windows or self._services.process_epoch is None:
            return windows
        epoch = self._services.process_epoch()
        return [replace(w, process_epoch=epoch) for w in windows]

    def confirm_window(self, window: Window) -> str:
        if self._window_id is not None and window.window_id != self._window_id:
            return "window_mismatch"
        if self._services.process_epoch is not None:
            epoch = window.process_epoch
            if epoch is None or not math.isfinite(epoch) or epoch <= 0:
                return "window_mismatch"
        if self._anchor is not None and self._anchor != window:
            return "window_mismatch"
        result = super().confirm_window(window)
        # A checked stream stops if the helper disappears.
        if self._confirmed and result == "unavailable":
            return "rejected"
        self._confirmed = result == "confirmed"
        self._anchor = window
        return result
