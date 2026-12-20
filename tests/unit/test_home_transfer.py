"""Transport and preparation under one deadline, using synthetic data only."""

import socket
import time

import pytest

from quietphone.backends import vision_process as vp
from quietphone.backends import vision_worker
from quietphone.models import Window


@pytest.mark.parametrize("size", [0, -1, True, 1.5, vp.MAX_FRAME + 1])
def test_read_frame_is_bounded_before_allocation(size):
    with socket.socket() as sock, pytest.raises(ValueError):
        vision_worker._read_frame(sock, size)


@pytest.mark.parametrize("truncate", [False, True])
def test_receive_stitches_fragmented_frames_without_crossing_messages(truncate):
    source = b"hello" * 13271

    class Fragments:
        current = source[:-1] if truncate else source + b"next"

        def recv_into(self, target):
            part = self.current[: min(len(target), 797)]
            target[: len(part)] = part
            self.current = self.current[len(part) :]
            return len(part)

    stream = Fragments()
    if truncate:
        with pytest.raises(ConnectionError):
            vision_worker._read_frame(stream, len(source))
    else:
        result = vision_worker._read_frame(stream, len(source))
        assert result == source and stream.current == b"next"


@pytest.mark.parametrize("mode", ["success", "expired", "error"])
def test_prepare_during_ocr_preserves_deadline_and_closes_failed_reader(monkeypatch, mode):
    import json
    from types import SimpleNamespace

    now = 100.0
    monkeypatch.setattr(vp, "time", SimpleNamespace(monotonic=lambda: now))
    a, b = socket.socketpair()
    with a, b:
        reader = vp.VisionProcess()
        reader._child = type("Child", (), {"poll": lambda _: 0})()
        reader._channel = a
        steps = []

        def prepare():
            nonlocal now
            steps.append("prepare")
            length = int.from_bytes(vp.read_exact(b, 4))
            assert json.loads(vp.read_exact(b, length))[1] == 3
            assert vp.read_exact(b, 3) == b"abc"
            if mode == "error":
                raise ValueError
            if mode == "expired":
                now = 101.0
            b.sendall(b"\x00\x00\x00\x06[1,[]]")

        def run():
            return reader.read(
                b"abc",
                400,
                866,
                "auto",
                None,
                deadline=101.0,
                prepare=prepare,
            )

        if mode == "success":
            assert run() == []
            reader.close()
        else:
            with pytest.raises(ValueError if mode == "error" else vp.VisionTimeout):
                run()
        assert steps == ["prepare"]
        assert reader._child is None and reader._channel is None


def test_pixels_and_recognition_use_one_decode(monkeypatch):
    quartz = pytest.importorskip("Quartz")
    from scripts.benchmark_grouped import frame

    from quietphone import home_icons
    from quietphone.backends.home_poll import HomePoll
    from quietphone.backends.live_mac import _icon_pixels, _read_capture
    from quietphone.backends.native_vision import image_data

    win = Window(4, 3, "", 0, 0, 400, 866)
    data = frame("theme", 0)
    expected = _icon_pixels(image_data(data), 866)
    original = quartz.CGImageSourceCreateImageAtIndex
    calls = []

    def decode(*args):
        calls.append("decode")
        return original(*args)

    def check(words, w, h, pixels):
        assert pixels() is pixels() and pixels() == expected
        calls.append("check")
        return words

    class Reader:
        def read(self, raw, w, h, kind, box, *, deadline, prepare):
            assert raw is data and kind == "auto" and box is None
            assert deadline > time.monotonic()
            calls.append("start")
            prepare()
            calls.append("finish")
            return []

    monkeypatch.setattr(quartz, "CGImageSourceCreateImageAtIndex", decode)
    monkeypatch.setattr(home_icons, "annotate_icons", check)
    _read_capture(data, win, "home", HomePoll(), reader=Reader())
    assert calls == ["decode", "start", "finish", "check"]
