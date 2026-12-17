"""macOS platform composed from injected services. Live adapters live in live_mac.py."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from quietphone.backends.locking import FileLock
from quietphone.backends.skylight import RecordPoster, post_tap
from quietphone.errors import TARGET_CHANGED, DeliveryUnknownError, NotDeliveredError
from quietphone.models import FocusSample, OcrToken, Permissions, Window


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


class MacPlatform:
    """Live or injected macOS services. This class does not activate applications."""

    supported = True

    def __init__(self, services: MacServices) -> None:
        self._services = services
        self.submitted_count = 0

    def process_running(self) -> bool:
        return self._services.process_running()

    def list_windows(self) -> list[Window]:
        return self._services.list_windows()

    def permissions(self) -> Permissions:
        return self._services.permissions()

    def idle_seconds(self) -> float:
        return self._services.idle_seconds()

    def sample_focus(self) -> FocusSample:
        return self._services.sample_focus()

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

    def submit_tap(self, window: Window, local_x: int, local_y: int, probe: object = None) -> None:
        current = next((item for item in self.list_windows() if item.window_id == window.window_id), None)
        if current is None or (current.x, current.y, current.width, current.height) != (
            window.x,
            window.y,
            window.width,
            window.height,
        ):
            raise NotDeliveredError(TARGET_CHANGED, "The mirror moved before posting")
        try:
            post_tap(
                self._services.open_poster(),
                window.pid,
                window.window_id,
                window.x + local_x,
                window.y + local_y,
                float(local_x),
                float(local_y),
                probe,
            )
        except DeliveryUnknownError:
            self.submitted_count += 1
            raise
        else:
            self.submitted_count += 1
