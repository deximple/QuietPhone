"""Anonymous, deadline-bound OCR. Fixtures never contact a device."""

import json
import socket
import subprocess
import sys
import time
from types import SimpleNamespace

import pytest
from tests.unit.test_operating_path import World

from quietphone.backends import vision_process as vp
from quietphone.models import FocusSample, OcrToken, Permissions


def test_preparation_is_only_for_an_eligible_reader(tmp_path):
    world = World(tmp_path)
    events = world.reads
    services = world.platform._services
    services.prepare_reader = lambda: events.append("prepare")
    services.end_observation = lambda: events.append("close")
    for args in (("status", "--check"), ("doctor",), ("find", "x", "--exact")):
        world.run(*args)
        assert "prepare" not in events
    for change in ("permission", "mirror", "strict", "pointer", "hidden"):
        w = World(tmp_path)
        w.platform._services.prepare_reader = lambda: events.append("prepare")
        if change == "permission":
            w.platform._services.permissions = lambda: Permissions(True, False, True)
        elif change == "mirror":
            w.focus = FocusSample(w.window.pid, w.window.pid, 0, 0)
        elif change == "strict":
            w.idle = 0
        elif change == "pointer":
            w.hit = None
        else:
            w.visible = False
        assert not w.run("find", "Settings", "--mode", "strict")[0]["ok"]
        assert "prepare" not in events and not w.sent
    events.clear()
    result, _ = world.run("find", "Settings")
    assert result["ok"] and events.index("hit") < events.index("prepare") < events.index("confirm")
    assert events.index("confirm") < events.index("ocr_start") < events.index("close")
    assert not world.sent


@pytest.mark.parametrize("conflict", ["pointer", "helper", "hidden", "restart"])
def test_helper_refusal_during_preparation_never_reads_or_posts(tmp_path, conflict):
    w = World(tmp_path).armed()
    events = []
    w.platform._services.end_observation = lambda: events.append("close")

    def prepare():
        events.append("prepare")
        if conflict == "pointer":
            w.hit = w.window.window_id
        if conflict == "helper":
            w.confirm = lambda _: "snapshot_failed"
        if conflict == "hidden":
            w.visible = False
        if conflict == "restart":
            w.windows = []

    w.platform._services.prepare_reader = prepare
    result, _ = w.run("tap", "--text", "Settings")
    assert not result["ok"] and not result["retry_safe"]
    assert events == ["prepare", "close"]
    assert not w.sent and "ocr_start" not in w.reads


def test_vision_timeout_is_redacted_and_never_replays(tmp_path):
    w = World(tmp_path).armed()

    def timeout(*args):
        raise vp.VisionTimeout("private word")

    w.platform._services.recognize_frame = timeout
    result, _ = w.run("tap", "--text", "Settings")
    assert result["code"] == "HOST_FAILURE" and not result["retry_safe"] and not w.sent
    assert "private word" not in str(result) and result["data"]["error"] == "VisionTimeout"
    assert "OCR" in result["message"]
    assert w.lock.try_lock()
    w.lock.release_lock()


def test_timeout_after_submission_preserves_receipt(tmp_path):
    w = World(tmp_path).armed()

    def recognize(window, command, poll):
        if w.records:
            raise vp.VisionTimeout("private word")
        return w.screen

    w.platform._services.recognize_frame = recognize
    result, _ = w.run("tap", "--text", "Settings", "--expect", "Next")
    assert w.kinds == [1, 2] and result["delivery"] == "submitted"
    assert result["code"] == "EFFECT_UNVERIFIED" and not result["retry_safe"]
    assert "private word" not in str(result)


def test_process_receives_no_cli_input_or_phone_identity(monkeypatch):
    calls = []

    def start(args, **kwargs):
        calls.append(args)
        assert all(kwargs[k] == subprocess.DEVNULL for k in ("stdin", "stdout", "stderr"))
        (fd,) = kwargs["pass_fds"]
        assert args[0:2] == [sys.executable, "-I"] and str(fd) in args
        return SimpleNamespace(poll=lambda: 0, wait=lambda timeout: 0)

    monkeypatch.setattr(vp.subprocess, "Popen", start)
    client = vp.VisionProcess()
    client.start()
    client.start()
    client.close()
    client.close()
    assert len(calls) == 1


@pytest.mark.parametrize(
    "bad",
    [
        None,
        "not a list",
        [[False, 1, 20, 30, 10, 15]],
        [["Name", True, 0, 0, 1, 1]],
        [["Name", 1.5, 0, 0, 1, 1]],
        [["Name", 1, 1, float("inf"), 2, 2]],
        [["Name", 1, 50, 50, -1, 20]],
        [["Name", 1, 10]],
        [["Name", 1, 1, 2, 3, 4, True]],
    ],
)
def test_malformed_or_unexpected_ocr_evidence_fails_closed(bad):
    with pytest.raises(ValueError):
        vp.decode_words(json.dumps([3, bad]).encode(), 3)


def test_word_protocol_has_no_target_fields_and_pins_each_response():
    payload = json.dumps([2, [["설정", 1, 30.5, 60, 31, 14]]]).encode()
    assert vp.decode_words(payload, 2) == [OcrToken("설정", 1, 30.5, 60, 31, 14)]
    with pytest.raises(ValueError):
        vp.decode_words(payload, 1)


@pytest.mark.parametrize("payload", [b"", b"\x00", (vp.MAX_REPLY + 1).to_bytes(4), b"\0\0\0\x04a"])
def test_partial_and_oversized_replies_are_never_accepted(payload):
    a, b = socket.socketpair()
    with a, b:
        b.sendall(payload)
        b.shutdown(socket.SHUT_WR)
        with pytest.raises((OSError, ValueError)):
            vp.receive(a, time.monotonic() + 1)


def test_a_stalled_reader_is_reaped_even_after_a_partial_reply(monkeypatch):
    children = []
    original = subprocess.Popen

    def stall(args, **kwargs):
        (fd,) = kwargs["pass_fds"]
        code = f"import os,time;os.write({fd}, b'\\x00');time.sleep(60)"
        child = original([sys.executable, "-I", "-c", code], **kwargs)
        children.append(child)
        return child

    monkeypatch.setattr(vp.subprocess, "Popen", stall)
    client = vp.VisionProcess()
    started = time.monotonic()
    with pytest.raises(vp.VisionTimeout):
        client.read(b"synthetic", 400, 866, "auto", None, deadline=started + 0.25)
    assert time.monotonic() - started < 3
    assert len(children) == 1 and children[0].poll() is not None
    client.close()


@pytest.mark.parametrize("conflict", ["focus", "pointer", "unknown", "space"])
def test_ocr_ends_at_a_mirror_conflict_before_native_call_returns(tmp_path, conflict):
    from threading import Event

    w = World(tmp_path).armed()
    w.real_time = True
    interrupted = Event()
    services = w.platform._services

    def hold(*args):
        if conflict == "focus":
            w.focus = FocusSample(3, w.window.pid, 9, 10)
        elif conflict == "pointer":
            w.hit = w.window.window_id
        elif conflict == "unknown":
            w.hit = None
        else:
            w.visible = False
        if not interrupted.wait(timeout=1.5):
            raise RuntimeError("waited too long")
        raise ConnectionError("private word")

    services.interrupt_reader = interrupted.set
    services.recognize_frame = hold
    result, _ = w.run("tap", "--text", "Settings")
    assert interrupted.is_set() and not result["ok"]
    assert result["code"] in ("FOCUS_CHANGED", "HUMAN_ACTIVE", "ACTIVITY_UNKNOWN")
    assert "private word" not in str(result)
    assert not result["retry_safe"] and not w.sent


def test_process_can_be_reused_after_a_clean_close(monkeypatch):
    starts = []
    original = subprocess.Popen

    def reply(args, **kwargs):
        (fd,) = kwargs["pass_fds"]
        code = (
            f"import socket, json;s=socket.socket(fileno={fd});n=int.from_bytes(s.recv(4));"
            "header=json.loads(s.recv(n));s.recv(header[1]);b=json.dumps([header[0],[]]).encode();"
            "assert header[0]==1;s.sendall(len(b).to_bytes(4)+b)"
        )
        starts.append(True)
        return original([sys.executable, "-I", "-c", code], **kwargs)

    monkeypatch.setattr(vp.subprocess, "Popen", reply)
    reader = vp.VisionProcess()
    for _ in range(2):
        try:
            assert (
                reader.read(b"generated", 400, 866, "auto", None, deadline=time.monotonic() + 5)
                == []
            )
        finally:
            reader.close()
    assert len(starts) == 2


def test_doctor_ocr_runs_only_when_requested_and_cannot_grant_permissions(tmp_path, monkeypatch):
    from quietphone.backends import vision_diagnostic

    w = World(tmp_path)
    w.platform._services.doctor_readers = lambda: {}
    calls = []

    def probe():
        calls.append(1)
        return {"first": 520, "repeat": 90, "fixed": 115}

    monkeypatch.setattr(vision_diagnostic, "measure", probe)
    assert "ocr" not in w.run("doctor")[0]["data"] and not calls
    result, code = w.run("doctor", "--ocr")
    assert not code and result["data"]["ocr"]["ready"] and result["data"]["ocr"]["synthetic"]
    assert result["data"]["ocr"]["timing_ms"]["first"] == 520
    assert not result["data"]["ready"] and not result["data"]["observation_ready"]
    strict, code = w.run("doctor", "--ocr", "--strict")
    assert code and strict["code"] == "PERMISSION_REQUIRED"
    assert len(calls) == 2 and not w.reads and not w.sent


@pytest.mark.parametrize("error", [ValueError, vp.VisionTimeout])
def test_doctor_never_exposes_reader_errors_or_claims_ocr_readiness(tmp_path, monkeypatch, error):
    from quietphone.backends import vision_diagnostic

    def probe():
        raise error("secret screen details")

    w = World(tmp_path)
    monkeypatch.setattr(vision_diagnostic, "measure", probe)
    result, code = w.run("doctor", "--ocr")
    assert code == 3 and result["code"] == "HOST_FAILURE"
    assert not result["data"]["ocr"]["ready"] and not result["retry_safe"]
    assert not result["data"]["ready"] and not result["data"]["input_ready"]
    assert "secret" not in str(result)
    assert not w.sent and not w.reads


def test_worker_close_after_a_spawn_failure_is_safe(monkeypatch):
    def fail(*args, **kwargs):
        raise OSError

    client = vp.VisionProcess()
    monkeypatch.setattr(vp.subprocess, "Popen", fail)
    with pytest.raises(OSError):
        client.start()
    client.close()
    client.interrupt()


@pytest.mark.parametrize(
    "header",
    [
        [1, 0, 400, 866, "auto", None],
        [1, 1, 0, 866, "fixed", None],
        [1, 1, 400, 866, "type", None],
        [1, 1, 400, 866, "auto", [0, 0, 20, 30]],
        [1, 1, 400, 866, "caption", None],
        [1, 1, 400, 866, "detail", [-10, 0, 32, 20]],
        [1, 1, 400, 866, "detail", [0, 5, 0, 32]],
        [1, 1, 400, 866, "detail", [0, 5, "a", 2]],
        [1, vp.MAX_FRAME + 1, 400, 866, "chat", None],
        [2, 1, 400, 866, "chat", None],
    ],
)
def test_invalid_jobs_cannot_reach_recognition(header):
    from quietphone.backends.vision_worker import _answer

    data = json.dumps(header).encode()
    a, b = socket.socketpair()
    with a, b:
        a.sendall(len(data).to_bytes(4) + data)
        a.shutdown(socket.SHUT_WR)
        with pytest.raises(ValueError):
            _answer(b, 1)


def test_response_is_bound_to_request_and_contains_only_words(monkeypatch):
    from quietphone.backends import native_vision, vision_worker
    from quietphone.models import IconBox

    def words(data, width, height, mode, region):
        assert (data, width, height, mode, region) == (b"img", 400, 866, "detail", (1, 2, 3, 4))
        return [OcrToken("Music", 1, 2, 3, 4, 5, icon=IconBox(42, 43, 44, 45))]

    monkeypatch.setattr(native_vision, "recognize_words", words)
    data = json.dumps([1, 3, 400, 866, "detail", [1, 2, 3, 4]]).encode()
    a, b = socket.socketpair()
    with a, b:
        a.sendall(len(data).to_bytes(4) + data + b"img")
        vision_worker._answer(b, 1)
        assert vp.decode_words(vp.receive(a, time.monotonic() + 2), 1) == [
            OcrToken("Music", 1, 2, 3, 4, 5)
        ]


def test_live_adapter_unlinks_file_before_ocr_and_releases_after_error(monkeypatch):
    from contextlib import nullcontext
    from pathlib import Path

    from quietphone.backends import live_mac
    from quietphone.models import Window

    files = []

    def writer(argv, **kwargs):
        assert argv[0] == "/usr/sbin/screencapture" and kwargs["stdin"] == subprocess.DEVNULL
        path = Path(argv[-1])
        assert path.parent.stat().st_mode & 0o777 == 0o700
        path.write_bytes(b"synthetic")
        files.append(path)

    def recognize(frame, window, command, state, *, reader, doubled):
        assert doubled is False
        assert not files[0].parent.exists()
        assert frame == b"synthetic"
        raise vp.VisionTimeout

    monkeypatch.setitem(sys.modules, "objc", SimpleNamespace(autorelease_pool=nullcontext))
    monkeypatch.setattr(live_mac.subprocess, "run", writer)
    monkeypatch.setattr(live_mac, "_read_capture", recognize)
    services = live_mac._live_services()
    with pytest.raises(vp.VisionTimeout):
        services.recognize(Window(1, 3, "", 0, 0, 400, 866))
    assert len(files) == 1 and not files[0].parent.exists()


def test_find_and_verify_native_timing_is_not_a_reuse_permit(tmp_path):
    w = World(tmp_path)
    seen = []

    def observe(win, command, poll):
        assert poll.measure_only
        poll.record_io(0.003, 0.006)

        def read():
            seen.append(command)
            return w.screen

        return poll.read(b"frame", win, command, read)

    w.platform._services.recognize_frame = observe
    for args in (("find", "Settings"), ("verify", "--text", "Settings")):
        result, _ = w.run(*args)
        timing = result["data"]["timing_ms"]
        assert timing["capture"] == 3 and timing["recognition"] == 6
    assert seen == ["find", "verify"] and not w.sent


def test_import_only_overlap_never_authorizes_capture_on_a_denied_host(tmp_path):
    w = World(tmp_path)
    services = w.platform._services
    events = []
    services.preload_reader = lambda: events.append("load")
    services.prepare_reader = lambda: events.append("exercise")
    services.end_observation = lambda: events.append("close")
    services.hit_testing_available = lambda: False
    assert w.run("wait", "--text", "Settings", "--timeout", "0")[0]["code"] == "USAGE"
    assert not events
    result, _ = w.run("find", "Settings", "--exact")
    assert result["code"] == "ACTIVITY_UNKNOWN"
    assert events == ["load", "close"] and not w.reads and not w.sent
    assert w.lock.try_lock()
    w.lock.release_lock()


def test_live_preparation_does_not_touch_a_screen_or_inherit_queries(monkeypatch):
    from quietphone.backends import live_mac

    calls = []

    class Probe:
        def start(self, *, warm):
            if not calls:
                calls.append(warm)

        def close(self):
            calls.append("closed")

        def interrupt(self):
            calls.append("interrupted")

    monkeypatch.setattr(live_mac, "VisionProcess", Probe)
    for binary in (None, "/synthetic-helper"):
        calls.clear()
        monkeypatch.setattr(live_mac.shutil, "which", lambda name: binary)
        services = live_mac._live_services()
        services.preload_reader()
        assert calls == ([] if binary else [False])
        services.prepare_reader()
        services.interrupt_reader()
        services.end_observation()
        assert calls == [bool(binary), "interrupted", "closed"]


def test_read_deadlines_include_follow_up_crops_and_observation_budget(monkeypatch):
    from quietphone.backends import live_mac
    from quietphone.backends.frame_poll import FramePoll
    from quietphone.models import Window

    deadlines = []

    class Reader:
        def read(self, frame, width, height, kind, box, *, deadline):
            deadlines.append(deadline)
            return []

    def interpret(frame, width, height, command, words):
        words("auto", None)
        return words("caption", (0, 0, 60, 20))

    monkeypatch.setattr(live_mac, "_interpret_frame", interpret)
    monkeypatch.setattr(live_mac, "time", SimpleNamespace(monotonic=lambda: 15))
    for limit in (None, 19, 90):
        live_mac._read_capture(
            b"img",
            Window(1, 2, "", 0, 0, 400, 866),
            "wait",
            FramePoll(deadline=limit),
            reader=Reader(),
        )
    assert deadlines == [23, 23, 19, 19, 23, 23]


def test_broken_or_unknown_stream_can_never_start_another_read(tmp_path):
    from tests.unit.test_observe import run

    world = World(tmp_path)
    events = []
    world.platform._services.end_observation = lambda: events.append("closed")
    world.platform._services.preload_reader = lambda: events.append("loaded")

    def stop(*args):
        raise vp.VisionTimeout("private worker content")

    world.platform._services.recognize_frame = stop
    rows, code = run(world, [b'{"find":["Settings"]}', b'{"find":["Next"]}'])
    assert code == 3 and len(rows) == 1 and rows[0]["code"] == "HOST_FAILURE"
    assert not rows[0]["retry_safe"] and "private" not in str(rows)
    assert world.reads.count("confirm") == 1 and events == ["loaded", "closed"]
    assert not world.sent and world.lock.try_lock()
    world.lock.release_lock()


def test_mirror_interrupt_unblocks_a_real_socket_and_reaps_the_child(monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event

    children = []
    original = subprocess.Popen
    receive = vp.receive
    waiting = Event()

    def stall(args, **kwargs):
        (fd,) = kwargs["pass_fds"]
        code = f"import socket,time;s=socket.socket(fileno={fd});s.recv(512);time.sleep(60)"
        child = original([sys.executable, "-I", "-c", code], **kwargs)
        children.append(child)
        return child

    def notify(channel, deadline):
        waiting.set()
        return receive(channel, deadline)

    monkeypatch.setattr(vp.subprocess, "Popen", stall)
    monkeypatch.setattr(vp, "receive", notify)
    client = vp.VisionProcess()
    try:
        with ThreadPoolExecutor(max_workers=1) as pool:
            request = pool.submit(
                client.read, b"test", 400, 866, "fixed", None, deadline=time.monotonic() + 8
            )
            assert waiting.wait(timeout=3)
            client.interrupt()
            with pytest.raises(ConnectionError):
                request.result(timeout=2)
            assert len(children) == 1 and children[0].poll() is not None
    finally:
        client.close()


def test_no_capture_or_event_adapter_is_imported_by_the_worker():
    code = """
import sys
from quietphone.backends import vision_worker, native_vision
for name in ("live_mac", "macos", "agent_desktop", "skylight", "native_search"):
    assert "quietphone.backends." + name not in sys.modules
assert 'quietphone.capture' not in sys.modules
"""
    subprocess.run([sys.executable, "-c", code], check=True, timeout=10)


def test_diagnostic_requires_both_labels_on_every_pass(monkeypatch):
    from quietphone.backends import vision_diagnostic

    events = []

    class Reader:
        def read(self, frame, width, height, kind, box, *, deadline):
            events.append((frame, kind, deadline))
            words = [OcrToken("Sample", 1, 1, 2)]
            if kind == "auto":
                words.append(OcrToken("테스트", 1, 3, 4))
            return words

        def close(self):
            events.append("closed")

    monkeypatch.setattr(vision_diagnostic, "VisionProcess", Reader)
    monkeypatch.setattr(vision_diagnostic, "_sample", lambda: b"invented")
    with pytest.raises(ValueError):
        vision_diagnostic.measure()
    assert [item[1] for item in events[:-1]] == ["auto", "auto", "fixed"]
    assert len({item[2] for item in events[:-1]}) == 1 and events[-1] == "closed"


@pytest.mark.skipif(sys.platform != "darwin", reason="Requires native Apple Vision")
def test_actual_generated_diagnostic_runs_in_isolated_python_without_a_mirror(
    tmp_path, monkeypatch
):
    from quietphone.backends import vision_diagnostic

    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PYTHONPATH", str(tmp_path))
    (tmp_path / "Vision.py").write_text("raise AssertionError('unexpected module')\n")
    timings = vision_diagnostic.measure()
    assert set(timings) == {"first", "repeat", "fixed"} and min(timings.values()) >= 0
    assert list(tmp_path.iterdir()) == [tmp_path / "Vision.py"]
