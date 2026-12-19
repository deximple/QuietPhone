"""Host that cannot drive iPhone Mirroring. Observation of this fact still works."""

import platform
from collections.abc import Callable
from typing import Any, TypeVar

from quietphone.app_pages import PageTurn
from quietphone.models import FocusSample, OcrToken, Permissions, Window

T = TypeVar("T")


class UnsupportedPlatform:
    supported = False

    def process_running(self) -> bool:
        return False

    def list_windows(self) -> list[Window]:
        return []

    def permissions(self) -> Permissions:
        return Permissions(False, False, False)

    def idle_seconds(self) -> float:
        return 0.0

    def sample_focus(self) -> FocusSample:
        return FocusSample(0, 0, 0, 0)

    def recognize(self, window: Window) -> list[OcrToken]:
        return []

    def confirm_window(self, window: Window) -> str:
        return "unavailable"

    def session_target(self) -> None:
        return None

    def accept_target(self, window: Window) -> None:
        return None

    def clear_target(self) -> None:
        return None

    def session_block_reason(self, window: Window | None) -> str | None:
        return "missing"

    def input_checks(self) -> dict[str, bool]:
        from quietphone.hostfacts import collect

        report = collect(self.doctor_readers())
        return dict(report["dependencies"]["required_for_input"])

    def submit_turn(self, window: Window, turn: PageTurn, probe: Callable[[], None]) -> None:
        raise RuntimeError("Unsupported host")

    def submit_search(
        self, window: Window, action: str, value: str | None, probe: Callable[[], None]
    ) -> None:
        raise RuntimeError("Unsupported host")

    def submit_tap(self, window: Window, local_x: int, local_y: int, probe: object = None) -> None:
        return None

    def try_lock(self) -> bool:
        return True

    def release_lock(self) -> None:
        return None

    def monotonic(self) -> float:
        return 0.0

    def sleep(self, seconds: float) -> None:
        return None

    def hit_testing_available(self) -> bool:
        return False

    def pointer_window_id(self) -> int | None:
        return None

    def mirror_on_screen(self, window: Window) -> bool | None:
        return None

    def while_busy(self, work: Callable[[], T], tick: Callable[[], None]) -> T:
        return work()

    def doctor_readers(self) -> dict[str, Callable[[], Any]]:
        return {
            "macos": lambda: platform.mac_ver()[0],
            "arch": platform.machine,
            "python": platform.python_version,
            "pyobjc_importable": lambda: False,
            "agent_desktop": lambda: False,
            "screen_capture": lambda: False,
            "post_event": lambda: False,
            "accessibility": lambda: False,
            "skylight_library_present": lambda: False,
            "pointer_hit_test": lambda: False,
            "mirror_process_running": lambda: False,
        }
