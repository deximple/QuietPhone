"""Final text only. A preview stream has no execution or audio parameters."""

import sys
from collections.abc import Iterable
from typing import TextIO

from quietphone import errors
from quietphone.config import MAX_PHRASE_BYTES, OBSERVE_MAX_REQUESTS
from quietphone.line_stream import lines, write_reply
from quietphone.results import refusal
from quietphone.voice import plan_phrase


def _invalid(out: TextIO) -> int:
    return write_reply(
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
            code = write_reply(result, out)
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
