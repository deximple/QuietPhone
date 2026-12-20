"""No real screen, microphone or input. Exercise timestamp provenance and live capture."""

import sys
from contextlib import nullcontext
from time import perf_counter_ns
from types import SimpleNamespace

import pytest
from tests.unit.test_fast_host import W
from tests.unit.test_live import OPEN, stream
from tests.unit.test_operating_path import tok
from tests.unit.test_voice import voice_home

from quietphone import live
from quietphone.backends import live_mac, window_image
from quietphone.backends.frame_poll import FramePoll
from quietphone.expectations import OpenTiming


@pytest.mark.parametrize("command", ["tap", "search", "verify", "home"])
def test_live_window_never_falls_back_to_file_capture(monkeypatch, command):
    monkeypatch.setitem(sys.modules, "objc", SimpleNamespace(autorelease_pool=nullcontext))
    monkeypatch.setattr(live_mac, "process_private_capture", lambda *_: pytest.fail("file"))
    captured = []
    encoder = "encode_window" if command == "home" else "encode_live_window"
    payload = b"frame" if command == "home" else (b"frame", True)
    monkeypatch.setattr(window_image, encoder, lambda w: captured.append(w) or payload)
    monkeypatch.setattr(live_mac, "_read_capture", lambda raw, w, cmd, *a, **kw: [raw, w, cmd])
    service = live_mac._live_services()
    for poll in (None, FramePoll()):
        assert service.recognize_live_frame(W, command, poll) == [b"frame", W, command]
        if poll:
            assert 0 < poll.captured_ns <= perf_counter_ns()
    assert captured == [W, W]

    def missing(_):
        raise ValueError("nil")

    monkeypatch.setattr(window_image, encoder, missing)
    with pytest.raises(ValueError):
        service.recognize_live_frame(W, command, None)


def test_open_marks_time_of_first_frame_in_final_pair_only(tmp_path, monkeypatch):
    clock = []

    def tick():
        clock.append(perf_counter_ns())
        return clock[-1]

    monkeypatch.setattr(live, "perf_counter_ns", tick)
    w = voice_home(tmp_path)
    reads = []
    labels = iter(["Wi-Fi", "Pending", "Bluetooth", "일반", "일반"])
    marks = []

    def read(win, command, poll):
        reads.append(command)
        if poll is None or poll.measure_only:
            return w.screen
        poll.captured_ns = perf_counter_ns()
        marks.append(poll.captured_ns)
        return [tok(next(labels))]

    w.platform._services.recognize_live_frame = read
    code, rows = stream(["설정 열어 줘"], *OPEN, world=w)
    assert code == 0 and len(rows) == 1
    t = rows[0]["data"]["voice_ms"]
    assert 0 <= t["plan"] <= t["tap_up"] < t["first_frame"] <= t["total"]
    assert t["first_frame"] == round((marks[3] - clock[0]) / 1e6, 4)
    assert reads == ["tap"] * 7 and w.kinds == [1, 2]
    assert rows[0]["data"]["verification"]["matched"] == ["일반"]


@pytest.mark.parametrize("case", ["no_confirmation", "stale", "cancel", "find"])
def test_no_success_markers_for_unverified_or_unrelated_results(tmp_path, case):
    w = voice_home(tmp_path)
    phrase = {"cancel": "멈춰", "find": "시계 찾아"}.get(case, "설정 열어 줘")

    def reader(win, command, poll):
        if case == "stale":
            return [tok("Other")]
        return w.screen

    w.platform._services.recognize_live_frame = reader
    _, rows = stream([phrase], *OPEN, world=w)
    t = rows[-1]["data"].get("voice_ms", {})
    assert "first_frame" not in t and "tap_up" not in t
    assert w.kinds == ([1, 2] if case == "no_confirmation" else [])


def test_live_capture_failure_ends_worker_without_replay(tmp_path):
    w = voice_home(tmp_path)
    calls = []

    def fail(*args):
        calls.append(1)
        raise ValueError("hidden")

    w.platform._services.recognize_live_frame = fail
    code, rows = stream(["설정 열어", "설정 열어"], *OPEN, world=w)
    assert code and len(rows) == len(calls) == 1 and not w.sent
    assert not rows[0]["retry_safe"] and "hidden" not in str(rows)


@pytest.mark.parametrize("up,frame", [(None, 12), (11, None), (11, 9), (5, 12), (16, 21)])
def test_offsets_reject_missing_and_impossible_clocks(up, frame):
    assert not OpenTiming(up, frame).offsets(10, 20)


def test_only_a_pinned_live_session_uses_the_new_reader(tmp_path):
    w = voice_home(tmp_path)
    calls = []
    services = w.platform._services
    services.recognize_frame = lambda *args: calls.append("regular")
    services.recognize_live_frame = lambda *args: calls.append("live")
    for enabled, pin in ((False, w.window.window_id), (True, None), (True, w.window.window_id)):
        with w.platform.observation_scope(window_id=pin, live_frames=enabled) as reader:
            reader.recognize_frame(w.window, "tap", None)
    w.platform.recognize_frame(w.window, "tap", None)
    assert calls == ["regular", "regular", "live", "regular"]


def test_stale_timestamp_cannot_attest_a_later_frame(tmp_path):
    w = voice_home(tmp_path)
    labels = iter(["Wi-Fi", "일반", "일반"])

    def read(win, command, poll):
        if poll is None or poll.measure_only:
            return w.screen
        label = next(labels)
        if label == "Wi-Fi":
            poll.captured_ns = perf_counter_ns()
        return [tok(label)]

    w.platform._services.recognize_live_frame = read
    code, rows = stream(["설정 열어 줘"], *OPEN, world=w)
    assert not code and rows[0]["effect"] == "verified"
    assert "first_frame" not in rows[0]["data"]["voice_ms"]


@pytest.mark.skipif(sys.platform != "darwin", reason="Requires native image encoding")
@pytest.mark.parametrize("scale", [1, 2, 3])
def test_small_action_image_doubles_at_one_x_only(monkeypatch, scale):
    import Quartz as q

    from quietphone.backends.benchmark_image import page

    image = window_image.HomeFrame(page(scale=scale, dark=False)).image
    monkeypatch.setattr(window_image, "window_image", lambda *_: image)
    frame, doubled = window_image.encode_live_window(W)
    assert doubled is (scale == 1)
    if scale > 1:
        assert frame[:8] == b"\x89PNG\r\n\x1a\n"
    decoded = window_image.HomeFrame(frame).image
    assert (q.CGImageGetWidth(decoded), q.CGImageGetHeight(decoded)) == (
        400 * max(2, scale),
        866 * max(2, scale),
    )
    assert q.CGColorSpaceGetModel(q.CGImageGetColorSpace(decoded)) == q.CGColorSpaceGetModel(
        q.CGImageGetColorSpace(image)
    )


def test_inverted_i_in_interruption_only_stops_an_action():
    from quietphone.matching import screen_blocks_input, whole_labels

    tokens = [tok("¡Phone in use")]
    assert screen_blocks_input(tokens) == "disconnected"
    assert not whole_labels(tokens, "iPhone in use")


@pytest.mark.parametrize(
    ("command", "doubled", "expected"),
    [
        ("tap", True, "fixed"),
        ("tap", False, "auto"),
        ("text", True, "system"),
        ("search", False, "fixed"),
        ("verify", True, "fixed"),
    ],
)
def test_full_frame_language_order_only_changes_auto_for_doubled_frames(
    monkeypatch, command, doubled, expected
):
    seen = []

    def interpret(_frame, _width, _height, cmd, words):
        assert cmd == command
        kind = {"text": "system", "search": "fixed"}.get(cmd, "auto")
        return words(kind) + words("detail")

    def recognize(_frame, _width, _height, kind, _box):
        seen.append(kind)
        return []

    monkeypatch.setattr(live_mac, "_interpret_frame", interpret)
    monkeypatch.setattr(live_mac, "recognize_words", recognize)
    live_mac._read_capture(b"pixels", W, command, doubled=doubled)
    assert seen == [expected, "detail"]
