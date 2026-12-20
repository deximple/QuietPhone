"""Read-only protocol tests. The only phone here is a synthetic one."""

import io
import json
import os
from dataclasses import replace

import pytest
from tests.unit.test_operating_path import MIRROR_WID, World, tok

from quietphone import cli, line_stream, observe
from quietphone.backends.locking import FileLock
from quietphone.models import Permissions

FIND = b'{"find":["Settings","About"]}'
VERIFY = b'{"verify":"Done"}'


def run(world, rows, mode="parallel"):
    out = io.StringIO()
    code = observe.serve(world.platform, rows, out, mode=mode)
    return [json.loads(row) for row in out.getvalue().splitlines()], code


def test_responses_are_flushed_before_next_request_and_release_the_lock(tmp_path):
    w = World(tmp_path)
    calls = []
    w.platform._services.end_observation = lambda: calls.append("close")
    lock = FileLock(w.lock.path)
    out = io.StringIO()

    def requests():
        yield FIND
        assert json.loads(out.getvalue())["data"]["counts"] == [1, 0]
        assert lock.try_lock()
        lock.release_lock()
        assert not calls
        w.screen = [tok("Done"), tok("Unrelated private text")]
        yield VERIFY
        yield b'{"wait":"Done","timeout":2}'
        yield b'{"any":["Done","Ready"]}'
        w.screen = [tok("Done"), tok("Ready")]
        yield b'{"all":["Ready","Done"]}'

    assert observe.serve(w.platform, requests(), out) == 0
    rows = [json.loads(line) for line in out.getvalue().splitlines()]
    assert [r["command"] for r in rows] == ["find", "verify", "wait", "wait", "wait"]
    assert rows[-1]["data"]["matched"] == ["Ready", "Done"]
    assert all(r["ok"] and r["delivery"] == "not_attempted" for r in rows)
    assert "Unrelated" not in out.getvalue()
    assert w.reads.count("confirm") == w.reads.count("ocr_start") == 5
    assert calls == ["close"] and not w.sent


@pytest.mark.parametrize(
    "bad",
    [
        b'{"tap":"secret"}',
        b'{"session":"confirm"}',
        b'{"chat":{"text":"secret"}}',
        b'{"find":["secret"],"mode":"parallel"}',
        b'{"verify":"secret","timeout":1}',
        b'{"wait":"secret","timeout":false}',
        b'{"wait":"secret","timeout":NaN}',
        b'{"wait":"secret","timeout":1e300}',
        b'{"find":["secret"],"find":["other"]}',
        b'{"verify":"secret\\u0000"}',
        b'{"verify":"secret\\ud800"}',
        b'{"any":["secret"]}',
        b'{"all":["secret","SECRET"]}',
        b'{"find":[]}',
        b'{"find":[7]}',
        b'{"find":"secret"}',
        b'{"find":["aa"],"verify":"bb"}',
        b'{"any":"secret"}',
        b'{"all":[]}',
        b"[]",
        b"null",
        b"",
        b"\xff",
        b'{"wait":"a"}',
        b"[" * 1500,
        b"x" * 4097,
        json.dumps({"find": [str(i + 10) for i in range(21)]}).encode(),
    ],
)
def test_invalid_or_active_request_stops_before_capture(tmp_path, bad):
    w = World(tmp_path)
    rows, code = run(w, [bad, FIND])
    assert code == 2 and len(rows) == 1 and rows[0]["code"] == "USAGE"
    assert "secret" not in str(rows) and not w.sent and not w.reads


@pytest.mark.parametrize(
    ("change", "error"),
    [
        (
            lambda w: setattr(w, "windows", [replace(w.window, pid=830)]),
            "DEVICE_IDENTITY_UNVERIFIED",
        ),
        (lambda w: setattr(w, "windows", [replace(w.window, x=4)]), "DEVICE_IDENTITY_UNVERIFIED"),
        (lambda w: setattr(w, "hit", MIRROR_WID), "HUMAN_ACTIVE"),
        (lambda w: setattr(w, "hit", None), "ACTIVITY_UNKNOWN"),
        (lambda w: setattr(w, "visible", False), "ACTIVITY_UNKNOWN"),
        (lambda w: setattr(w, "confirm", lambda _: "unavailable"), "DEVICE_IDENTITY_UNVERIFIED"),
        (
            lambda w: setattr(w, "confirm", lambda _: "snapshot_failed"),
            "DEVICE_IDENTITY_UNVERIFIED",
        ),
        (
            lambda w: setattr(
                w.platform._services, "permissions", lambda: Permissions(True, False, True)
            ),
            "PERMISSION_REQUIRED",
        ),
        (lambda w: setattr(w, "windows", []), "MIRROR_NOT_RUNNING"),
    ],
)
def test_changed_conditions_veto_next_request_before_capture(tmp_path, change, error):
    w = World(tmp_path)

    def requests():
        yield FIND
        change(w)
        yield FIND
        pytest.fail("A refused read must stop the stream")

    rows, code = run(w, requests())
    assert code and rows[0]["ok"] and rows[1]["code"] == error
    assert w.reads.count("ocr_start") == 1 and not w.sent


def test_sensitive_ambiguous_or_missing_result_stops_the_stream(tmp_path):
    for screen, wanted in [
        ([tok("Passcode")], "SENSITIVE_SCREEN"),
        ([tok("Done"), tok("Done", conf=0.1)], "TARGET_AMBIGUOUS"),
        ([tok("Not Done")], "TARGET_NOT_FOUND"),
    ]:
        w = World(tmp_path)
        w.screen = screen
        rows, code = run(w, [VERIFY, FIND])
        assert code and len(rows) == 1 and rows[0]["code"] == wanted
        assert w.reads.count("ocr_start") == 1 and not w.sent


def test_strict_cannot_be_changed_by_a_request(tmp_path):
    w = World(tmp_path)
    w.idle = 0
    rows, code = run(w, [FIND], mode="strict")
    assert code and rows[0]["code"] == "HUMAN_ACTIVE" and "ocr_start" not in w.reads
    rows, code = run(w, [FIND])
    assert code == 0 and rows[0]["focus"]["human_activity_observed"]


def test_lock_is_owned_only_during_each_observation(tmp_path):
    w = World(tmp_path)
    competitor = FileLock(w.lock.path)
    w.hooks["ocr_start"] = lambda w: pytest.fail("lost lock") if competitor.try_lock() else None

    def requests():
        yield FIND
        assert competitor.try_lock()
        yield FIND

    try:
        rows, code = run(w, requests())
        assert code and rows[1]["code"] == "DEVICE_BUSY" and w.reads.count("ocr_start") == 1
    finally:
        competitor.release_lock()


def test_stream_protocol_no_capture_until_a_complete_valid_message(tmp_path, monkeypatch, capsys):
    w = World(tmp_path)
    read, write = os.pipe()
    with os.fdopen(read, "rb") as pipe:
        os.write(write, FIND + b"\n" + FIND + b"\n")
        os.close(write)
        monkeypatch.setattr("sys.stdin", pipe)
        assert cli.main(["observe", "--json"], platform=w.platform) == 0
    rows = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert len(rows) == 2 and all(row["ok"] for row in rows)
    assert not w.sent


def test_one_helper_start_and_end_but_a_new_snapshot_for_each_request(tmp_path):
    from quietphone.backends.agent_desktop import Observer

    w = World(tmp_path)
    calls = []

    def helper(args, env):
        assert "AGENT_DESKTOP_HEADED" not in env
        if "start" in args:
            calls.append("start")
            return 0, '{"ok":true,"data":{"session_id":"a"}}'
        if "end" in args:
            calls.append("end")
            return 0, ""
        assert "snapshot" in args and "--interactive-only" in args
        calls.append("snapshot")
        return 0, json.dumps(
            {
                "ok": True,
                "data": {
                    "app": "iPhone Mirroring",
                    "window": {"id": f"w-{MIRROR_WID}"},
                    "ref_count": int(calls.count("snapshot") == 3),
                },
            }
        )

    observer = Observer("agent-desktop", helper, {"AGENT_DESKTOP_HEADED": "1"})
    w.confirm = lambda window: observer.check(window.window_id)
    w.platform._services.end_observation = observer.close
    rows, code = run(w, [FIND] * 4)
    assert code and len(rows) == 3
    assert rows[-1]["data"]["window_check"] == "interactive_controls"
    assert calls == ["start", "snapshot", "snapshot", "snapshot", "end"]
    assert w.reads.count("ocr_start") == 2 and not w.sent


@pytest.mark.parametrize("at", ["before", "during", "missing"])
def test_same_pid_and_window_number_do_not_survive_mirror_restart(tmp_path, at):
    w = World(tmp_path)
    w.platform._services.process_epoch = lambda: w.epoch

    def requests():
        yield FIND
        if at == "before":
            w.epoch += 1
        elif at == "during":
            w.hooks["confirm"] = lambda world: setattr(world, "epoch", 9)
        else:
            w.epoch = 0
        yield FIND

    rows, code = run(w, requests())
    assert code
    if at == "during":
        assert rows[-1]["code"] == "TARGET_CHANGED"
    else:
        assert rows[-1]["data"]["window_check"] == "window_mismatch"
    assert w.reads.count("ocr_start") == 1


def test_helper_optional_for_observation_but_cannot_disappear_after_confirmation(tmp_path):
    w = World(tmp_path)
    checks = iter(["unavailable", "unavailable", "confirmed", "unavailable"])
    w.confirm = lambda _: next(checks)
    rows, code = run(w, [FIND] * 4)
    assert code and [r["ok"] for r in rows] == [True, True, True, False]
    assert w.reads.count("ocr_start") == 3


def test_reader_sessions_end_on_broken_output_or_interruption(tmp_path):
    class Broken(io.StringIO):
        def flush(self):
            raise BrokenPipeError

    w = World(tmp_path)
    ends = []
    w.platform._services.end_observation = lambda: ends.append("closed")
    with pytest.raises(BrokenPipeError):
        observe.serve(w.platform, [FIND, FIND], Broken())

    def stop():
        yield FIND
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        run(w, stop())
    assert ends == ["closed", "closed"]
    assert w.reads.count("ocr_start") == 2
    assert w.lock.try_lock()
    w.lock.release_lock()


def test_limit_never_dispatches_a_33rd_request(tmp_path):
    w = World(tmp_path)
    rows, code = run(w, [FIND] * 33)
    assert code == 2 and rows[-1]["code"] == "USAGE"
    assert len(rows) == 33 and w.reads.count("ocr_start") == 32 and not w.sent


@pytest.mark.parametrize("packet", [b"x" * 4097, b'{"find":[', b""])
def test_incomplete_or_oversized_lines_cannot_hold_the_reader_open(monkeypatch, tmp_path, packet):
    w = World(tmp_path)
    calls = []

    def ready(fds, *_):
        calls.append(True)
        return (fds if len(calls) == 1 and packet else [], [], [])

    monkeypatch.setattr(line_stream.select, "select", ready)
    monkeypatch.setattr(line_stream.os, "read", lambda *a: packet)
    rows, code = run(w, line_stream.lines(100))
    if packet:
        assert code == 2 and len(rows) == 1
    else:
        assert code == 0 and not rows
    assert not w.reads and not w.sent


def test_fragmented_utf8_and_multiple_lines_in_one_packet(monkeypatch):
    raw = '{"find":["설정"]}'.encode()
    packets = iter([raw[:11], raw[11:] + b"\n" + VERIFY + b"\n" + FIND, b""])
    monkeypatch.setattr(line_stream.select, "select", lambda fds, *_: (fds, [], []))
    monkeypatch.setattr(line_stream.os, "read", lambda *a: next(packets))
    assert list(line_stream.lines(100)) == [raw, VERIFY, FIND]


def test_same_window_restarted_during_ocr_discards_private_result(tmp_path):
    w = World(tmp_path)
    w.platform._services.process_epoch = lambda: w.epoch
    w.hooks["ocr_end"] = lambda world: setattr(world, "epoch", 19)
    reports, code = run(w, [FIND, FIND])
    assert code and reports[0]["code"] == "TARGET_CHANGED"
    assert "Settings" not in str(reports) and len(reports) == 1


def test_stream_notifies_unresolved_detail_without_exposing_other_labels(tmp_path):
    w = World(tmp_path)
    w.screen = [replace(tok("Settings"), detail_only=True), tok("Private text")]
    rows, code = run(w, [FIND, FIND])
    assert not code and "Private" not in str(rows)
    for n, row in enumerate(rows, 1):
        hit = row["data"]["matches"][0]
        assert hit["detail_only"] and hit["target"] == "unresolved"
        assert row["data"]["observation"]["index"] == n
        assert row["data"]["observation"]["elapsed_ms"] >= 0


@pytest.mark.parametrize("space", ["\u00a0", "\u202f", "\u3000"])
def test_unicode_spaces_from_a_first_result_round_trip_in_the_next_request(tmp_path, space):
    w = World(tmp_path)
    label = "일반" + space + "설정"
    w.screen = [tok(label)]

    def requests():
        yield json.dumps({"find": ["일반 설정"]}).encode()
        yield json.dumps({"verify": label}).encode()
        yield json.dumps({"all": ["일반 설정", label]}).encode()

    rows, code = run(w, requests())
    assert rows[0]["data"]["matches"][0]["text"] == label
    assert rows[1]["ok"] and rows[1]["effect"] == "verified"
    assert code == 2 and rows[2]["code"] == "USAGE" and w.reads.count("ocr_start") == 2


@pytest.mark.parametrize("separator", ["\n", "\t", "\u2028", "\u2029", "\u2066", "\u200b"])
def test_controls_and_line_separators_stay_refused(tmp_path, separator):
    w = World(tmp_path)
    rows, code = run(w, [json.dumps({"verify": "first" + separator + "second"}).encode()])
    assert code == 2 and rows[0]["code"] == "USAGE" and not w.reads
