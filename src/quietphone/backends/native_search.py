"""macOS adapters for search. Constructing a record never submits it."""

import ctypes
import struct
from typing import Any

from quietphone.config import EVENT_RECORD_LENGTH
from quietphone.errors import DeliveryUnknownError
from quietphone.text_input import DRAFT_UNITS, units


class NativeSearchEvents:
    def __init__(self) -> None:
        self.q: Any = __import__("Quartz")
        self.objc: Any = __import__("objc")
        self._connection = 0

    def keyboard(self, key: int, down: bool, command: bool, text: str | None) -> object:
        event = self.q.CGEventCreateKeyboardEvent(None, key, down)
        if event is None:
            raise ValueError("Missing keyboard event")
        self.q.CGEventSetFlags(event, self.q.kCGEventFlagMaskCommand if command else 0)
        if text is not None:
            length = units(text)
            if not 0 < length <= DRAFT_UNITS:
                raise ValueError("Invalid Unicode event length")
            self.q.CGEventKeyboardSetUnicodeString(event, length, text)
            if self.q.CGEventKeyboardGetUnicodeString(event, length, None, None) != (length, text):
                raise ValueError("Unicode event did not round-trip")
        return event

    def post_key(self, pid: int, event: object) -> None:
        self.q.CGEventPostToPid(pid, event)

    def _load_wheel(self) -> None:
        sky = ctypes.CDLL("/System/Library/PrivateFrameworks/SkyLight.framework/SkyLight")
        self._pointer = sky.SLEventRecordPointer
        self._pointer.argtypes = [ctypes.c_void_p]
        self._pointer.restype = ctypes.c_void_p
        self._post = sky.SLSPostEventRecord
        self._post.argtypes = [ctypes.c_uint32, ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint32]
        self._post.restype = ctypes.c_int32
        connection = sky.SLSMainConnectionID
        connection.argtypes = []
        connection.restype = ctypes.c_uint32
        self._connection = connection()
        if not self._connection:
            raise ValueError("Missing window connection")

    def wheel(self, x: float, y: float) -> object:
        if not self._connection:
            self._load_wheel()
        source = self.q.CGEventSourceCreate(1)
        if source is None:
            raise ValueError("Missing wheel source")
        event = self.q.CGEventCreateScrollWheelEvent(
            source, self.q.kCGScrollEventUnitPixel, 1, -100
        )
        if event is None:
            raise ValueError("Missing wheel event")
        self.q.CGEventSetFlags(event, 0)
        pointer = self._pointer(self.objc.pyobjc_id(event))
        if not pointer or struct.unpack_from("<II", ctypes.string_at(pointer, 12), 4) != (
            EVENT_RECORD_LENGTH,
            self.q.kCGEventScrollWheel,
        ):
            raise ValueError("Unexpected wheel record layout")
        # The CGEvent owns this memory until post_wheel returns.
        raw = (ctypes.c_uint8 * EVENT_RECORD_LENGTH).from_address(pointer)
        struct.pack_into("<dd", raw, 0x10, x, y)
        return event, pointer

    def post_wheel(self, event: Any) -> None:
        if self._post(self._connection, event[1], EVENT_RECORD_LENGTH, 0):
            raise DeliveryUnknownError("Wheel record rejected")
