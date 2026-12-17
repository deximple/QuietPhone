"""Choose a mirror window without guessing among candidates."""

from quietphone.config import (
    BUNDLE_ID,
    GENERIC_TITLES,
    MIN_PORTRAIT_HEIGHT,
    MIN_PORTRAIT_WIDTH,
    PORTRAIT_RATIO,
)
from quietphone.errors import MIRROR_NOT_CONNECTED, MIRROR_NOT_RUNNING, WINDOW_AMBIGUOUS
from quietphone.models import Window


def is_portrait_mirror(window: Window) -> bool:
    if window.bundle_id != BUNDLE_ID or window.layer != 0:
        return False
    if window.width <= MIN_PORTRAIT_WIDTH or window.height < MIN_PORTRAIT_HEIGHT:
        return False
    return window.height > window.width * PORTRAIT_RATIO


def identity_verified(title: str) -> bool:
    return title.casefold().strip() not in GENERIC_TITLES


def title_class(title: str) -> str:
    stripped = title.strip()
    if not stripped:
        return "missing"
    if identity_verified(stripped):
        return "specific"
    return "generic"


def select_mirror(windows: list[Window], *, process_running: bool) -> tuple[Window | None, str | None]:
    """Return the only portrait mirror, or an error code. Never pick the largest."""
    portraits = [window for window in windows if is_portrait_mirror(window)]
    if len(portraits) > 1:
        return None, WINDOW_AMBIGUOUS
    if len(portraits) == 1:
        return portraits[0], None
    if process_running:
        return None, MIRROR_NOT_CONNECTED
    return None, MIRROR_NOT_RUNNING
