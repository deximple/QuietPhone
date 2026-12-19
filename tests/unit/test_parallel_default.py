"""Shared defaults and command-long monitoring, without a live Mac."""

import json
from dataclasses import replace

import pytest
from tests.support import FakePlatform, arm, token

from quietphone.cli import main, parser
from quietphone.hardware_protocol import run_fixture_check
from quietphone.models import FocusSample
from quietphone.session import find_text, read_screen_tokens, tap_text, verify_text, wait_for_text

COMMANDS = [
    ["find", "설정"],
    ["verify", "--text", "설정"],
    ["wait", "--text", "설정"],
    ["tap", "--text", "설정"],
]


@pytest.fixture
def phone():
    platform = arm(FakePlatform())
    platform.tokens = [token("설정"), token("unrelated")]
    platform.idle = 0.1
    return platform


@pytest.mark.parametrize("args", COMMANDS)
def test_default_cli_reports_typing_with_a_stationary_pointer(phone, args, capsys):
    assert parser().parse_args(args).mode == "parallel"
    assert main([*args, "--json"], platform=phone) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["data"]["mode"] == "parallel"
    assert result["focus"]["human_activity_observed"] is True
    assert result["focus"]["conflict_detected"] is False
    assert result["focus"]["input_target_verified"] is (args[0] == "tap")
    assert "unrelated" not in json.dumps(result)
    assert len(phone.submitted) == int(args[0] == "tap")
    assert main([*args, "--mode", "strict", "--json"], platform=phone) == 3
    assert json.loads(capsys.readouterr().out)["code"] == "HUMAN_ACTIVE"
    assert len(phone.submitted) == int(args[0] == "tap")


@pytest.mark.parametrize("args", COMMANDS)
def test_no_implicit_fallback_when_the_hit_test_is_unavailable(phone, args, capsys):
    phone.idle = 100
    phone.hit_testing = False
    assert main([*args, "--json"], platform=phone) == 6
    assert json.loads(capsys.readouterr().out)["code"] == "ACTIVITY_UNKNOWN"
    assert not phone.submitted and not phone.recognize_calls


def test_unavailable_idle_timer_is_passive_but_unknown_focus_blocks(phone):
    def unavailable():
        raise OSError("host detail")

    phone.idle_seconds = unavailable
    for command in (find_text, verify_text, tap_text):
        assert command(phone, "설정")["ok"]
    assert read_screen_tokens(phone) == (phone.tokens, None)
    assert wait_for_text(phone, "설정", 1)["ok"]
    phone.sample_default = FocusSample(0, 9, 1, 1)
    assert tap_text(phone, "설정")["code"] == "ACTIVITY_UNKNOWN"
    assert len(phone.submitted) == 1


@pytest.mark.parametrize("stage", ["confirm_window", "recognize"])
def test_a_takeover_at_the_end_of_a_fast_read_discards_the_result(phone, stage):
    read = getattr(phone, stage)

    def takeover(window):
        data = read(window)
        phone.pointer_window = window.window_id
        return data

    setattr(phone, stage, takeover)
    result = find_text(phone, "설정")
    assert result["code"] == "HUMAN_ACTIVE"
    assert result["privacy"]["ocr_text_returned"] is False
    assert phone.recognize_calls == int(stage == "recognize")


def test_switching_apps_during_ocr_is_reported_across_the_entire_tap(phone):
    phone.idle = 10
    other = FocusSample(11, 11, 4, 4)

    def while_busy(work, tick):
        phone.sample_queue = [other, phone.sample_default]
        tick()
        tick()
        return work()

    phone.while_busy = while_busy
    result = tap_text(phone, "설정")
    assert result["ok"] and not result["retry_safe"]
    assert result["effect"] == "unverified"
    focus = result["focus"]
    assert focus["foreground_changed"] and not focus["foreground_preserved"]
    assert focus["pointer_changed"] and not focus["pointer_unchanged_at_samples"]
    assert not focus["keyboard_preserved"] and not focus["conflict_detected"]
    assert phone.submitted == [(7, 100, 200)]


def test_no_wait_success_on_another_window(phone):
    def change(_seconds):
        phone.now += _seconds
        phone.windows = [replace(phone.windows[0], window_id=8)]
        phone.tokens = [token("Done")]

    phone.sleep = change
    result = wait_for_text(phone, "Done", 1)
    assert result["code"] == "TARGET_CHANGED"
    assert phone.recognize_calls == 1
    assert not result["retry_safe"]


def test_wait_observes_a_short_visit_between_polls(phone):
    def visit(seconds):
        phone.now += seconds
        phone.pointer_window = 7 if phone.now < 0.1 else 99
        phone.tokens = [token("Done")]

    phone.sleep = visit
    assert wait_for_text(phone, "Done", 1)["code"] == "HUMAN_ACTIVE"
    assert phone.recognize_calls == 1


def test_a_move_during_the_last_read_invalidates_the_match(phone):
    def move(_window):
        phone.windows = [replace(phone.windows[0], x=15)]
        return phone.tokens

    phone.recognize = move
    assert verify_text(phone, "설정")["code"] == "TARGET_CHANGED"


def test_fixture_mode_follows_the_default_even_if_a_fixture_is_rejected(phone):
    report = run_fixture_check(phone, "QP-RUN-12345678")
    assert report["mode"] == "parallel"
    assert report["tap"]["code"] == "TARGET_CHANGED"
    assert not phone.submitted


def test_default_doctor_requires_the_pointer_hit_test(phone):
    from quietphone.hostfacts import collect

    phone.hit_testing = False
    report = collect(phone.doctor_readers())
    assert report["observation_ready"] is False
    assert report["dependencies"]["required_for_observation"]["pointer_hit_test"] is False


def test_strict_reads_still_yield_to_a_resting_pointer_and_recent_activity(phone):
    phone.idle = 30
    phone.pointer_window = 7
    assert find_text(phone, "설정", mode="strict")["code"] == "HUMAN_ACTIVE"
    assert not phone.recognize_calls
    phone.pointer_window = 99

    def start_typing(_window):
        phone.idle = 0.01
        return list(phone.tokens)

    phone.recognize = start_typing
    assert verify_text(phone, "설정", mode="strict")["code"] == "HUMAN_ACTIVE"


def test_failed_pointer_preflight_is_structured_and_never_falls_back(phone):
    def fail():
        raise OSError("private host detail")

    phone.hit_testing_available = fail
    result = tap_text(phone, "설정")
    assert result["code"] == "ACTIVITY_UNKNOWN" and "private" not in json.dumps(result)
    assert not phone.submitted


def test_a_timer_failure_does_not_hide_a_direct_conflict(phone):
    def fail():
        raise OSError("no idle timer")

    phone.idle_seconds = fail
    phone.pointer_window = 7
    result = tap_text(phone, "설정")
    assert result["code"] == "HUMAN_ACTIVE" and not result["retry_safe"]
    assert result["focus"]["mirror_interaction_detected"] and not phone.submitted


def test_wait_does_not_start_an_extra_read_after_the_deadline(phone):
    result = wait_for_text(phone, "Done", 0.16)
    assert result["code"] == "TARGET_NOT_FOUND"
    assert not result["retry_safe"] and phone.recognize_calls == 1


@pytest.mark.parametrize("args", COMMANDS)
def test_mac_activity_never_overrides_a_window_confirmation_mismatch(phone, args, capsys):
    phone.confirmation = "rejected"
    assert main([*args, "--json"], platform=phone) == 3
    result = json.loads(capsys.readouterr().out)
    assert result["code"] == "DEVICE_IDENTITY_UNVERIFIED"
    assert result["focus"]["human_activity_observed"]
    assert not phone.recognize_calls and not phone.submitted


@pytest.mark.parametrize("mode", ["parallel", "strict"])
@pytest.mark.parametrize("visibility", [False, None, "error"])
@pytest.mark.parametrize("args", COMMANDS)
def test_no_capture_or_input_without_current_space_visibility(phone, mode, visibility, args, capsys):
    phone.idle = 20

    def visible(_window):
        if visibility == "error":
            raise OSError("private detail")
        return visibility

    phone.mirror_on_screen = visible
    assert main([*args, "--mode", mode, "--json"], platform=phone) == 6
    result = json.loads(capsys.readouterr().out)
    assert result["code"] == "ACTIVITY_UNKNOWN"
    assert not result["retry_safe"] and result["delivery"] == "refused"
    assert not phone.recognize_calls and not phone.submitted


@pytest.mark.parametrize("mode", ["parallel", "strict"])
def test_moving_to_another_space_during_ocr_discards_the_result(phone, mode):
    phone.idle = 20

    def leave(_window):
        phone.on_screen = False
        return phone.tokens

    phone.recognize = leave
    result = find_text(phone, "설정", mode=mode)
    assert result["code"] == "ACTIVITY_UNKNOWN"
    assert not result["privacy"]["ocr_text_returned"]


@pytest.mark.parametrize("mode", ["strict", "parallel"])
def test_space_change_after_the_last_delivery_probe_is_unknown(phone, mode):
    phone.idle = 20
    submit = phone.submit_tap

    def move_after_submit(*args):
        submit(*args)
        phone.on_screen = None

    phone.submit_tap = move_after_submit
    result = tap_text(phone, "설정", mode=mode)
    assert result["delivery"] == "unknown" and not result["retry_safe"]
    assert len(phone.submitted) == 1


@pytest.mark.parametrize("change", ["focus", "pointer"])
@pytest.mark.parametrize("cause", ["space", "visibility", "hit", "none"])
def test_strict_final_change_only_preserves_submission_for_a_known_target(phone, change, cause):
    phone.idle = 20
    submit = phone.submit_tap

    def change_after_submit(*args):
        submit(*args)
        if change == "focus":
            phone.sample_default = FocusSample(15, 15, 3, 3)
        else:
            phone.sample_default = FocusSample(9, 9, 56, 23)
        if cause == "space":
            phone.on_screen = False
        elif cause == "visibility":
            phone.on_screen = None
        elif cause == "hit":
            phone.pointer_window = None

    phone.submit_tap = change_after_submit
    result = tap_text(phone, "설정", mode="strict")
    assert not result["ok"] and not result["retry_safe"]
    assert result["effect"] == "unverified" and len(phone.submitted) == 1
    if cause == "none":
        assert result["code"] == ("FOCUS_CHANGED" if change == "focus" else "POINTER_CHANGED")
        assert result["delivery"] == "submitted"
    else:
        assert (result["code"], result["delivery"]) == ("DELIVERY_UNKNOWN", "unknown")


@pytest.mark.parametrize("owner", [0, 42])
def test_strict_unknown_or_mirror_focus_after_submission_is_uncertain(phone, owner):
    phone.idle = 20
    submit = phone.submit_tap

    def focus_after_submit(*args):
        submit(*args)
        phone.sample_default = FocusSample(9, owner, 3, 3)

    phone.submit_tap = focus_after_submit
    result = tap_text(phone, "설정", mode="strict")
    assert (result["code"], result["delivery"]) == ("DELIVERY_UNKNOWN", "unknown")
    assert len(phone.submitted) == 1 and not result["retry_safe"]
