"""Bounded exact-label observations on a private stdin/stdout pair."""

import json
import os
import select
import sys
import time
import unicodedata
from collections.abc import Iterable, Iterator
from typing import Any, TextIO

from quietphone import errors
from quietphone.backends.macos import MacPlatform
from quietphone.checked_read import HomeGrid, home_query
from quietphone.config import (
    DEFAULT_MODE,
    MAX_WAIT_LABELS,
    MAX_WAIT_SECONDS,
    OBSERVE_IDLE_SECONDS,
    OBSERVE_MAX_BYTES,
    OBSERVE_MAX_REQUESTS,
)
from quietphone.matching import distinct_labels
from quietphone.reporting import emit, exit_code
from quietphone.results import refusal
from quietphone.session import Platform, find_text, verify_text, wait_for_text


def _lines(fd: int) -> Iterator[bytes]:
    """Bound even an unfinished line. Never block in readline after a partial write."""
    pending = b""
    while True:
        deadline = time.monotonic() + OBSERVE_IDLE_SECONDS
        while b"\n" not in pending:
            if len(pending) > OBSERVE_MAX_BYTES:
                raise ValueError
            remaining = deadline - time.monotonic()
            if remaining <= 0 or not select.select([fd], [], [], remaining)[0]:
                if pending:
                    raise ValueError
                return
            chunk = os.read(fd, OBSERVE_MAX_BYTES + 1)
            if not chunk:
                if pending:
                    yield pending
                return
            pending += chunk
        line, _, pending = pending.partition(b"\n")
        yield line


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError
    return fields


def _parse(line: bytes) -> tuple[str, tuple[str, ...], float]:
    if len(line) > OBSERVE_MAX_BYTES:
        raise ValueError
    fields = json.loads(line.decode("utf-8"), object_pairs_hook=_unique)
    if not isinstance(fields, dict):
        raise ValueError
    timed = "timeout" in fields
    timeout = fields.pop("timeout", 10)
    if type(timeout) not in (float, int) or not 0 < timeout <= MAX_WAIT_SECONDS:
        raise ValueError
    if len(fields) != 1:
        raise ValueError
    kind, value = fields.popitem()
    if kind not in ("find", "verify", "wait", "any", "all"):
        raise ValueError
    if timed and kind in ("find", "verify"):
        raise ValueError
    labels = [value] if kind in ("verify", "wait") else value
    minimum = 2 if kind in ("any", "all") else 1
    if not isinstance(labels, list) or not minimum <= len(labels) <= MAX_WAIT_LABELS:
        raise ValueError
    for label in labels:
        # Preserve Unicode spaces from a previous OCR result. Keep controls,
        # direction overrides and line/paragraph breaks out of the protocol.
        if not isinstance(label, str) or any(
            not ch.isprintable() and unicodedata.category(ch) != "Zs" for ch in label
        ):
            raise ValueError
    if not distinct_labels(tuple(labels)):
        raise ValueError
    return kind, tuple(labels), timeout


def _request(
    reader: MacPlatform, kind: str, labels: tuple[str, ...], timeout: float, mode: str
) -> dict[str, Any]:
    # No arbitrary CLI dispatch. This protocol cannot name an action or approve a window.
    if kind == "find":
        return find_text(reader, labels[0], mode=mode, exact=True, additional=labels[1:])
    if kind == "verify":
        return verify_text(reader, labels[0], mode=mode, exact=True)
    return wait_for_text(
        reader,
        labels[0],
        timeout,
        mode=mode,
        exact=True,
        additional=labels[1:],
        policy="text" if kind == "wait" else kind,
    )


def _write(result: dict[str, Any], out: TextIO) -> int:
    emit(result, json_mode=True, stream=out)
    out.flush()
    return exit_code(result)


def _stop(out: TextIO, code: str, message: str) -> int:
    result = refusal(
        "observe",
        code,
        message,
        "Inspect the current state. Use a fresh read-only command if needed.",
        retry_safe=False,
    )
    return _write(result, out)


def serve(
    platform: Platform,
    lines: Iterable[bytes],
    out: TextIO,
    *,
    mode: str = DEFAULT_MODE,
    home: bool = False,
) -> int:
    if not isinstance(platform, MacPlatform):
        return _stop(out, errors.UNSUPPORTED_OS, "Use a Mac for live observations.")
    grid = HomeGrid() if home else None
    with platform.observation_scope() as reader:
        try:
            for count, line in enumerate(lines, start=1):
                if count > OBSERVE_MAX_REQUESTS:
                    raise ValueError
                kind, labels, timeout = _parse(line)
                started = time.perf_counter_ns()
                if grid is not None:
                    if kind != "find":
                        raise ValueError
                    result = home_query(reader, grid, labels, mode)
                else:
                    result = _request(reader, kind, labels, timeout, mode)
                result["data"]["observation"] = {
                    "index": count,
                    "elapsed_ms": round((time.perf_counter_ns() - started) / 1_000_000),
                }
                code = _write(result, out)
                if code:
                    return code
                del result, labels, line
        except (ValueError, RecursionError):
            return _stop(out, errors.USAGE, "Invalid or oversized observation request.")
    return 0


def serve_stdio(platform: Platform, mode: str, *, home: bool = False) -> int:
    try:
        return serve(platform, _lines(sys.stdin.fileno()), sys.stdout, mode=mode, home=home)
    except BrokenPipeError:
        return 1
    except KeyboardInterrupt:
        return 130
    except OSError:
        return _stop(sys.stdout, errors.HOST_FAILURE, "The local observation stream failed.")
