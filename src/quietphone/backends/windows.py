"""Map window-server dictionaries into QuietPhone windows. No system calls."""

from quietphone.config import BUNDLE_ID
from quietphone.models import Window


def window_from_record(record: dict[str, object], *, bundle_id: str = BUNDLE_ID) -> Window | None:
    bounds = record.get("bounds")
    if not isinstance(bounds, dict):
        return None
    try:
        return Window(
            pid=int(record["pid"]),  # type: ignore[arg-type]
            window_id=int(record["window_id"]),  # type: ignore[arg-type]
            title=str(record.get("title") or ""),
            x=float(bounds["x"]),  # type: ignore[arg-type]
            y=float(bounds["y"]),  # type: ignore[arg-type]
            width=float(bounds["width"]),  # type: ignore[arg-type]
            height=float(bounds["height"]),  # type: ignore[arg-type]
            layer=int(record.get("layer") or 0),  # type: ignore[arg-type]
            bundle_id=str(record.get("bundle_id") or bundle_id),
        )
    except (KeyError, TypeError, ValueError):
        return None
