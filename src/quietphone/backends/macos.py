"""macOS platform composed from injected services. Live adapters live in live_mac.py."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, TypeVar

from quietphone.backends.locking import FileLock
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
    session_reason: Callable[[Window | None], str | None] = _no_session_reason
    pointer_window_id: Callable[[], int | None] = _pointer_window_unknown
    hit_testing_available: Callable[[], bool] = _hit_testing_unavailable
    mirror_on_screen: Callable[[Window], bool | None] = _mirror_visibility_unknown
    while_busy: Callable[[Callable[[], Any], Callable[[], None]], Any] = _without_sampling


class MacPlatform:
    """Live or injected macOS services. This class does not activate applications."""

    supported = True

    def __init__(self, services: MacServices) -> None:
        self._services = services
        self.submitted_count = 0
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

    def confirm_window(self, window: Window) -> str:
        return self._services.confirm_window(window)

    def try_lock(self) -> bool:
        return self._services.lock.try_lock()

    def release_lock(self) -> None:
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

    def submit_tap(self, window: Window, local_x: int, local_y: int, probe: object = None) -> None:
        try:
            current, _code = select_mirror(self.list_windows(), process_running=self.process_running())
            if current != window:
                raise NotDeliveredError(TARGET_CHANGED, "The mirror changed before posting")
            poster = self._services.open_poster()
        except NotDeliveredError:
            raise
        except Exception as exc:
            raise NotDeliveredError(HOST_FAILURE, "A macOS call failed before posting") from exc

        def taken_over() -> bool:
            """The caller's last sample, so releasing the app never reads focus on its own."""
            sample = self._last_sample
            return sample is None or not focus_known(sample) or mirror_has_focus(sample, window.pid)

        try:
            post_tap(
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
                taken_over=taken_over,
            )
        except NotDeliveredError:
            raise
        except Exception:  # Something may have been posted.
            self.submitted_count += 1
            raise
        else:
            self.submitted_count += 1
