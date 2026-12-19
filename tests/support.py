"""In-memory platform. Tests must not construct the live macOS platform."""

from collections.abc import Callable
from typing import Any

from quietphone.config import SESSION_TTL_SECONDS
from quietphone.errors import DeliveryUnknownError, NotDeliveredError
from quietphone.models import FocusSample, OcrToken, Permissions, Window
from quietphone.session_store import block_reason, stale_reason


class FakePlatform:
    def __init__(self) -> None:
        self.supported = True
        self.running = True
        self.windows = [
            Window(pid=42, window_id=7, title="QA Handset", x=10, y=20, width=200, height=500)
        ]
        self.window_lists: list[list[Window]] = []
        self.permissions_state = Permissions(True, True, True)
        self.idle = 10.0
        self.sample_default = FocusSample(9, 9, 3, 3)
        self.sample_queue: list[FocusSample] = []
        self.tokens: list[OcrToken] = []
        self.confirmation = "confirmed"
        self.busy = False
        self.submitted: list[tuple[int, int, int]] = []
        self.submit_error: Exception | None = None
        self.now = 0.0
        self.recognize_calls = 0
        self.lock_attempts = 0
        self.release_count = 0
        self.held = False
        self.process_epoch = 1.0
        self.mirror_generation = 1
        self.hit_testing = True
        self.pointer_window: int | None = 99
        self.on_screen: bool | None = True
        self._record: dict[str, object] | None = None

    def process_running(self) -> bool:
        return self.running

    def list_windows(self) -> list[Window]:
        if self.window_lists:
            return list(self.window_lists.pop(0))
        return list(self.windows)

    def permissions(self) -> Permissions:
        return self.permissions_state

    def idle_seconds(self) -> float:
        return self.idle

    def sample_focus(self) -> FocusSample:
        if self.sample_queue:
            return self.sample_queue.pop(0)
        return self.sample_default

    def recognize(self, window: Window) -> list[OcrToken]:
        self.recognize_calls += 1
        return list(self.tokens)

    def confirm_window(self, window: Window) -> str:
        return self.confirmation

    def wall_time(self) -> float:
        return self.now

    def session_target(self) -> tuple[int, int, float, float, float, float] | None:
        record = self._record
        if stale_reason(
            record,
            process_epoch=self.process_epoch,
            mirror_generation=self.mirror_generation,
            now=self.wall_time(),
        ):
            return None
        if record is None:
            return None
        return (
            int(record["pid"]),
            int(record["window_id"]),
            float(record["x"]),
            float(record["y"]),
            float(record["width"]),
            float(record["height"]),
        )

    def accept_target(self, window: Window) -> None:
        self._record = {
            "pid": window.pid,
            "window_id": window.window_id,
            "x": window.x,
            "y": window.y,
            "width": window.width,
            "height": window.height,
            "process_epoch": self.process_epoch,
            "mirror_generation": self.mirror_generation,
            "expires_at": self.wall_time() + SESSION_TTL_SECONDS,
        }

    def clear_target(self) -> None:
        self._record = None

    def session_block_reason(self, window: Window | None) -> str | None:
        return block_reason(
            self._record,
            process_epoch=self.process_epoch,
            mirror_generation=self.mirror_generation,
            now=self.wall_time(),
            window=window,
        )

    def input_checks(self) -> dict[str, bool]:
        from quietphone.hostfacts import collect

        report = collect(self.doctor_readers())
        return dict(report["dependencies"]["required_for_input"])

    def submit_tap(self, window: Window, local_x: int, local_y: int, probe: object = None) -> None:
        if self.submit_error is not None:
            raise self.submit_error
        self.submitted.append((window.window_id, local_x, local_y))
        if probe is not None:
            try:
                probe()  # type: ignore[operator]
            except NotDeliveredError as exc:
                raise DeliveryUnknownError("conflict after submission") from exc

    def try_lock(self) -> bool:
        self.lock_attempts += 1
        if self.busy:
            return False
        self.held = True
        return True

    def release_lock(self) -> None:
        self.release_count += 1
        self.held = False

    def monotonic(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.now += seconds

    def hit_testing_available(self) -> bool:
        return self.hit_testing

    def pointer_window_id(self) -> int | None:
        return self.pointer_window

    def mirror_on_screen(self, window: Window) -> bool | None:
        return self.on_screen

    def while_busy(self, work: Callable[[], Any], tick: Callable[[], None]) -> Any:
        return work()

    def doctor_readers(self) -> dict[str, Callable[[], Any]]:
        return {
            "macos": lambda: "27.0",
            "arch": lambda: "arm64",
            "python": lambda: "3.12.0",
            "pyobjc_importable": lambda: True,
            "agent_desktop": lambda: True,
            "screen_capture": lambda: self.permissions_state.screen_capture,
            "post_event": lambda: self.permissions_state.post_event,
            "accessibility": lambda: self.permissions_state.accessibility,
            "skylight_library_present": lambda: True,
            "mirror_process_running": lambda: self.running,
            "interpreter_stable": lambda: True,
            "pointer_hit_test": lambda: self.hit_testing,
            "hardware_verified": lambda: False,
        }


def arm(platform: FakePlatform) -> FakePlatform:
    """Mark the current window as the explicit session target and confirm its id."""
    platform.confirmation = "confirmed"
    platform.accept_target(platform.windows[0])
    return platform


def token(text: str, x: float = 100, y: float = 200, confidence: float = 0.9) -> OcrToken:
    return OcrToken(text=text, confidence=confidence, x=x, y=y)


def raise_unknown() -> None:
    raise DeliveryUnknownError("unknown")


def raise_not_delivered() -> None:
    raise NotDeliveredError("UNSUPPORTED_OS", "backend missing")
