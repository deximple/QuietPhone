"""Isolated Vision entry point. Only an inherited socket can supply image bytes."""

import json
import math
import select
import socket
import sys
from pathlib import Path

if __name__ == "__main__":
    # -I excludes PYTHONPATH, user site and the working directory. Use this exact install.
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from quietphone.backends.vision_process import KINDS, MAX_FRAME, MAX_HEADER, MAX_REPLY, read_exact


def _read_frame(channel: socket.socket, size: int) -> bytearray:
    """Fill one bounded buffer directly, including across short socket reads."""
    if type(size) is not int or not 0 < size <= MAX_FRAME:
        raise ValueError
    data = bytearray(size)
    remaining = memoryview(data)
    while remaining:
        received = channel.recv_into(remaining)
        if not received:
            raise ConnectionError
        remaining = remaining[received:]
    return data


def _warm(channel: socket.socket) -> None:
    """Prime both scripts and materialize the boxes on generated text only."""
    from quietphone.backends.native_vision import recognize_words
    from quietphone.backends.vision_diagnostic import _sample

    sample = _sample()
    # The helper might finish during drawing or importing CoreText.
    if not select.select([channel], [], [], 0)[0]:
        recognize_words(sample, 400, 220, "auto", None)


def _answer(channel: socket.socket, expected: int) -> None:
    from quietphone.backends.native_vision import recognize_words

    length = int.from_bytes(read_exact(channel, 4))
    if not 0 < length <= MAX_HEADER:
        raise ValueError
    seq, size, width, height, kind, box = json.loads(read_exact(channel, length))
    if (
        type(seq) is not int
        or seq != expected
        or type(size) is not int
        or not 0 < size <= MAX_FRAME
    ):
        raise ValueError
    if kind not in KINDS or not all(
        type(v) in (int, float) and 0 < v <= 16384 for v in (width, height)
    ):
        raise ValueError
    if box is not None and (
        kind not in ("caption", "detail")
        or not isinstance(box, list)
        or len(box) != 4
        or any(type(v) not in (int, float) or not math.isfinite(v) for v in box)
        or min(box) < 0
        or min(box[2:]) <= 0
    ):
        raise ValueError
    if kind == "caption" and box is None:
        raise ValueError
    region = (box[0], box[1], box[2], box[3]) if box is not None else None
    tokens = recognize_words(_read_frame(channel, size), width, height, kind, region)
    rows = [[t.text, t.confidence, t.x, t.y, t.width, t.height] for t in tokens]
    response = json.dumps([seq, rows], allow_nan=False).encode("ascii")
    if len(response) > MAX_REPLY:
        raise ValueError
    channel.sendall(len(response).to_bytes(4) + response)


def serve(channel: socket.socket, warm: bool) -> None:
    import objc

    from quietphone.backends.native_vision import _text_classes

    # Give a waiting frame priority over synthetic work.
    _text_classes()
    if warm and not select.select([channel], [], [], 0)[0]:
        with objc.autorelease_pool():
            try:
                _warm(channel)
            except Exception:
                # Synthetic preparation is optional. Real OCR must succeed independently.
                pass
    seq = 0
    while True:
        seq += 1
        with objc.autorelease_pool():
            _answer(channel, seq)


if __name__ == "__main__":
    with socket.socket(fileno=int(sys.argv[1])) as sock:
        if sock.family != socket.AF_UNIX:
            raise SystemExit(2)
        try:
            serve(sock, sys.argv[2] == "warm")
        except ConnectionError:
            pass
