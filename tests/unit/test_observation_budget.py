"""Run the observation paths without capturing, starting Vision or posting OS events."""

import sys
from contextlib import nullcontext
from types import SimpleNamespace

import pytest
from tests.unit.test_operating_path import World, tok
from tests.unit.test_search_path import Events, empty, results

from quietphone import errors, room_map
from quietphone.backends import live_mac
from quietphone.backends.frame_poll import FramePoll


@pytest.fixture
def stalled(tmp_path, monkeypatch):
    world = World(tmp_path).armed()
    clock = SimpleNamespace(monotonic=lambda: world.now, sleep=lambda _: None)

    def capture(writer, read):
        world.now += 0.025
        return b"generated"

    def stall(self, *args, deadline):
        world.now = deadline
        raise errors.VisionTimeout("private worker message")

    monkeypatch.setattr(live_mac, "time", clock)
    monkeypatch.setattr(live_mac, "process_private_capture", capture)
    monkeypatch.setattr(live_mac.VisionProcess, "read", stall)
    monkeypatch.setitem(sys.modules, "objc", SimpleNamespace(autorelease_pool=nullcontext))
    observe = live_mac._live_services().recognize_frame

    def recognize(window, command, poll):
        if poll is None or poll.deadline is None:
            return world.screen
        return observe(window, command, poll)

    world.platform._services.recognize_frame = recognize
    return world


def test_wait_expiry_during_recognition_preserves_timing_and_counts(stalled):
    report, code = stalled.run("wait", "--text", "Settings", "--timeout", "1")
    assert code and report["code"] == "TARGET_NOT_FOUND"
    assert not report["retry_safe"] and report["effect"] == "unverified"
    data = report["data"]
    assert data["readings"] == 1 and data["ocr_reused"] == 0 and data["elapsed_ms"] == 1000
    assert data["timing_ms"]["capture"] == 25 and data["timing_ms"]["recognition"] == 975
    assert not stalled.sent and "private" not in str(report)


def test_reader_limit_before_wait_expiry_is_still_a_host_failure(stalled):
    report, code = stalled.run("wait", "--text", "Settings", "--timeout", "10")
    assert code and report["code"] == "HOST_FAILURE"
    assert report["data"]["error"] == "VisionTimeout" and "private" not in str(report)
    assert not report["retry_safe"] and not stalled.sent


def test_expired_budget_after_capture_does_not_dispatch_to_worker(monkeypatch, tmp_path):
    world = World(tmp_path)
    monkeypatch.setattr(live_mac, "time", SimpleNamespace(monotonic=lambda: 10))
    reader = SimpleNamespace(read=lambda *args, **kwargs: pytest.fail("late dispatch"))
    with pytest.raises(errors.ObservationExpired):
        live_mac._read_capture(b"test", world.window, "wait", FramePoll(deadline=10), reader=reader)


def test_tap_expiry_during_recognition_keeps_original_receipt(stalled):
    report, code = stalled.run("tap", "--text", "Settings", "--expect", "Next", "--timeout", "1")
    assert code and report["code"] == "EFFECT_UNVERIFIED" and report["delivery"] == "submitted"
    verification = report["data"]["verification"]
    assert verification["reason"] == "timeout" and verification["readings"] == 1
    assert verification["timing_ms"]["recognition"] == 975
    assert stalled.kinds == [1, 2] and not report["retry_safe"]


@pytest.mark.parametrize("scroll", [False, True])
def test_expiry_during_guided_read_stops_without_replay(stalled, scroll):
    events = Events(stalled)
    stalled.platform._services.open_search = lambda: events
    stalled.platform._services.hit_at = lambda x, y: stalled.window.window_id
    stalled.screen = results(("회의 일정", 300)) if scroll else empty()
    report, code = stalled.run(
        "search", "--results" if scroll else "--text", "회의", "--pages", "2"
    )
    assert code and report["code"] == "EFFECT_UNVERIFIED" and report["delivery"] == "submitted"
    assert report["data"]["reason"] == ("no_verified_movement" if scroll else "timeout")
    assert (len(events.keys), len(events.wheels)) == ((0, 2) if scroll else (2, 0))
    assert not report["retry_safe"] and "private" not in str(report)


@pytest.mark.parametrize(
    "cx,cy,inside", [(23, 400, False), (380, 400, False), (200, 840, False), (30, 400, True)]
)
def test_room_detail_only_dispatches_a_complete_crop(monkeypatch, cx, cy, inside):
    tokens = [tok("도크"), tok("빠른 명령")]
    evidence = {"number_one": True, "badges": [(cx, cy)]}
    monkeypatch.setattr(
        room_map, "annotate_panel", lambda *args: room_map.RoomPanel(tokens, evidence)
    )
    monkeypatch.setattr(live_mac, "image_data", lambda frame: frame)
    monkeypatch.setattr(live_mac, "_icon_pixels", lambda *args: bytearray())
    calls = []

    def words(kind, box):
        calls.append((kind, box))
        return [tok("거실")] if kind == "detail" else tokens

    panel = live_mac._interpret_frame(b"generated", 320, 693, "find", words)
    assert isinstance(panel, room_map.RoomPanel) and panel.evidence == evidence
    assert calls == (
        [("auto", None), ("detail", pytest.approx((0, 330.4, 48, 22.4)))]
        if inside
        else [("auto", None)]
    )
    assert panel == (tokens + [tok("거실")] if inside else tokens)


@pytest.mark.parametrize(
    "limit,expected", [(18, errors.ObservationExpired), (18.1, errors.VisionTimeout)]
)
def test_late_cleanup_keeps_the_original_controlling_deadline(
    monkeypatch, tmp_path, limit, expected
):
    world = World(tmp_path)
    clock = SimpleNamespace(now=10)
    monkeypatch.setattr(live_mac, "time", SimpleNamespace(monotonic=lambda: clock.now))

    def stall(*args, deadline):
        assert deadline == 18
        clock.now = 19
        raise errors.VisionTimeout

    with pytest.raises(expected):
        live_mac._read_capture(
            b"test",
            world.window,
            "wait",
            FramePoll(deadline=limit),
            reader=SimpleNamespace(read=stall),
        )
