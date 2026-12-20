"""Only sampled intervals after the first complete frame can overlap a live open."""

import pytest
from tests.unit.test_live import OPEN, stream
from tests.unit.test_operating_path import tok
from tests.unit.test_voice import voice_home

from quietphone import conflict
from quietphone.conflict import ConflictWatch


@pytest.mark.parametrize(
    ("ticks", "capture", "now", "expected"),
    [
        ([], 0, 100, 0),
        ([1, 26, 51, 76, 101], None, 102, 0),
        ([1, 26, 51, 76, 101], 102, 102, 0),
        ([1, 26, 51, 76, 101], 50, 102, 2),
        ([1, 26, 51, 76, 101], 0, 102, 3),
        ([1, 26, 51, 76, 101], 0, 200, 0),
        ([1, 26, 51, 76, 101], 0, 89, 0),
        ([1, 26, 51, 126, 151], 0, 152, 1),
        ([1, 2, 3, 4], 0, 4, 0),
        ([1, 26, 51, 26, 51], 0, 51, 0),
    ],
)
def test_only_recent_real_intervals_count(tmp_path, monkeypatch, ticks, capture, now, expected):
    w = voice_home(tmp_path)
    moments = iter([*ticks, now])
    monkeypatch.setattr(conflict, "perf_counter_ns", lambda: next(moments) * 1_000_000)
    watch = ConflictWatch(track_guard=True)
    for _ in ticks:
        watch.note(w.focus, w.hit, w.window)
    assert watch.covered_intervals(capture if capture is None else capture * 1_000_000) == expected


@pytest.mark.parametrize("cadence", ["unobserved", "clean", "takeover", "after", "late"])
def test_overlap_preserves_guard_and_last_fresh_read(tmp_path, monkeypatch, cadence):
    w = voice_home(tmp_path)
    services = w.platform._services
    monkeypatch.setattr(conflict, "perf_counter_ns", lambda: round(w.now * 1e9))
    on_tick = None
    captures = []
    first_done = []
    original_hit = w.hit

    def watched(work, tick):
        nonlocal on_tick
        on_tick = tick
        return work()

    def capture(window, command, poll):
        captures.append(w.now)
        if len(captures) == 1:
            assert poll.measure_only
            poll.captured_ns = round(w.now * 1e9)
            for i in range(6):
                w.now += 0.026
                if cadence == "takeover" and i == 3:
                    w.hit = w.window.window_id
                if cadence != "unobserved":
                    on_tick()
                w.hit = original_hit
            first_done.append(w.now)
        if len(captures) == 2 and cadence == "late":
            return w.screen[:1]
        return w.screen

    services.while_busy = watched
    services.recognize_live_frame = capture
    w.on_tap = lambda w: setattr(w, "screen", [tok("Bluetooth")])
    if cadence == "after":
        w.hooks["sleep"] = lambda w: setattr(w, "hit", w.window.window_id)
    code, rows = stream(["설정 열어 줘"], *OPEN, world=w)
    if cadence in {"takeover", "after", "late"}:
        assert code and not w.sent and not rows[-1]["retry_safe"]
        assert len(captures) == (2 if cadence == "late" else 1)
        return
    assert not code and rows[-1]["effect"] == "verified"
    assert len(captures) == 4 and w.kinds == [1, 2]
    delay = 0.025 if cadence == "clean" else 0.100
    assert captures[1] - first_done[0] == pytest.approx(delay)
