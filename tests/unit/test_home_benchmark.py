"""Home benchmarks must stop without revealing labels, taking input or losing approval."""

from dataclasses import replace
from types import SimpleNamespace

import pytest
from tests.unit.test_operating_path import World, tok

from quietphone.models import IconBox, OcrToken, Window

ARGS = ("benchmark", "--home")


@pytest.fixture
def home(tmp_path):
    world = World(tmp_path).armed()
    world.screen = [
        OcrToken(f"hidden {i}", 1, x, 200, icon_grid=True, icon=IconBox(x, 154, 57, 57))
        for i, x in enumerate((58, 152, 242, 334))
    ]
    world.read_commands = []
    services = world.platform._services
    services.process_epoch = lambda: world.epoch

    def read(window, command, poll):
        assert command == "home"
        world.read_commands.append(command)
        poll.record_io(0.025, 0.07)
        return world.platform.recognize(window)

    services.recognize_frame = read
    return world


def test_home_reads_have_no_coordinates_private_labels_or_events(home):
    result, code = home.run(*ARGS)
    assert code == 0 and result["ok"]
    assert result["delivery"] == "not_attempted" and not result["retry_safe"]
    assert not result["privacy"]["ocr_text_returned"]
    assert "hidden" not in str(result) and "window_id" not in str(result)
    assert result["data"]["source"] == "home"
    assert result["data"]["completed"] == len(home.read_commands) == 3
    assert all(r["capture"] == 25 and r["recognition"] == 70 for r in result["data"]["samples_ms"])
    assert not home.sent


@pytest.mark.parametrize(
    "change",
    [
        lambda w: w.store.clear(),
        lambda w: setattr(w, "hit", w.window.window_id),
        lambda w: setattr(w, "visible", False),
        lambda w: setattr(w, "generation", w.generation + 1),
    ],
)
def test_unapproved_or_competing_session_cannot_capture(home, change):
    change(home)
    result, code = home.run(*ARGS)
    assert code and result["code"] != "USAGE" and not result["retry_safe"]
    assert not home.read_commands and not home.sent


@pytest.mark.parametrize(
    "change",
    [
        lambda w: w.screen.append(tok("Passcode")),
        lambda w: setattr(w, "screen", w.screen[:2]),
        lambda w: setattr(w, "screen", [replace(t, icon=None) for t in w.screen]),
        lambda w: setattr(w, "screen", [replace(t, text="other") for t in w.screen]),
        lambda w: setattr(w, "screen", [replace(t, confidence=0.1) for t in w.screen]),
        lambda w: setattr(w, "screen", [replace(t, detail_only=True) for t in w.screen]),
        lambda w: setattr(w, "screen", [replace(t, text=t.text + " changed") for t in w.screen]),
        lambda w: w.store.clear(),
        lambda w: setattr(w, "hit", w.window.window_id),
    ],
)
def test_stop_when_same_home_grid_is_no_longer_verified(home, change):
    home.hooks["ocr_start", 2] = change
    result, code = home.run(*ARGS)
    assert code and not result["ok"] and not result["retry_safe"]
    assert result["data"]["completed"] == 1 and len(home.read_commands) == 2
    assert "hidden" not in str(result) and not home.sent


@pytest.mark.parametrize(
    "bad", [("--synthetic",), ("--samples", "31"), ("--fixture-run", "QP-RUN-ABCD1234")]
)
def test_ambiguous_source_rejected_before_live_checks(home, bad):
    data, code = home.run(*ARGS, *bad)
    assert code == 2 and data["code"] == "USAGE" and not home.reads and not home.sent


def fake_framework():
    calls = []
    image = object()
    return SimpleNamespace(
        CGRectNull=None,
        kCGWindowListOptionIncludingWindow=8,
        kCGWindowImageBoundsIgnoreFraming=1,
        kCGWindowImageBestResolution=4,
        CGWindowListCreateImage=lambda *a: calls.append(a) or image,
        CGImageGetWidth=lambda _: 780,
        CGImageGetHeight=lambda _: 1688,
        calls=calls,
    )


def test_capture_is_limited_to_the_approved_window():
    from quietphone.backends.window_image import window_image

    q = fake_framework()
    assert window_image(q, Window(1, 33, "", 44, 10, 390, 844))
    assert q.calls == [(None, 8, 33, 5)]


@pytest.mark.parametrize("wid,scale", [(0, 2), (-1, 2), (True, 2), (12, 0), (12, 1.2), (12, 8)])
def test_invalid_target_or_resolution_cannot_produce_pixels(wid, scale):
    from quietphone.backends.window_image import window_image

    q = fake_framework()
    q.CGImageGetWidth = lambda _: int(390 * scale)
    with pytest.raises(ValueError):
        window_image(q, Window(1, wid, "", 44, 10, 390, 844))
    if wid != 12:
        assert not q.calls


def test_home_reports_reader_timeout_only_by_its_safe_type(home):
    from quietphone.errors import VisionTimeout

    def stall(w):
        raise VisionTimeout("private label")

    home.hooks["ocr_start", 1] = stall
    report, code = home.run(*ARGS)
    assert code and report["code"] == "HOST_FAILURE"
    assert report["data"]["error"] == "VisionTimeout"
    assert "private label" not in str(report) and not home.sent


def cache_reads(world, frames):
    calls = []
    raw = world.platform._services.recognize_frame
    it = iter(frames)

    def read(window, command, poll):
        frame = next(it)
        calls.append(frame)
        return poll.read(frame, window, command, lambda: raw(window, command, poll))

    world.platform._services.recognize_frame = read
    return calls


def home_stream(world, lines):
    import json
    from io import StringIO

    from quietphone.observe import serve

    out = StringIO()
    code = serve(world.platform, (q.encode() for q in lines), out, home=True)
    return code, [json.loads(line) for line in out.getvalue().splitlines()]


def test_home_stream_checks_every_request_and_reuses_only_identical_frames(home):
    calls = cache_reads(home, [b"a", b"a", b"b"])
    code, replies = home_stream(
        home, ['{"find":["hidden 0","Other"]}', '{"find":["hidden 1"]}', '{"find":["Other"]}']
    )
    assert not code and not home.sent
    assert len(home.read_commands) == 2 and len(calls) == home.reads.count("confirm") == 3
    assert [r["data"]["ocr_reused"] for r in replies] == [False, True, False]
    assert [r["data"]["verified"] for r in replies] == [[True, False], [True], [False]]
    assert "hidden" not in str(replies) and "window_id" not in str(replies)


def test_home_cache_does_not_cross_streams_or_affect_regular_observation(home):
    cache_reads(home, [b"a", b"a"])
    for _ in range(2):
        code, replies = home_stream(home, ['{"find":["hidden 0"]}'])
        assert not code and replies[0]["data"]["verified"] == [True]
        assert not replies[0]["data"]["ocr_reused"]
    assert len(home.read_commands) == 2


@pytest.mark.parametrize(
    "invalid", ['{"wait":"Clock"}', '{"tap":"Settings"}', '{"verify":"Settings"}']
)
def test_home_only_accepts_find(home, invalid):
    code, replies = home_stream(home, [invalid])
    assert code == 2 and replies[0]["code"] == "USAGE"
    assert not home.read_commands and not home.sent


def test_home_cache_hits_recheck_approval(home):
    calls = cache_reads(home, [b"a", b"a"])
    home.hooks["confirm", 2] = lambda w: w.store.clear()
    code, replies = home_stream(home, ['{"find":["hidden 0"]}'] * 3)
    assert code and len(replies) == 2 and len(calls) == 1 and not home.sent
    assert replies[1]["code"] == "DEVICE_IDENTITY_UNVERIFIED"


def test_home_weak_duplicate_refuses_requested_icon(home):
    home.screen.append(tok("hidden 0", conf=0.01))
    code, replies = home_stream(home, ['{"find":["hidden 0"]}'] * 2)
    assert code and len(replies) == 1 and replies[0]["code"] == "TARGET_AMBIGUOUS"
    assert not home.sent and "hidden" not in str(replies)


@pytest.mark.parametrize(
    "option,expected", [((), [False, True, False]), (("--fresh",), [False] * 3)]
)
def test_home_benchmark_measures_fresh_and_reused_frames(home, option, expected):
    calls = cache_reads(home, [b"a", b"a", b"b"])
    result, code = home.run(*ARGS, *option)
    assert not code and len(calls) == 3 and not home.sent
    assert [r["ocr_reused"] for r in result["data"]["samples_ms"]] == expected
    assert len(home.read_commands) == 3 - sum(expected)


def test_fresh_cannot_change_offline_benchmark(home):
    result, code = home.run("benchmark", "--synthetic", "--fresh")
    assert code == 2 and result["code"] == "USAGE"


def test_home_saves_only_known_worker_stage(home):
    from quietphone.errors import VisionTimeout

    def stalled(w):
        raise VisionTimeout("private label", stage="response")

    home.hooks["ocr_start", 1] = stalled
    report, code = home.run(*ARGS)
    assert code and report["data"]["stage"] == "response"
    assert "private" not in str(report)


def test_home_never_forwards_an_unknown_worker_stage(home):
    from quietphone.errors import VisionTimeout

    def stalled(w):
        raise VisionTimeout("private label", stage="private stage")

    home.hooks["ocr_start", 1] = stalled
    report, code = home.run(*ARGS)
    assert code and "stage" not in report["data"]
    assert "private" not in str(report)


def test_window_size_bound_before_rendering():
    from quietphone.backends.window_image import window_image

    q = fake_framework()
    q.CGImageGetWidth = lambda _: 5400
    q.CGImageGetHeight = lambda _: 12000
    with pytest.raises(ValueError):
        window_image(q, Window(1, 33, "", 44, 10, 1800, 4000))


@pytest.mark.parametrize("change", ["expire", "restart", "clear", "generation"])
@pytest.mark.parametrize("stream", [True, False])
def test_stale_approval_stops_before_reader_preparation_and_helper(home, change, stream):
    home.platform._services.prepare_reader = lambda: home.reads.append("prepare")
    if change == "expire":
        home.now += 901
    elif change == "restart":
        home.epoch += 1
    elif change == "generation":
        home.generation += 1
    else:
        home.store.clear()
    if stream:
        code, (response,) = home_stream(home, ['{"find":["hidden 0"]}'])
    else:
        response, code = home.run(*ARGS)
    assert code and response["code"] == "DEVICE_IDENTITY_UNVERIFIED"
    assert not response["retry_safe"] and not home.sent
    assert not {"confirm", "prepare", "ocr_start"}.intersection(home.reads)


def test_checked_read_breakdown_contains_only_stage_times(home):
    for data in (
        home.run(*ARGS, "--samples", "1")[0]["data"]["samples_ms"][0],
        home_stream(home, ['{"find":["hidden 0"]}'])[1][0]["data"]["timing"],
    ):
        parts = data["preflight_parts_ms"]
        assert parts.keys() == {"initial", "prepare", "window_check", "before_capture"}
        assert all(isinstance(t, float) and t >= 0 for t in parts.values())
        assert sum(parts.values()) <= data["preflight"] + 1
    assert home.reads.count("confirm") == 2


@pytest.mark.parametrize("hit", [None, 271])
def test_interrupt_confirmation_only_on_first_conflict(home, hit):
    interrupts = []
    home.platform._services.interrupt_confirmation = lambda: interrupts.append(True)
    home.hooks["confirm"] = lambda w: setattr(w, "hit", hit)
    result, code = home.run(*ARGS)
    assert code and result["code"] == ("HUMAN_ACTIVE" if hit else "ACTIVITY_UNKNOWN")
    assert not home.read_commands and not home.sent and interrupts == [True]
