"""A fresh file for every poll, even if full OCR can be skipped."""

from dataclasses import replace

import pytest
from tests.unit.test_operating_path import World, tok

from quietphone.backends.frame_poll import FramePoll
from quietphone.models import Window
from quietphone.room_map import RoomPanel

WINDOW = Window(123, 456, "iPhone", 0, 0, 400, 866)


def test_matching_content_is_scoped_to_window_reader_and_one_poll(tmp_path):
    a = tmp_path / "one.png"
    b = tmp_path / "two.png"
    a.write_bytes(b"frame")
    b.write_bytes(b"frame")
    calls = []

    def read():
        calls.append(True)
        return [tok("Settings")]

    poll = FramePoll()
    poll.read(a, WINDOW, "wait", read)
    a.unlink()
    assert poll.read(b, WINDOW, "wait", read) == [tok("Settings")]
    assert len(calls) == 1
    for other in (
        replace(WINDOW, pid=10),
        replace(WINDOW, window_id=9),
        replace(WINDOW, height=865),
        WINDOW,
    ):
        poll.read(b, other, "wait", read)
    poll.read(b, WINDOW, "chat", read)
    b.write_bytes(b"Frame")
    poll.read(b, WINDOW, "chat", read)
    poll.clear()
    poll.read(b, WINDOW, "chat", read)
    FramePoll().read(b, WINDOW, "chat", read)
    assert len(calls) == 9


def test_never_store_empty_failed_or_outdated_reads(tmp_path):
    path = tmp_path / "file"
    poll = FramePoll()
    path.write_bytes(b"one")
    poll.read(path, WINDOW, "wait", lambda: [tok("Hello")])
    path.write_bytes(b"two")
    with pytest.raises(RuntimeError):
        poll.read(path, WINDOW, "wait", lambda: (_ for _ in ()).throw(RuntimeError()))
    path.write_bytes(b"one")
    assert not poll.read(path, WINDOW, "wait", list)
    assert poll.read(path, WINDOW, "wait", lambda: [tok("Updated")]) == [tok("Updated")]
    path.unlink()
    with pytest.raises(FileNotFoundError):
        poll.read(path, WINDOW, "wait", list)
    path.write_bytes(b"one")
    assert not poll.read(path, WINDOW, "wait", list)


def test_mutating_a_result_cannot_change_the_next_poll(tmp_path):
    path = tmp_path / "file"
    path.write_bytes(b"one")
    poll = FramePoll()

    def read():
        return RoomPanel([tok("Icon")], {"badges": [(10, 20)]})

    for _ in range(3):
        panel = poll.read(path, WINDOW, "wait", read)
        assert isinstance(panel, RoomPanel)
        assert panel.evidence["badges"] == [(10, 20)] and panel == [tok("Icon")]
        panel.evidence["badges"].clear()
        panel.clear()


def scripted_poll(world, tmp_path, frames, on_capture=None):
    calls = []
    captures = []

    def observe(window, command, poll):
        if poll is None:
            return world.platform.recognize(window)
        i = len(captures)
        label = frames[i]
        path = tmp_path / f"fresh-{i}.png"
        path.write_bytes(label.encode())
        captures.append(label)
        if on_capture:
            on_capture(i)

        def read():
            calls.append(label)
            return [tok(label)]

        return poll.read(path, window, command, read)

    world.platform._services.recognize_frame = observe
    return captures, calls


def test_wait_rechecks_host_for_unchanged_files_and_reads_a_change(tmp_path):
    world = World(tmp_path)
    captures, calls = scripted_poll(world, tmp_path, ["Old", "Old", "New"])
    result, _ = world.run("wait", "--text", "New", "--timeout", "2")
    assert result["ok"] and captures == ["Old", "Old", "New"] and calls == ["Old", "New"]
    assert world.reads.count("confirm") == 3 and not world.sent


def test_same_file_does_not_hide_a_focus_change_or_a_sensitive_new_frame(tmp_path):
    for conflict in (False, True):
        world = World(tmp_path)

        def before(i):
            if i == 1 and conflict:
                world.hit = world.window.window_id

        captures, calls = scripted_poll(world, tmp_path, ["Old", "Old", "Passcode"], before)
        result, _ = world.run("wait", "--text", "New", "--timeout", "2")
        assert not result["ok"] and not world.sent and "Passcode" not in str(result)
        if conflict:
            assert result["focus"]["conflict_detected"] and len(captures) == 2
        else:
            assert result["code"] == "SENSITIVE_SCREEN" and calls == ["Old", "Passcode"]


def test_no_prepress_or_confirmation_uses_a_previous_reading(tmp_path):
    world = World(tmp_path).armed()
    captures, calls = scripted_poll(world, tmp_path, ["Waiting", "Waiting", "Done", "Done"])
    result, _ = world.run("tap", "--text", "Settings", "--expect", "Done")
    assert world.reads.count("ocr_start") == 2
    assert world.kinds == [1, 2] and result["effect"] == "verified"
    assert captures == ["Waiting", "Waiting", "Done", "Done"]
    assert calls == ["Waiting", "Done", "Done"]
    assert result["data"]["verification"]["ocr_reused"] == 1


def test_wait_reports_reuse_on_timeout_without_text_or_digest(tmp_path):
    world = World(tmp_path)
    captures, calls = scripted_poll(world, tmp_path, ["Private"] * 7)
    result, _ = world.run("wait", "--text", "New", "--timeout", "1")
    assert result["code"] == "TARGET_NOT_FOUND" and not result["retry_safe"]
    assert result["data"]["readings"] == len(captures)
    assert result["data"]["ocr_reused"] == len(captures) - 1 > 0
    assert calls == ["Private"] and "Private" not in str(result)
    assert set(result["data"]) == {"readings", "ocr_reused", "elapsed_ms"}


def test_wait_uses_start_to_start_pacing_without_an_extra_sleep(tmp_path):
    world = World(tmp_path)
    world.screen = [tok("Pending")]
    world.ocr_seconds = 0.4
    world.hooks[("ocr_start", 2)] = lambda w: setattr(w, "screen", [tok("Done")])
    start = world.now
    result, _ = world.run("wait", "--text", "Done", "--timeout", "1")
    assert result["ok"] and world.now - start == pytest.approx(0.8)
    assert result["data"]["readings"] == 2 and result["data"]["ocr_reused"] == 0


@pytest.mark.parametrize("command", ["search", "chat"])
def test_guided_actions_never_validate_two_candidates_with_one_ocr(tmp_path, command):
    from tests.unit import test_chat as contacts
    from tests.unit import test_search_path as messages

    world = World(tmp_path).armed()
    events = messages.Events(world)
    world.platform._services.open_search = lambda: events
    world.platform._services.hit_at = lambda x, y: world.window.window_id
    if command == "search":
        before, after = messages.empty(), messages.results(("회의 일정", 345))
        args = ("search", "--text", "회의")
    else:
        before, after = contacts.empty(), contacts.results(contacts.PERSON)
        args = ("chat", "--locate", "--to", contacts.PERSON)
    prefix = [(b"opened", before)] * 2 if command == "chat" else []
    scenes = iter(prefix + [(b"wait", before)] * 2 + [(b"changed", after)] * 2)
    calls = []

    def observe(window, kind, poll):
        assert kind == command
        if poll is None:
            calls.append("pre")
            return contacts.listing() if command == "chat" else before
        data, tokens = next(scenes)
        path = tmp_path / "synthetic"
        path.write_bytes(data)

        def read():
            calls.append(data)
            return tokens

        return poll.read(path, window, kind, read)

    world.platform._services.recognize_frame = observe
    report, code = world.run(*args)
    assert code == 0 and report["effect"] == "verified", report
    assert len(events.keys) == 2 and world.kinds == ([1, 2] if command == "chat" else [])
    assert calls == ["pre", "pre"] + [data for data, _ in prefix] + [
        b"wait",
        b"changed",
        b"changed",
    ]
    assert report["data"]["steps"][-1]["ocr_reused"] == 1


@pytest.mark.parametrize("mode", ["parallel", "strict"])
@pytest.mark.parametrize("delay,expected_reads", [(0.5, 0), (0.2, 1)])
def test_wait_does_not_capture_after_a_late_window_check(tmp_path, mode, delay, expected_reads):
    world = World(tmp_path)
    world.ocr_seconds = 0.15
    deadline = world.now + 0.5

    def check(_window):
        world.now += delay
        if world.now >= deadline:
            world.screen = [tok("Done")]
        return "confirmed"

    world.confirm = check
    result, _ = world.run("wait", "--text", "Done", "--timeout", "0.5", "--mode", mode)
    assert result["code"] == "TARGET_NOT_FOUND" and not result["retry_safe"]
    assert world.reads.count("ocr_start") == result["data"]["readings"] == expected_reads
    assert result["data"]["elapsed_ms"] >= 500 and not world.sent


@pytest.mark.parametrize("mode", ["parallel", "strict"])
def test_wait_discards_a_match_returned_after_the_deadline(tmp_path, mode):
    world = World(tmp_path)
    world.ocr_seconds = 0.6
    world.screen = [tok("Done")]
    result, _ = world.run("wait", "--text", "Done", "--timeout", "0.5", "--mode", mode)
    assert result["code"] == "TARGET_NOT_FOUND" and result["effect"] == "unverified"
    assert result["data"] == {"readings": 1, "ocr_reused": 0, "elapsed_ms": 600}
    assert "Done" not in str(result) and not result["privacy"]["ocr_text_returned"]


def test_native_durations_accumulate_without_sharing_a_positive_result(tmp_path):
    world = World(tmp_path)
    frames = iter(["Pending", "Pending", "Done"])
    path = tmp_path / "file"

    def observe(window, command, poll):
        label = next(frames)
        path.write_bytes(label.encode())
        tokens = poll.read(path, window, command, lambda: [tok(label)])
        poll.record_io(0.015, 0.025)
        return tokens

    world.platform._services.recognize_frame = observe
    result, code = world.run("wait", "--any", "Done", "Ready", "--timeout", "1")
    assert code == 0 and result["data"]["ocr_reused"] == 1
    assert result["data"]["timing_ms"] == {"preflight": 0, "capture": 45, "recognition": 75}
    assert "Pending" not in str(result)
