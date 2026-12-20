"""One private OCR process per command or observation stream. No event interface."""

import json
import math
import socket
import subprocess
import sys
import time
from collections.abc import Callable
from contextlib import suppress
from pathlib import Path

from quietphone.errors import VisionTimeout
from quietphone.models import OcrToken

Box = tuple[float, float, float, float]
MAX_FRAME = 64 * 1024 * 1024
MAX_REPLY = 1024 * 1024
MAX_HEADER = 1024
KINDS = frozenset({"auto", "system", "fixed", "chat", "detail", "caption"})


def _remaining(deadline: float) -> float:
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise VisionTimeout
    return remaining


def read_exact(channel: socket.socket, size: int, deadline: float | None = None) -> bytes:
    buf = bytearray()
    while len(buf) < size:
        if deadline is not None:
            channel.settimeout(_remaining(deadline))
        part = channel.recv(min(size - len(buf), 65536))
        if not part:
            raise ConnectionError
        buf.extend(part)
    return bytes(buf)


def receive(channel: socket.socket, deadline: float) -> bytes:
    size = int.from_bytes(read_exact(channel, 4, deadline))
    if not 0 < size <= MAX_REPLY:
        raise ValueError
    return read_exact(channel, size, deadline)


def decode_words(payload: bytes, sequence: int) -> list[OcrToken]:
    """Only text, confidence and geometry may cross back. No app or target decisions."""
    message = json.loads(payload)
    if not isinstance(message, list) or len(message) != 2:
        raise ValueError
    index, rows = message
    if type(index) is not int or index != sequence or not isinstance(rows, list):
        raise ValueError
    words = []
    for row in rows:
        if not isinstance(row, list) or len(row) != 6 or not isinstance(row[0], str):
            raise ValueError
        if any(type(v) not in (int, float) or not math.isfinite(v) for v in row[1:]):
            raise ValueError
        if not 0 <= row[1] <= 1 or row[4] < 0 or row[5] < 0:
            raise ValueError
        words.append(OcrToken(*row))
    return words


class VisionProcess:
    """Start without waiting for imports. Exactly one request may be in flight."""

    def __init__(self) -> None:
        self._child: subprocess.Popen[bytes] | None = None
        self._channel: socket.socket | None = None
        self._sequence = 0

    def start(self, *, warm: bool = True) -> None:
        if self._child is not None:
            return
        local, remote = socket.socketpair()
        try:
            with remote:
                fd = remote.fileno()
                script = Path(__file__).resolve().with_name("vision_worker.py")
                self._child = subprocess.Popen(
                    [sys.executable, "-I", str(script), str(fd), "warm" if warm else "cold"],
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    pass_fds=(fd,),
                )
            self._sequence = 0
            self._channel = local
        except BaseException:
            local.close()
            self.close()
            raise

    def read(
        self,
        frame: bytes,
        width: float,
        height: float,
        kind: str,
        box: Box | None,
        *,
        deadline: float,
        prepare: Callable[[], object] | None = None,
    ) -> list[OcrToken]:
        if not 0 < len(frame) <= MAX_FRAME or kind not in KINDS:
            raise ValueError
        self.start(warm=False)
        channel = self._channel
        if channel is None:
            raise ConnectionError
        self._sequence += 1
        header = json.dumps(
            [self._sequence, len(frame), width, height, kind, box], allow_nan=False
        ).encode("ascii")
        if len(header) > MAX_HEADER:
            raise ValueError
        stage = "transfer"
        try:
            channel.settimeout(_remaining(deadline))
            channel.sendall(len(header).to_bytes(4) + header)
            channel.settimeout(_remaining(deadline))
            channel.sendall(frame)
            stage = "response"
            if prepare is not None:
                _remaining(deadline)
                prepare()
            reply = receive(channel, deadline)
            stage = "decode"
            words = decode_words(reply, self._sequence)
            _remaining(deadline)
            return words
        except TimeoutError:
            self.close()
            raise VisionTimeout(stage=stage) from None
        except BaseException:
            self.close()
            raise

    def interrupt(self) -> None:
        """Wake a blocked send or receive. The reading thread owns process cleanup."""
        channel = self._channel
        if channel is not None:
            with suppress(OSError):
                channel.shutdown(socket.SHUT_RDWR)

    def close(self) -> None:
        channel, self._channel = self._channel, None
        child, self._child = self._child, None
        if channel is not None:
            with suppress(OSError):
                channel.close()
        if child is not None and child.poll() is None:
            # The Vision call may still be doing native work and unable to read EOF.
            with suppress(ProcessLookupError):
                child.terminate()
            try:
                child.wait(timeout=0.25)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait(timeout=1)
