"""Window-local SkyLight event records.

The 248-byte record layout is the private WindowServer ABI used by the MIT-licensed
phone-harness and iphone-mirror-mcp projects, which credit yabai for it. This module
tells one process that it is active, posts a mouse-down and mouse-up to one window id,
and tells the process it is inactive again. The front process of the Mac does not change:
there is no call here that sets it.
"""

import ctypes
import struct
from collections.abc import Callable

from quietphone.config import (
    APP_ACTIVATED,
    APP_DEACTIVATED,
    APP_EVENT,
    EVENT_RECORD_LENGTH,
    MOUSE_DOWN,
    MOUSE_UP,
    TAP_HOLD_SECONDS,
    TAP_PREPARE_SECONDS,
    TAP_SETTLE_SECONDS,
)
from quietphone.errors import (
    DELIVERY_UNKNOWN,
    FOCUS_CHANGED,
    HOST_FAILURE,
    UNSUPPORTED_OS,
    DeliveryUnknownError,
    NotDeliveredError,
)


class RecordPoster:
    """Narrow poster. There is no method that changes the front process."""

    def process_serial(self, pid: int) -> object:
        raise NotDeliveredError(UNSUPPORTED_OS, "process serial is unavailable")

    def post_record(self, serial: object, record: bytes) -> None:
        raise DeliveryUnknownError("record post is unavailable")


def _blank(kind: int, window_id: int) -> bytearray:
    record = bytearray(EVENT_RECORD_LENGTH)
    record[4] = EVENT_RECORD_LENGTH
    record[8] = kind
    struct.pack_into("<I", record, 0x3C, window_id)
    return record


def encode_mouse_record(kind: int, window_id: int, gx: float, gy: float, lx: float, ly: float) -> bytes:
    record = _blank(kind, window_id)
    record[0x3A] = 0x10
    struct.pack_into("<dd", record, 0x10, gx, gy)
    struct.pack_into("<dd", record, 0x20, lx, ly)
    return bytes(record)


def encode_key_window_record(kind: int, window_id: int) -> bytes:
    """A press with no location. It makes the window key inside its app and presses nothing."""
    record = _blank(kind, window_id)
    record[0x3A] = 0x10
    record[0x20:0x30] = b"\xff" * 16
    return bytes(record)


def encode_app_record(window_id: int, state: int) -> bytes:
    """Tell the app it became active or inactive. WindowServer's front process is untouched."""
    record = _blank(APP_EVENT, window_id)
    record[0x8A] = state
    return bytes(record)


def _no_pause(_seconds: float) -> None:
    return None


def post_tap(
    poster: RecordPoster,
    pid: int,
    window_id: int,
    gx: float,
    gy: float,
    lx: float,
    ly: float,
    probe: Callable[[], None] | None = None,
    *,
    pause: Callable[[float], None] = _no_pause,
    taken_over: Callable[[], bool] | None = None,
) -> None:
    """Prepare the app, post one down and one up, then release the app.

    probe runs three times: after the app is prepared, when a failure still means nothing
    was pressed; while the press is held, when a failure completes the pair and is unknown;
    and after the pair, when a failure is unknown. Nothing here ever posts a second press.
    """
    serial = poster.process_serial(pid)
    try:
        _prepare(poster, serial, window_id, pause, probe)
        poster.post_record(serial, encode_mouse_record(MOUSE_DOWN, window_id, gx, gy, lx, ly))
        try:
            pause(TAP_HOLD_SECONDS)
            if probe is not None:
                probe()
        except DeliveryUnknownError:
            _complete_up(poster, serial, window_id, gx, gy, lx, ly)
            raise
        except Exception as exc:
            _complete_up(poster, serial, window_id, gx, gy, lx, ly)
            raise DeliveryUnknownError("mouse-up result is unknown") from exc
        poster.post_record(serial, encode_mouse_record(MOUSE_UP, window_id, gx, gy, lx, ly))
        pause(TAP_SETTLE_SECONDS)
        try:
            if probe is not None:
                probe()
        except Exception as exc:
            raise DeliveryUnknownError("activity right after the press") from exc
    finally:
        _release(poster, serial, window_id, taken_over)


def _prepare(
    poster: RecordPoster,
    serial: object,
    window_id: int,
    pause: Callable[[float], None],
    probe: Callable[[], None] | None,
) -> None:
    """Make the app believe it is active and its window key. Nothing is pressed yet."""
    try:
        poster.post_record(serial, encode_app_record(window_id, APP_ACTIVATED))
        pause(TAP_PREPARE_SECONDS)
        poster.post_record(serial, encode_key_window_record(MOUSE_DOWN, window_id))
        poster.post_record(serial, encode_key_window_record(MOUSE_UP, window_id))
        pause(TAP_PREPARE_SECONDS)
    except Exception as exc:
        raise NotDeliveredError(HOST_FAILURE, "The mirror could not be prepared. No tap was made.") from exc
    if probe is None:
        return
    try:
        probe()
    except NotDeliveredError:
        raise
    except Exception as exc:
        message = "Focus or the pointer changed while the mirror was being prepared. No tap was made."
        raise NotDeliveredError(FOCUS_CHANGED, message) from exc


def _release(poster: RecordPoster, serial: object, window_id: int, taken_over: Callable[[], bool] | None) -> None:
    """Tell the app it is inactive again, unless a person is using it now."""
    try:
        if taken_over is not None and taken_over():
            return
        poster.post_record(serial, encode_app_record(window_id, APP_DEACTIVATED))
    except Exception:  # The tap result matters more. The next real activation resets this state.
        return


def _complete_up(
    poster: RecordPoster,
    serial: object,
    window_id: int,
    gx: float,
    gy: float,
    lx: float,
    ly: float,
) -> None:
    try:
        poster.post_record(serial, encode_mouse_record(MOUSE_UP, window_id, gx, gy, lx, ly))
    except Exception:
        return


def read_focus_pids() -> tuple[int, int] | None:  # pragma: no cover
    """Read front and keyboard process ids. This does not post input."""
    try:
        sky = ctypes.CDLL("/System/Library/PrivateFrameworks/SkyLight.framework/SkyLight")
        services = ctypes.CDLL(
            "/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices"
        )
        get_front = sky._SLPSGetFrontProcess
        get_key = sky.SLPSGetKeyFocusProcess
        get_pid = services.GetProcessPID
    except (OSError, AttributeError):
        return None
    get_front.argtypes = [ctypes.c_void_p]
    get_front.restype = ctypes.c_int32
    get_key.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    get_key.restype = ctypes.c_int32
    get_pid.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    get_pid.restype = ctypes.c_int32

    def _pid(reader: object, extra: bool) -> int | None:
        serial = (ctypes.c_uint32 * 2)()
        connection = (ctypes.c_uint64 * 2)()
        if extra:
            error = reader(ctypes.byref(serial), ctypes.byref(connection))  # type: ignore[operator]
        else:
            error = reader(ctypes.byref(serial))  # type: ignore[operator]
        pid = ctypes.c_int32()
        if error or get_pid(ctypes.byref(serial), ctypes.byref(pid)):
            return None
        return int(pid.value)

    front = _pid(get_front, False)
    keyboard = _pid(get_key, True)
    if front is None or keyboard is None:
        return None
    return front, keyboard


def load_poster() -> RecordPoster:  # pragma: no cover
    """Open SkyLight. Callers must already have decided a tap is allowed."""
    try:
        sky = ctypes.CDLL("/System/Library/PrivateFrameworks/SkyLight.framework/SkyLight")
        services = ctypes.CDLL(
            "/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices"
        )
    except OSError as exc:
        raise NotDeliveredError(UNSUPPORTED_OS, "SkyLight is not available") from exc
    return _CTypesPoster(sky, services)


class _CTypesPoster(RecordPoster):
    def __init__(self, sky: ctypes.CDLL, services: ctypes.CDLL) -> None:
        self._get_psn = services.GetProcessForPID
        self._get_psn.argtypes = [ctypes.c_int32, ctypes.c_void_p]
        self._get_psn.restype = ctypes.c_int32
        self._post = sky.SLPSPostEventRecordTo
        self._post.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        self._post.restype = ctypes.c_int32

    def process_serial(self, pid: int) -> ctypes.Array[ctypes.c_uint32]:
        serial = (ctypes.c_uint32 * 2)()
        if self._get_psn(pid, ctypes.byref(serial)):
            raise NotDeliveredError(UNSUPPORTED_OS, "The mirror process serial could not be resolved")
        return serial

    def post_record(self, serial: object, record: bytes) -> None:
        buffer = (ctypes.c_uint8 * EVENT_RECORD_LENGTH).from_buffer_copy(record)
        status = self._post(ctypes.byref(serial), ctypes.byref(buffer))  # type: ignore[arg-type]
        if status:
            raise DeliveryUnknownError(DELIVERY_UNKNOWN)
