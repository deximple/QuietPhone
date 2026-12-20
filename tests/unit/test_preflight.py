"""A preflight can explain a blocked session without reading the phone or approving it."""

import json

import pytest
from tests.support import FakePlatform, arm

from quietphone import __version__, cli
from quietphone.backends.agent_desktop import confirm


def invoke(capsys, phone, *argv):
    code = cli.main([*argv, "--json"], platform=phone)
    return code, json.loads(capsys.readouterr().out)


def test_preflight_requires_real_session_and_is_passive(capsys):
    phone = FakePlatform()
    code, result = invoke(capsys, phone, "status", "--check")
    assert (code, result["code"]) == (3, "DEVICE_IDENTITY_UNVERIFIED")
    assert result["data"]["window_id"] == 7
    assert result["data"]["window_check"] == "confirmed"
    assert result["data"]["session_reason"] == "missing"
    assert result["data"]["input_ready"] and not result["data"]["tap_ready"]
    assert phone.session_target() is None
    arm(phone)
    phone.idle = 0
    code, result = invoke(capsys, phone, "status", "--check")
    assert code == 0
    assert result["data"]["tap_ready"] and result["data"]["device_model"] == "unverified"
    assert result["data"]["device_identity"] == "session_confirmed"
    assert result["data"]["window_check"] == "confirmed"
    assert result["focus"]["human_activity_observed"]
    code, strict = invoke(capsys, phone, "status", "--check", "--mode", "strict")
    assert code == 3 and strict["code"] == "HUMAN_ACTIVE"
    assert not strict["data"]["tap_ready"]
    assert phone.recognize_calls == 0 and phone.submitted == []


@pytest.mark.parametrize(
    "reason",
    [
        "interactive_controls",
        "app_mismatch",
        "window_mismatch",
        "invalid_response",
        "private content",
    ],
)
def test_rejection_keeps_reason_codes_only(capsys, reason):
    phone = arm(FakePlatform())
    phone.confirmation = reason
    for command in (["status", "--check"], ["find", "Settings"], ["tap", "--text", "Settings"]):
        code, result = invoke(capsys, phone, *command)
        assert code == 3 and result["code"] == "DEVICE_IDENTITY_UNVERIFIED"
        assert result["data"]["window_check"] == (
            "rejected" if reason == "private content" else reason
        )
        assert "private content" not in str(result)
    assert phone.recognize_calls == 0 and phone.submitted == []


@pytest.mark.parametrize(
    ("fields", "reason"),
    [
        ({"ref_count": 1}, "interactive_controls"),
        ({"ref_count": -1}, "invalid_response"),
        ({"ref_count": False}, "invalid_response"),
        ({"app": "Other"}, "app_mismatch"),
        ({"window": {"id": "w-55"}}, "window_mismatch"),
    ],
)
def test_helper_identifies_a_refusal_without_echoing_the_snapshot(fields, reason):
    calls = []

    def run(args, env):
        calls.append(args)
        if "start" in args:
            return 0, '{"ok":true, "data":{"session_id":"s1"}}'
        if "snapshot" in args:
            data = {"app": "iPhone 미러링", "window": {"id": "w-7"}, "ref_count": 0, **fields}
            return 0, json.dumps({"ok": True, "data": data})
        return 0, ""

    assert confirm("agent-desktop", 7, run, {}) == reason
    assert len(calls) == 3 and "end" in calls[-1]


def test_pin_approval_to_the_window_the_user_saw(capsys):
    phone = FakePlatform()
    code, result = invoke(capsys, phone, "session", "confirm", "--window-id", "8")
    assert code == 3 and result["code"] == "TARGET_CHANGED"
    assert phone.session_target() is None
    assert invoke(capsys, phone, "session", "confirm", "--window-id", "7")[0] == 0
    assert phone.session_target() is not None
    assert invoke(capsys, phone, "session", "clear", "--window-id", "7")[0] == 2
    assert phone.session_target() is not None


def test_skill_is_available_offline_without_install(capsys, tmp_path):
    assert cli.main(["skill"]) == 0
    guide = capsys.readouterr().out
    assert f"quietphone-skill-marker: v{__version__}" in guide
    code, result = invoke(capsys, None, "skill")
    assert code == 0 and result["data"]["guide"] in guide
    assert invoke(capsys, None, "skill", "--apply", "--dest", str(tmp_path))[0] == 2
    assert list(tmp_path.iterdir()) == []


def test_human_output_shows_the_target_without_interpreting_control_sequences(capsys):
    from tests.support import token

    phone = arm(FakePlatform())
    phone.tokens = [token("Settings\x1b[0m"), token("Private hidden")]
    assert cli.main(["find", "Settings"], platform=phone) == 0
    shown = capsys.readouterr().out
    assert "Settings" in shown and "label" in shown
    assert "\x1b" not in shown and "Private hidden" not in shown
    assert cli.main(["status", "--check"], platform=phone) == 0
    status = capsys.readouterr().out
    assert "7" in status and "session_confirmed" in status


def test_human_receipt_shows_only_the_verified_caller_label(capsys):
    from tests.support import token

    phone = arm(FakePlatform())
    phone.recognize = lambda w: (
        [token("About"), token("Never show")] if phone.submitted else [token("Next")]
    )
    assert (
        cli.main(["tap", "--text", "Next", "--expect-any", "General", "About"], platform=phone) == 0
    )
    out = capsys.readouterr().out
    assert "submitted" in out and "verified" in out and "About" in out
    assert "Never show" not in out and "General" not in out


@pytest.mark.parametrize(
    "stage,answer,reason",
    [
        ("start", (1, "private output"), "start_failed"),
        ("start", (0, "private output"), "invalid_response"),
        ("start", (0, '{"ok":false,"data":{"session_id":"invalid"}}'), "invalid_response"),
        ("snapshot", (1, "private output"), "snapshot_failed"),
        ("snapshot", (0, "private output"), "invalid_response"),
        ("snapshot", (0, "[]"), "invalid_response"),
        ("snapshot", (0, '{"ok":false}'), "snapshot_failed"),
        ("snapshot", (0, '{"ok":true}'), "invalid_response"),
        ("snapshot", (0, '{"ok":true,"data":{"window":{}}}'), "invalid_response"),
    ],
)
def test_helper_failures_are_redacted_and_started_sessions_are_closed(stage, answer, reason):
    calls = []

    def run(args, env):
        calls.append(args)
        if stage in args:
            return answer
        if "start" in args:
            return 0, '{"ok":true, "data":{"session_id":"s1"}}'
        return 0, ""

    assert confirm("agent-desktop", 7, run, {}) == reason
    assert ("end" in calls[-1]) == (stage == "snapshot")


@pytest.mark.parametrize(
    "args",
    [
        ("tap", "--text", "Other", "--text", "Settings"),
        ("tap", "--text", "Settings", "--target", "home-icon", "--target", "auto"),
        ("tap", "--text", "Settings", "--mode", "strict", "--mode", "parallel"),
        ("tap", "--te", "Settings"),
        ("session", "confirm", "--window-id", "88", "--window-id", "7"),
    ],
)
def test_colliding_or_abbreviated_options_cannot_change_the_intended_target(capsys, args):
    from tests.support import token

    phone = arm(FakePlatform())
    phone.tokens = [token("Settings")]
    old = phone.session_target()
    code, result = invoke(capsys, phone, *args)
    assert code == 2 and result["code"] == "USAGE"
    assert phone.session_target() == old and not phone.submitted and not phone.recognize_calls


def test_one_command_reuses_only_the_helper_session_and_never_the_snapshot():
    from quietphone.backends.agent_desktop import Observer

    calls = []

    def run(args, env):
        assert "AGENT_DESKTOP_HEADED" not in env
        calls.append(args)
        if "start" in args:
            return 0, '{"ok":true,"data":{"session_id":"run"}}'
        if "snapshot" in args:
            count = int(len(calls) > 2)
            return 0, json.dumps(
                {
                    "ok": True,
                    "data": {
                        "app": "iPhone Mirroring",
                        "window": {"id": "w-7"},
                        "ref_count": count,
                    },
                }
            )
        return 0, ""

    observer = Observer("agent-desktop", run, {"AGENT_DESKTOP_HEADED": "1"})
    assert observer.check(7) == "confirmed"
    assert observer.check(7) == "interactive_controls"
    assert observer.check(8) == "window_mismatch"
    observer.close()
    observer.close()
    assert len(calls) == 4 and "end" in calls[-1]
    assert sum("snapshot" in args for args in calls) == 2


def test_pinned_reapproval_preserves_other_sessions_and_requires_explicit_confirm(capsys):
    from dataclasses import replace

    phone = arm(FakePlatform())
    first = phone.windows[0]
    phone.windows = [replace(first, x=99, width=240)]
    _, status = invoke(capsys, phone, "session", "status")
    assert status["data"]["window_identity"] == "unique"
    assert status["data"]["window_id"] == 7 and status["data"]["can_confirm"]
    assert not status["data"]["valid"] and status["data"]["reason"] == "window_changed"
    assert phone.session_target()[2] == first.x
    assert invoke(capsys, phone, "session", "confirm", "--window-id", "7")[0] == 0
    assert phone.session_target()[2:5] == (99, first.y, 240)
    for other in (replace(first, window_id=8), replace(first, pid=99)):
        phone.accept_target(other)
        before = phone.session_target()
        _, status = invoke(capsys, phone, "session", "status")
        assert not status["data"]["can_confirm"]
        code, failure = invoke(capsys, phone, "session", "confirm", "--window-id", "7")
        assert code and failure["code"] == "DEVICE_BUSY"
        assert phone.session_target() == before
    assert not phone.submitted and not phone.recognize_calls
