"""No user phone, audio or provider calls. Exercise the real guarded posting path."""

import io
import json
import sys
from threading import Event

import pytest
from tests.unit.test_operating_path import MIRROR_WID, tok
from tests.unit.test_search_path import Events, home
from tests.unit.test_voice import voice_home

from quietphone import cli, live
from quietphone.agy import AgyStream

ARM = ("--execute", "--window-id", str(MIRROR_WID))
OPEN = (*ARM, "--allow-open", "설정")


def stream(phrases, *options, world=None, stop=None):
    args = cli.parser().parse_args(["live", *options])
    out = io.StringIO()

    def get_platform():
        assert world is not None, "Unexpected platform access"
        return world.platform

    code = live.serve(args, (p.encode() for p in phrases), out, get_platform, stop or Event())
    return code, [json.loads(s) for s in out.getvalue().splitlines()]


def test_resident_preview_and_cancel():
    code, replies = stream(
        ["콰이어트폰, 설정이랑 시계 찾아 줘!", "Open Clock.", "홈으로", "멈춰", "find Maps"]
    )
    assert not code
    assert [r["data"]["intent"] for r in replies] == ["find", "open", "home", "cancel"]
    assert replies[0]["data"]["labels"] == ["설정", "시계"]
    assert all(r["data"]["preview"] and not r["retry_safe"] for r in replies)


@pytest.mark.parametrize(
    "bad",
    [
        ("--execute",),
        ("--allow-home",),
        ("--window-id", "1"),
        ("--allow-open", "시계"),
        ("--model", "gemini-4-neon-low"),
        (*ARM, "--allow-home"),
    ],
)
def test_explicit_start_scope(bad):
    assert stream(["설정 열어"], *bad)[0]


def test_wrong_pin(tmp_path):
    w = voice_home(tmp_path)
    code, rows = stream(["시계 찾아"], "--execute", "--window-id", "782", world=w)
    assert code and not w.sent and "ocr_start" not in w.reads
    assert not rows[0]["retry_safe"]


def test_scope_fails_before_read():
    for phrase in ("설정 열어", "홈으로", "설정 열어 주지마", "open Photos", "send password 123"):
        code, rows = stream([phrase, "find Clock"], *ARM)
        assert code and len(rows) == 1 and "123" not in str(rows[0]["message"])
        assert not rows[0]["retry_safe"]


def test_one_worker_multiple_reads_and_one_checked_open(tmp_path):
    w = voice_home(tmp_path)
    w.on_tap = lambda w: setattr(w, "screen", [tok("Bluetooth", 120, 75)])
    w.events = Events(w)
    w.platform._services.open_search = lambda: w.events
    w.platform._services.hit_at = lambda x, y: MIRROR_WID
    w.events.on_keys = lambda w: setattr(w, "screen", home())
    code, rows = stream(
        ["시계 찾아", "설정 열어 줘", "홈으로", "그만"], *OPEN, "--allow-home", world=w
    )
    assert not code, rows[-1]
    assert len(rows) == 4 and rows[0]["data"]["verified"] == [True]
    assert all(row["effect"] == "verified" for row in rows[1:3])
    assert w.kinds == [1, 2] and len(w.events.keys) == 4
    assert not any(r["retry_safe"] for r in rows)
    assert "unrelated" not in str(rows)


def test_nonreceipt_never_repeats(tmp_path):
    w = voice_home(tmp_path)
    code, rows = stream(["설정 열어", "설정 열어"], *OPEN, world=w)
    assert code and w.kinds == [1, 2] and len(rows) == 1
    assert rows[0]["delivery"] == "submitted" and rows[0]["effect"] == "unverified"


def test_stop_during_read_blocks_input(tmp_path):
    w = voice_home(tmp_path)
    stop = Event()
    w.hooks["ocr_start"] = lambda w: stop.set()
    code, _ = stream(["설정 열어", "설정 열어"], *OPEN, world=w, stop=stop)
    assert code and not w.sent


def test_external_engine_cannot_choose_another_target(monkeypatch):
    seen = []

    def invoke(self, prompt):
        seen.append(("agy", self.model, prompt))
        return "open|시계"

    monkeypatch.setattr(AgyStream, "ask", invoke)
    args = ("--engine", "agy", "--model", "gemini-4-neon-low")
    assert stream(["멈춰"], *args)[0] == 0
    assert stream(["설정 열어. 비밀번호 994"], *args)[0]
    assert not seen
    assert stream(["설정 열어"], *args, *OPEN)[0]
    assert len(seen) == 1 and seen[0][:2] == ("agy", "gemini-4-neon-low")
    assert "994" not in str(seen)
    assert stream(["시계 열어"], *args)[0] == 0


def test_destination_check_only_after_matching_verified_open(tmp_path):
    assert stream(["블루투스 보여?"], *OPEN)[0]
    w = voice_home(tmp_path)
    w.on_tap = lambda w: setattr(w, "screen", [tok("Bluetooth", 120, 75), tok("일반", 160, 220)])
    code, rows = stream(
        ["아이폰에서 설정 좀 열어 줘", "일반 있어?", "블루투스 보여?", "알람 보여?"], *OPEN, world=w
    )
    assert code and len(rows) == 4 and w.kinds == [1, 2]
    assert rows[-1]["code"] == "UNSUPPORTED_ACTION"
    for r in rows[1:3]:
        assert r["ok"] and r["data"]["intent"] == "check" and r["effect"] == "verified"
        assert "matches" not in r["data"] and r["privacy"]["ocr_text_returned"] is False


def test_reusing_a_plan_still_checks_a_new_frame(monkeypatch, tmp_path):
    w = voice_home(tmp_path)

    def respond(self, prompt):
        assert "시계" in prompt
        self.tokens_per_second = 44.2
        return "find|시계"

    monkeypatch.setattr(AgyStream, "ask", respond)

    def phrases():
        yield "시계 찾아줘"
        w.store.clear()
        yield "시계 어디 있어?"
        yield "시계 찾아줘"

    code, rows = stream(phrases(), *ARM, "--engine", "agy", world=w)
    assert code and len(rows) == 2 and rows[0]["data"]["output_tokens_per_second"] == 44.2
    assert rows[1]["data"]["plan_reused"] and rows[1]["data"]["output_tokens_per_second"] is None
    assert rows[1]["code"] == "DEVICE_IDENTITY_UNVERIFIED"


def test_open_has_one_fresh_helper_check_and_two_fresh_target_frames(tmp_path):
    w = voice_home(tmp_path)
    w.on_tap = lambda w: setattr(w, "screen", [tok("Bluetooth")])
    code, rows = stream(["설정 열어 줘"], *OPEN, "--events", world=w)
    assert not code and rows[-1]["effect"] == "verified"
    assert w.reads.count("confirm") == 1 and w.reads.count("ocr_start") == 4
    assert w.kinds == [1, 2] and not rows[-1]["privacy"]["ocr_text_returned"]


def test_live_lost_home_grid_before_press(tmp_path):
    w = voice_home(tmp_path)

    def drop_others(w):
        if w.reads.count("ocr_start") == 2:
            w.screen = w.screen[:1]

    w.hooks["ocr_start"] = drop_others
    code, rows = stream(["설정 열어 줘"], *OPEN, world=w)
    assert code and rows[-1]["code"] == "TARGET_CHANGED"
    assert not w.sent


def test_live_wrong_window_or_no_helper_refuses_before_ocr(tmp_path):
    w = voice_home(tmp_path)
    w.confirm = lambda window: "interactive_controls"
    code, rows = stream(["설정 열어 줘"], *OPEN, world=w)
    assert code and not w.sent and "ocr_start" not in w.reads
    assert rows[-1]["data"]["window_check"] == "interactive_controls"


def test_targeted_agent_desktop_checks_are_still_fresh():
    from quietphone.backends.agent_desktop import Observer

    launched = []

    def run(args, env):
        launched.append(args)
        if args[1:3] == ["session", "start"]:
            return 0, '{"ok":true,"data":{"session_id":"unit"}}'
        if "snapshot" in args:
            n = sum("snapshot" in call for call in launched)
            data = {"app": "iPhone 미러링", "window": {"id": "w-15"}, "ref_count": n - 1}
            return 0, json.dumps({"ok": True, "data": data})
        return 0, ""

    observer = Observer("agent-desktop", run, {"AGENT_DESKTOP_TRACE": "bad"})
    assert observer.check(15, app="iPhone 미러링") == "confirmed"
    assert observer.check(15, app="iPhone 미러링") == "interactive_controls"
    assert observer.check(16, app="iPhone 미러링") == "window_mismatch"
    observer.close()
    snapshots = [args for args in launched if "snapshot" in args]
    assert len(snapshots) == 2 and len(launched) == 4
    for args in snapshots:
        assert args[args.index("--app") + 1] == "iPhone 미러링"
        assert args[args.index("--window-id") + 1] == "w-15"
        assert "--interactive-only" in args and "--skeleton" not in args


def test_live_exposes_helper_only_timing_without_snapshot(tmp_path):
    w = voice_home(tmp_path)
    code, rows = stream(["시계 찾아", "설정 찾아"], *ARM, world=w)
    assert not code
    assert w.reads.count("confirm") == 2
    for row in rows:
        assert row["data"]["window_checks"] == 1
        timing = row["data"]["voice_ms"]
        assert 0 <= timing["window_check"] <= timing["device"]
        assert not row["privacy"]["ocr_text_returned"]


def test_agent_desktop_filter_never_uses_an_untrusted_name():
    from quietphone.backends.agent_desktop import snapshot

    with pytest.raises(ValueError):
        snapshot("agent-desktop", "session", 15, app="not the mirror")


def test_check_inside_app_stops_on_lost_approval_without_reading(tmp_path):
    w = voice_home(tmp_path)
    w.on_tap = lambda w: setattr(w, "screen", [tok("Bluetooth")])

    def phrases():
        yield "설정 열어"
        w.store.clear()
        w.reads.clear()
        yield "블루투스 보여?"

    code, rows = stream(phrases(), *OPEN, world=w)
    assert code and rows[-1]["code"] == "DEVICE_IDENTITY_UNVERIFIED"
    assert "ocr_start" not in w.reads and "confirm" not in w.reads


def test_exec_pipe_rejects_queued_actions(monkeypatch, capsys, tmp_path):
    file = tmp_path / "commands"
    file.write_bytes("설정 열어\n홈으로\n".encode())
    monkeypatch.setattr(cli, "default_platform", lambda: pytest.fail("batch cannot open phone"))
    with file.open() as stdin:
        monkeypatch.setattr(sys, "stdin", stdin)
        assert cli.main(["live", *OPEN, "--allow-home"]) != 0
    assert json.loads(capsys.readouterr().out)["code"] == "USAGE"


@pytest.mark.parametrize(
    "owner,expected",
    [
        ("iPhone Mirroring", "iPhone Mirroring"),
        ("iPhone 미러링", "iPhone 미러링"),
        ("Notes", None),
        (None, None),
    ],
)
def test_helper_filter_uses_only_known_process_owners(owner, expected):
    from quietphone.backends.windows import window_from_record

    record = {
        "pid": 20,
        "window_id": 892,
        "title": "private title",
        "owner": owner,
        "bounds": {"x": 0, "y": 100, "width": 390, "height": 820},
    }
    parsed = window_from_record(record)
    assert parsed is not None and parsed.helper_app == expected


def test_readable_negative_preserves_home_anchor(tmp_path):
    w = voice_home(tmp_path)
    w.on_tap = lambda w: setattr(w, "screen", [tok("Wi-Fi")])
    w.events = Events(w)
    w.platform._services.open_search = lambda: w.events
    w.platform._services.hit_at = lambda x, y: MIRROR_WID
    w.events.on_keys = lambda w: setattr(w, "screen", home())
    code, rows = stream(
        ["설정 열어", "블루투스 보여?", "홈 화면"], *OPEN, "--allow-home", world=w
    )
    assert not code and len(rows) == 3
    negative = rows[1]
    assert negative["ok"] and not negative["code"] and not negative["retry_safe"]
    assert negative["effect"] == "contradicted" and negative["delivery"] == "not_attempted"
    assert not negative["privacy"]["ocr_text_returned"] and "matches" not in negative["data"]
    assert rows[2]["effect"] == "verified" and len(w.events.keys) == 4


@pytest.mark.parametrize(
    "screen,expected",
    [
        ([], "EFFECT_UNVERIFIED"),
        ([tok("Bluetooth", conf=0.1)], "EFFECT_UNVERIFIED"),
        ([tok("Bluetooth"), tok("Bluetooth", y=590)], "TARGET_AMBIGUOUS"),
    ],
)
def test_unreliable_check_ends_before_home(tmp_path, screen, expected):
    w = voice_home(tmp_path)
    w.on_tap = lambda w: setattr(w, "screen", [tok("Wi-Fi")])

    def phrases():
        yield "설정 열어"
        w.screen = screen
        yield "블루투스 보여?"
        yield "홈 화면"

    code, rows = stream(phrases(), *OPEN, "--allow-home", world=w)
    assert code and len(rows) == 2 and rows[1]["code"] == expected
    assert not rows[1]["privacy"]["ocr_text_returned"] and "matches" not in rows[1]["data"]
    assert w.kinds == [1, 2]


def test_observation_requires_accessibility_when_helper_installed():
    from tests.support import FakePlatform

    from quietphone.hostfacts import collect

    readers = FakePlatform().doctor_readers()
    readers.update(accessibility=lambda: False, post_event=lambda: False)
    report = collect(readers)
    assert not report["observation_ready"] and not report["input_ready"]
    assert not report["dependencies"]["required_for_observation"]["accessibility"]
    readers["agent_desktop"] = lambda: False
    assert collect(readers)["observation_ready"] and not collect(readers)["input_ready"]
    readers.update(accessibility=lambda: True, agent_desktop=lambda: True)
    assert collect(readers)["observation_ready"] and not collect(readers)["input_ready"]
