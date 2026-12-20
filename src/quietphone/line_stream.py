"""Bound line length and idle time on request and preview pipes."""

import os
import select
import sys
import time
from collections.abc import Iterator
from contextlib import suppress
from typing import Any, TextIO

from quietphone.config import OBSERVE_IDLE_SECONDS, OBSERVE_MAX_BYTES
from quietphone.reporting import emit, exit_code


def lines(
    fd: int,
    *,
    limit: int = OBSERVE_MAX_BYTES,
    require_lf: bool = False,
    one_at_a_time: bool = False,
) -> Iterator[bytes]:
    """Bound even an unfinished line. Never block in readline after a partial write."""
    pending = b""
    while True:
        deadline = time.monotonic() + OBSERVE_IDLE_SECONDS
        while b"\n" not in pending:
            # Allow exactly one pending CR beyond the payload while waiting
            # for its LF. A lone CR at EOF still counts toward the byte limit.
            if len(pending) > limit and not (len(pending) == limit + 1 and pending.endswith(b"\r")):
                raise ValueError
            remaining = deadline - time.monotonic()
            if remaining <= 0 or not select.select([fd], [], [], remaining)[0]:
                if pending:
                    raise ValueError
                return
            chunk = os.read(fd, limit + 2)
            if not chunk:
                if len(pending) > limit or (require_lf and pending):
                    raise ValueError
                if pending:
                    yield pending
                return
            pending += chunk
        line, _, pending = pending.partition(b"\n")
        line = line.removesuffix(b"\r")
        if len(line) > limit or (one_at_a_time and pending):
            raise ValueError
        yield line


def write_reply(result: dict[str, Any], out: TextIO) -> int:
    """Flush one reply. Prevent a second failed flush at interpreter shutdown."""
    try:
        emit(result, json_mode=True, stream=out)
        out.flush()
    except BrokenPipeError:
        if out is sys.stdout:
            with suppress(OSError):
                out.close()
        raise
    return exit_code(result)
