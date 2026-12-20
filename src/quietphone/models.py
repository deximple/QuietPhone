"""Immutable values shared by policy and backends."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Window:
    pid: int
    window_id: int
    title: str
    x: float
    y: float
    width: float
    height: float
    layer: int = 0
    bundle_id: str = "com.apple.ScreenContinuity"
    process_epoch: float | None = None
    helper_app: str | None = None


@dataclass(frozen=True)
class IconBox:
    """Window-local center and extent measured on the same frame as the label."""

    x: float
    y: float
    width: float
    height: float


@dataclass(frozen=True)
class OcrToken:
    text: str
    confidence: float
    x: float
    y: float
    width: float = 0
    height: float = 0
    icon_grid: bool = False
    icon: IconBox | None = None
    spotlight_icon: IconBox | None = None
    clear_icon: IconBox | None = None
    detail_only: bool = False


@dataclass(frozen=True)
class FocusSample:
    front_pid: int
    keyboard_pid: int
    pointer_x: int
    pointer_y: int


@dataclass(frozen=True)
class Permissions:
    accessibility: bool
    screen_capture: bool
    post_event: bool

    @property
    def capture_ready(self) -> bool:
        return self.screen_capture

    @property
    def input_ready(self) -> bool:
        return self.screen_capture and self.post_event
