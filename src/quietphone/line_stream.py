"""Bound line length and idle time on request and preview pipes."""

import os
import select
import time
from collections.abc import Iterator

from quietphone.config import OBSERVE_IDLE_SECONDS, OBSERVE_MAX_BYTES


def lines(fd: int, *, limit: int = OBSERVE_MAX_BYTES) -> Iterator[bytes]:
    """Bound even an unfinished line. Never block in readline after a partial write."""
    pending = b""
    while True:
        deadline = time.monotonic() + OBSERVE_IDLE_SECONDS
        while b"\n" not in pending:
            if len(pending) > limit:
                raise ValueError
            remaining = deadline - time.monotonic()
            if remaining <= 0 or not select.select([fd], [], [], remaining)[0]:
                if pending:
                    raise ValueError
                return
            chunk = os.read(fd, limit + 1)
            if not chunk:
                if pending:
                    yield pending
                return
            pending += chunk
        line, _, pending = pending.partition(b"\n")
        if len(line) > limit:
            raise ValueError
        yield line
