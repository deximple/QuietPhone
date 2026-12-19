"""A tap is bound to the same label, type, and measured position on two readings."""

from dataclasses import dataclass

from quietphone.matching import safe_local_point
from quietphone.models import OcrToken, Window

TARGETS = ("auto", "label", "home-icon", "room-start")


@dataclass(frozen=True)
class TapTarget:
    kind: str
    point: tuple[int, int]
    label: tuple[int, int]
    size: tuple[int, int] | None = None


def resolve_target(token: OcrToken, window: Window, requested: str = "auto") -> TapTarget | None:
    """Do not substitute a text point for an unresolved icon, or vice versa."""
    label = safe_local_point(token, window)
    if label is None:
        return None
    if not token.icon_grid:
        if requested in ("auto", "label") and token.icon is None:
            return TapTarget("label", label, label)
        return None
    icon = token.icon
    if requested not in ("auto", "home-icon") or icon is None:
        return None
    if not (
        0.12 * window.width <= icon.width <= 0.18 * window.width
        and abs(icon.width - icon.height) <= 0.011 * window.width
        and abs(icon.x - token.x) <= 0.02 * window.width
        and 0 < token.y - (icon.y + icon.height / 2) <= 0.055 * window.width
    ):
        return None
    point = safe_local_point(OcrToken("", token.confidence, icon.x, icon.y), window)
    if point is None:
        return None
    return TapTarget("home-icon", point, label, (round(icon.width), round(icon.height)))
