"""Window-local SkyLight event records.

The 248-byte record layout is the private WindowServer ABI used by the MIT-licensed
phone-harness and iphone-mirror-mcp projects. This module posts a mouse-down and
mouse-up to one window id. It does not bring a process to the foreground.
"""

import ctypes
import struct

from quietphone.config import EVENT_RECORD_LENGTH, MOUSE_DOWN, MOUSE_UP
from quietphone.errors import (
    DELIVERY_UNKNOWN,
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


def encode_mouse_record(kind: int, window_id: int, gx: float, gy: float, lx: float, ly: float) -> bytes:
    record = bytearray(EVENT_RECORD_LENGTH)
    record[4] = EVENT_RECORD_LENGTH
    record[8] = kind
    record[0x3A] = 0x10
    struct.pack_into("<dd", record, 0x10, gx, gy)
    struct.pack_into("<dd", record, 0x20, lx, ly)
    struct.pack_into("<I", record, 0x3C, window_id)
    return bytes(record)


def post_tap(
    poster: RecordPoster,
    pid: int,
    window_id: int,
    gx: float,
    gy: float,
    lx: float,
    ly: float,
    probe: object = None,
) -> None:
    """Post one down and one up. A probe between them never causes a second tap."""
    serial = poster.process_serial(pid)
    poster.post_record(serial, encode_mouse_record(MOUSE_DOWN, window_id, gx, gy, lx, ly))
    try:
        if probe is not None:
            probe()  # type: ignore[operator]
    except DeliveryUnknownError:
        _complete_up(poster, serial, window_id, gx, gy, lx, ly)
        raise
    except Exception as exc:
        _complete_up(poster, serial, window_id, gx, gy, lx, ly)
        raise DeliveryUnknownError("mouse-up result is unknown") from exc
    poster.post_record(serial, encode_mouse_record(MOUSE_UP, window_id, gx, gy, lx, ly))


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
