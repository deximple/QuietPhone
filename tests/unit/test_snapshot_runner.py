"""No live helper. The observer owns only its in-flight snapshot."""

import subprocess
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from types import SimpleNamespace

import pytest

from quietphone.backends.agent_desktop import Observer
from quietphone.backends.snapshot_runner import SnapshotRunner

SNAPSHOT = '{"ok":true,"data":{"app":"iPhone Mirroring","window":{"id":"w-9"},"ref_count":0}}'


class Child:
    def __init__(self):
        self.active, self.done = Event(), Event()
        self.output = SNAPSHOT.encode()
        self.kills = self.waits = 0
        self.stdout = self.returncode = None

    def communicate(self, timeout):
        assert timeout == 8
        self.active.set()
        if not self.done.wait(timeout=2):
            raise subprocess.TimeoutExpired("fixture", 8)
        self.returncode = 0
        return self.output, None

    def kill(self):
        self.kills += 1
        self.done.set()

    def wait(self):
        self.waits += 1
        self.returncode = -9


@pytest.fixture
def helper(monkeypatch):
    from quietphone.backends import live_mac

    calls, children = [], []

    def popen(argv, **kwargs):
        assert argv[3] == "snapshot" and not kwargs.get("text")
        assert argv[4:] == ["--window-id", "w-9", "--interactive-only", "--compact"]
        assert kwargs["stdin"] == kwargs["stderr"] == subprocess.DEVNULL
        assert kwargs["stdout"] == subprocess.PIPE and "AGENT_DESKTOP_TRACE" not in kwargs["env"]
        calls.append("snapshot")
        return children.pop()

    def run(argv, **kwargs):
        assert argv[1] == "session" and kwargs["stdin"] == subprocess.DEVNULL
        assert "AGENT_DESKTOP_TRACE" not in kwargs["env"]
        calls.append(argv[2])
        return SimpleNamespace(returncode=0, stdout='{"ok":true,"data":{"session_id":"ours"}}')

    monkeypatch.setenv("AGENT_DESKTOP_TRACE", "blocked")
    monkeypatch.setattr(live_mac.shutil, "which", lambda _: "/fixture")
    monkeypatch.setattr(subprocess, "Popen", popen)
    monkeypatch.setattr(subprocess, "run", run)
    return live_mac._live_services(), calls, children


def test_interrupt_kills_only_our_current_snapshot_and_rejects_even_valid_output(helper):
    services, calls, children = helper
    window = SimpleNamespace(window_id=9)
    slow = Child()
    children.append(slow)
    with ThreadPoolExecutor(max_workers=1) as pool:
        work = pool.submit(services.confirm_window, window)
        assert slow.active.wait(1)
        services.interrupt_confirmation()
        services.interrupt_confirmation()
        assert work.result(timeout=1) == "snapshot_failed"
    assert slow.kills == 1 and calls == ["start", "snapshot"]
    services.end_observation()
    assert calls == ["start", "snapshot", "end"]
    quick = Child()
    quick.done.set()
    children.append(quick)
    assert services.confirm_window(window) == "confirmed"
    services.interrupt_confirmation()
    services.end_observation()
    assert quick.kills == 0 and calls == ["start", "snapshot", "end"] * 2


def test_cancel_before_start_and_during_start_never_launches_snapshot(helper, monkeypatch):
    services, calls, _ = helper
    window = SimpleNamespace(window_id=9)
    services.interrupt_confirmation()
    assert services.confirm_window(window) != "confirmed"
    services.end_observation()
    assert not calls
    run = subprocess.run

    def cancel_at_start(argv, **kwargs):
        result = run(argv, **kwargs)
        if argv[2] == "start":
            services.interrupt_confirmation()
        return result

    monkeypatch.setattr(subprocess, "run", cancel_at_start)
    assert services.confirm_window(window) == "snapshot_failed"
    services.end_observation()
    assert calls == ["start", "end"]


@pytest.mark.parametrize("failure", [subprocess.TimeoutExpired("fixture", 8), KeyboardInterrupt()])
def test_runner_reaps_before_propagating_and_only_closes_its_session(helper, failure):
    _, calls, children = helper
    child = Child()

    def stop(timeout):
        raise failure

    child.communicate = stop
    children.append(child)
    runner = SnapshotRunner()
    observer = Observer("/fixture", runner, {})
    with pytest.raises(type(failure)):
        observer.check(9)
    assert child.kills == child.waits == 1
    runner.cancel()
    observer.close()
    assert child.kills == 1 and calls == ["start", "snapshot", "end"]


def test_truncated_multibyte_snapshot_cannot_confirm_the_window(helper):
    services, calls, children = helper
    child = Child()
    child.done.set()
    child.output = b'{"app":"\xed\x95'
    children.append(child)
    assert services.confirm_window(SimpleNamespace(window_id=9)) == "snapshot_failed"
    services.end_observation()
    assert calls == ["start", "snapshot", "end"]
