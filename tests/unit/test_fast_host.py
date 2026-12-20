"""Host checks still ask macOS on every request. No real windows or events."""

import sys
from types import SimpleNamespace

import pytest

from quietphone.backends import live_mac
from quietphone.models import Window

W = Window(2, 9, "", 0, 0, 400, 866)


def test_permissions_are_queried_once_each_and_revocation_is_visible(monkeypatch):
    calls = []
    allowed = True

    def check(name):
        calls.append(name)
        return allowed

    q = SimpleNamespace(
        CGPreflightScreenCaptureAccess=lambda: check("capture"),
        CGPreflightPostEventAccess=lambda: check("post"),
    )
    monkeypatch.setattr(live_mac, "_quartz", lambda: q)
    monkeypatch.setitem(
        sys.modules, "ApplicationServices", SimpleNamespace(AXIsProcessTrusted=lambda: check("ax"))
    )
    services = live_mac._live_services()
    readers = services.doctor_readers()
    for allowed in (True, False, True):
        calls.clear()
        assert [readers[key]() for key in ("screen_capture", "post_event", "accessibility")] == [
            allowed
        ] * 3
        assert calls == ["capture", "post", "ax"]
        calls.clear()
        assert services.permissions().input_ready is allowed
        assert sorted(calls) == ["ax", "capture", "post"]


def test_on_screen_reads_fresh_ids_and_refuses_an_unknown_list(monkeypatch):
    answers = iter([(1, 9), (1,), (), None, OSError("Space changed")])

    def ids(option, relative):
        assert (option, relative) == (17, 0)
        value = next(answers)
        if isinstance(value, OSError):
            raise value
        return value

    q = SimpleNamespace(kCGWindowListOptionOnScreenOnly=17, CGWindowListCreate=ids)
    monkeypatch.setattr(live_mac, "_quartz", lambda: q)
    services = live_mac._live_services()
    assert [services.mirror_on_screen(W) for _ in range(5)] == [True, False, False, None, None]


@pytest.mark.parametrize("source", ["native", "plain"])
def test_filter_keeps_every_matching_window_including_off_space(monkeypatch, source):
    from quietphone.discovery import select_mirror

    class Rows(list):
        def filteredArrayUsingPredicate_(self, predicate):
            assert predicate == ("kCGWindowOwnerPID == %@", [2])
            return [r for r in self if r["kCGWindowOwnerPID"] == 2]

    rows = [
        {
            "kCGWindowOwnerPID": pid,
            "kCGWindowNumber": wid,
            "kCGWindowIsOnscreen": shown,
            "kCGWindowBounds": {"Width": 400, "Height": 866},
        }
        for pid, wid, shown in [(3, 1, True), (2, 9, True), (2, 11, False)]
    ]

    def query(option, relative):
        assert (option, relative) == (21, 0)
        return Rows(rows) if source == "native" else rows

    app = SimpleNamespace(processIdentifier=lambda: 2)
    application = SimpleNamespace(runningApplicationsWithBundleIdentifier_=lambda _id: [app])
    monkeypatch.setattr(
        live_mac, "_appkit", lambda: SimpleNamespace(NSRunningApplication=application)
    )
    monkeypatch.setattr(
        live_mac,
        "_quartz",
        lambda: SimpleNamespace(kCGWindowListOptionAll=21, CGWindowListCopyWindowInfo=query),
    )
    pred = SimpleNamespace(predicateWithFormat_argumentArray_=lambda expr, args: (expr, args))
    monkeypatch.setitem(sys.modules, "Foundation", SimpleNamespace(NSPredicate=pred))
    services = live_mac._live_services()
    assert [w.window_id for w in services.list_windows()] == [9, 11]
    assert select_mirror(services.list_windows(), process_running=True)[1] == "WINDOW_AMBIGUOUS"
    rows.pop()
    assert services.list_windows() == [W]


def test_native_capture_timer_splits_private_write_and_reader(monkeypatch, tmp_path):
    from contextlib import nullcontext

    from quietphone.backends.frame_poll import FramePoll

    path = tmp_path / "synthetic.png"
    path.write_bytes(b"generated")
    ticks = iter([1.0, 1.02, 1.07])
    poll = FramePoll()
    monkeypatch.setitem(sys.modules, "objc", SimpleNamespace(autorelease_pool=nullcontext))
    monkeypatch.setattr(live_mac, "process_private_capture", lambda writer, read: read(path))

    def read(source, window, command, state, *, reader, doubled):
        assert doubled is False
        assert reader is not None
        assert (source, window, command, state) == (b"generated", W, "wait", poll)
        return []

    monkeypatch.setattr(live_mac, "_read_capture", read)
    clock = SimpleNamespace(monotonic=lambda: next(ticks), sleep=lambda _: None)
    monkeypatch.setattr(live_mac, "time", clock)
    services = live_mac._live_services()
    assert services.recognize_frame(W, "wait", poll) == []
    assert poll.timing() == {"timing_ms": {"capture": 20, "recognition": 50}}


def test_window_helper_cannot_inherit_stream_requests(monkeypatch):
    import subprocess

    calls = []

    def run(argv, **kwargs):
        assert kwargs["stdin"] == subprocess.DEVNULL
        calls.append(argv)
        if "start" in argv:
            body = '{"ok":true,"data":{"session_id":"test"}}'
        elif "snapshot" in argv:
            body = (
                '{"ok":true,"data":{"app":"iPhone Mirroring","window":{"id":"w-9"},"ref_count":0}}'
            )
        else:
            body = "{}"
        return SimpleNamespace(returncode=0, stdout=body)

    def popen(argv, **kwargs):
        result = run(argv, **kwargs)
        return SimpleNamespace(
            returncode=result.returncode, stdout=None, communicate=lambda timeout: (result.stdout.encode(), None)
        )

    monkeypatch.setattr(live_mac.subprocess, "Popen", popen)
    monkeypatch.setattr(live_mac.shutil, "which", lambda _: "/fake/helper")
    monkeypatch.setattr(live_mac.subprocess, "run", run)
    services = live_mac._live_services()
    assert services.confirm_window(W) == "confirmed"
    services.end_observation()
    assert len(calls) == 3
