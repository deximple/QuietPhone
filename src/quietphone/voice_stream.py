"""Final text only. A preview stream has no execution or audio parameters."""

import sys
from collections.abc import Iterable
from typing import Any, TextIO

from quietphone import errors
from quietphone.config import MAX_PHRASE_BYTES, OBSERVE_MAX_REQUESTS
from quietphone.line_stream import lines
from quietphone.reporting import emit, exit_code
from quietphone.results import refusal
from quietphone.voice import plan_phrase


def _write(result: dict[str, Any], out: TextIO) -> int:
    emit(result, json_mode=True, stream=out)
    out.flush()
    return exit_code(result)


def _invalid(out: TextIO) -> int:
    return _write(
        refusal(
            "voice",
            errors.USAGE,
            "Invalid or incomplete preview request.",
            "Use one complete UTF-8 phrase per line, up to 256 bytes.",
            retry_safe=False,
        ),
        out,
    )


def serve(requests: Iterable[bytes], out: TextIO) -> int:
    try:
        for count, raw in enumerate(requests, 1):
            if len(raw) > MAX_PHRASE_BYTES:
                return _invalid(out)
            result = plan_phrase(raw.decode("utf-8"))
            code = _write(result, out)
            if code or count >= OBSERVE_MAX_REQUESTS or result["data"]["intent"] == "cancel":
                return code
            del raw, result
    except ValueError:
        return _invalid(out)
    return 0


def serve_stdio() -> int:
    try:
        return serve(lines(sys.stdin.fileno(), limit=MAX_PHRASE_BYTES), sys.stdout)
    except BrokenPipeError:
        return 1
    except KeyboardInterrupt:
        return 130
    except (OSError, ValueError):
        return 1
