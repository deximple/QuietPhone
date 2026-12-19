"""Drive the real CLI, lock, approvals and record encoder with a simulated phone."""

from dataclasses import replace

import pytest
from tests.unit.test_icon_targets import annotated
from tests.unit.test_operating_path import MIRROR_WID, World, busy_mac, tok

from quietphone.models import Window


@pytest.fixture
def world(tmp_path):
    return World(tmp_path, window=Window(582, MIRROR_WID, "iPhone", 83, 169, 400, 866)).armed()


def open_settings(w):
    w.screen = [tok("설정"), tok("Bluetooth"), tok("일반"), tok("Unrelated Private Item")]


def verified_step(w, *more):
    return w.run("tap", "--text", "설정", "--target", "home-icon", "--expect", "일반", *more)


def test_find_shows_an_icon_without_exposing_other_labels(world):
    world.screen = annotated()
    result, code = world.run("find", "설정", "--exact")
    assert result["ok"] and code == 0 and len(result["data"]["matches"]) == 1
    match = result["data"]["matches"][0]
    assert match["target"] == "home-icon" and match["y"] == 277
    assert not result["data"]["ambiguous"] and "Music" not in str(result)
    assert not world.sent


@pytest.mark.parametrize("pin", [True, False])
def test_home_step_follows_the_verified_icon_not_the_label_on_a_busy_mac(world, pin):
    world.screen = annotated()
    world.hooks["focus"] = busy_mac
    world.on_tap = open_settings
    options = ("--target", "home-icon") if pin else ()
    result, code = world.run(
        "tap", "--text", "설정", *options, "--expect", "일반", "--expect", "Bluetooth"
    )
    assert (code, result["ok"], result["delivery"], result["effect"]) == (
        0,
        True,
        "submitted",
        "verified",
    )
    assert result["data"]["target"] == "home-icon"
    assert world.kinds == [1, 2] and world.platform.submitted_count == 1
    assert {record[4] for record in world.records} == {(153, 234)}
    assert result["focus"]["human_activity_observed"] and not result["focus"]["conflict_detected"]
    assert result["data"]["verification"]["readings"] == 2
    assert not result["retry_safe"] and "Unrelated Private Item" not in str(result)


def test_normal_button_stays_at_text_center_in_auto_mode(world):
    world.screen = [tok("설정", 193, 544)]
    world.on_tap = open_settings
    result, code = world.run("tap", "--text", "설정", "--expect", "일반")
    assert code == 0 and result["data"]["target"] == "label" and result["effect"] == "verified"
    assert {record[4] for record in world.records} == {(193, 544)}


@pytest.mark.parametrize(
    "before", ["list", "missing", "moved", "lost", "became_label", "duplicate"]
)
def test_missing_or_changed_icon_never_falls_back_to_the_label(world, before):
    world.screen = annotated()
    if before == "list":
        world.screen = [tok("설정")]
    elif before == "missing":
        world.screen = annotated(blanks=(5,))
    elif before == "duplicate":
        world.screen.append(tok("설정", conf=0.2))
    else:

        def change(w):
            if before == "became_label":
                w.screen = [tok("설정", 153, 277)]
            else:
                w.screen = annotated(offset=(3, 0)) if before == "moved" else annotated(blanks=(5,))

        world.hooks[("ocr_start", 2)] = change
    result, _ = verified_step(world)
    assert not world.sent
    if before != "duplicate":
        assert not result["retry_safe"]
    assert result["code"] in {"TARGET_CHANGED", "TARGET_AMBIGUOUS", "TARGET_UNVERIFIED"}


def test_auto_mode_cannot_turn_an_unresolved_grid_into_a_label_tap(world):
    world.screen = annotated(blanks=(5,))
    result, _ = world.run("tap", "--text", "설정")
    assert result["code"] == "TARGET_UNVERIFIED" and not world.sent


@pytest.mark.parametrize("reading", [1, 2])
def test_expectation_must_be_new_even_if_blurry(world, reading):
    def already_there(w):
        w.screen.append(tok(" TAPS   1 ", conf=0.01))

    world.hooks[("ocr_start", reading)] = already_there
    result, code = world.run("tap", "--text", "Settings", "--expect", "taps 1")
    assert code == 3 and result["code"] == "EXPECTATION_PRESENT"
    assert not world.sent and not result["retry_safe"]


@pytest.mark.parametrize(
    "expected",
    [
        ("--timeout", "1"),
        ("--expect", "  "),
        ("--expect", "A"),
        ("--expect", "Done", "--timeout", "nan"),
        ("--expect", "Done", "--timeout", "31"),
        ("--expect", "Done", "--timeout", "0"),
        ("--expect", "Done", "--expect", " done "),
        ("--expect", "Settings"),
        ("--target", "anywhere"),
    ],
)
def test_usage_errors_cannot_submit_or_capture(world, expected):
    result, code = world.run("tap", "--text", "Settings", *expected)
    assert result["code"] == "USAGE" and code == 2
    assert not world.sent and "ocr_start" not in world.reads


@pytest.mark.parametrize(
    ("changed", "reason"),
    [
        ([tok("taps 10")], "timeout"),
        ([tok("taps 1", conf=0.1)], "timeout"),
        ([tok("taps 1"), tok("taps 1", conf=0.1)], "TARGET_AMBIGUOUS"),
        ([tok("taps 1"), tok("Password not public")], "SENSITIVE_SCREEN"),
        ([tok("taps 1"), tok("reconnect")], "MIRROR_NOT_CONNECTED"),
        ([], "timeout"),
    ],
)
def test_uncertain_result_cannot_claim_success_or_replay(world, changed, reason):
    world.on_tap = lambda w: setattr(w, "screen", changed)
    result, code = world.run("tap", "--text", "Settings", "--expect", "taps 1", "--timeout", "2")
    assert code == 6 and result["code"] == "EFFECT_UNVERIFIED"
    assert (
        result["delivery"] == "submitted"
        and result["effect"] == "unverified"
        and not result["retry_safe"]
    )
    assert result["data"]["verification"]["reason"] == reason
    assert "not public" not in str(result)
    assert world.kinds == [1, 2] and world.platform.submitted_count == 1


@pytest.mark.parametrize("issue", ["session", "window", "focus", "exception", "pointer", "space"])
def test_post_submission_failures_keep_the_receipt_and_stop_observation(world, issue):
    world.on_tap = lambda w: setattr(w, "screen", [tok("Done")])

    def lose_target(w):
        if issue == "session":
            w.generation += 1
        if issue == "window":
            w.windows = [replace(w.window, x=31)]
        if issue == "focus":
            w.focus = replace(w.focus, keyboard_pid=w.window.pid)
        if issue == "pointer":
            w.hit = MIRROR_WID
        if issue == "space":
            w.visible = False
        if issue == "exception":
            raise RuntimeError("private screen contents")

    world.hooks[("ocr_end", 3)] = lose_target
    result, code = world.run("tap", "--text", "Settings", "--expect", "Done")
    assert (code, result["code"], result["delivery"]) == (6, "EFFECT_UNVERIFIED", "submitted")
    assert not result["ok"] and not result["retry_safe"] and world.kinds == [1, 2]
    assert world.reads.count("ocr_start") == 3 and "private screen" not in str(result)
    assert "Nothing was sent" not in str(result)


def test_one_transient_label_or_partial_success_does_not_verify(world):
    world.on_tap = open_settings
    world.hooks[("ocr_start", 4)] = lambda w: setattr(w, "screen", [tok("일반")])
    result, _ = world.run(
        "tap", "--text", "Settings", "--expect", "일반", "--expect", "Bluetooth", "--timeout", "2"
    )
    assert result["effect"] == "unverified" and world.kinds == [1, 2]


def test_wait_for_delayed_view_does_not_repeat_the_post(world):
    world.hooks[("ocr_start", 4)] = open_settings
    result, _ = world.run("tap", "--text", "Settings", "--expect", "Bluetooth")
    assert result["effect"] == "verified" and result["data"]["verification"]["readings"] == 3
    assert world.kinds == [1, 2]


def test_unknown_delivery_does_not_enter_expectation_loop(world):
    world.poster_status[2] = RuntimeError("never print this")
    result, code = world.run("tap", "--text", "Settings", "--expect", "Done")
    assert (code, result["delivery"], result["retry_safe"]) == (6, "unknown", False)
    assert world.reads.count("ocr_start") == 2 and world.kinds == [1, 2]


@pytest.mark.parametrize("verb", ["verify", "wait"])
def test_exact_verification_rejects_substrings_and_weak_duplicates(world, verb):
    options = ["--timeout", "1"] if verb == "wait" else []
    world.screen = [tok("taps 10")]
    result, _ = world.run(verb, "--text", "taps 1", "--exact", *options)
    assert not result["ok"] and result["code"] == "TARGET_NOT_FOUND"
    world.screen = [tok("taps 1"), tok("taps 1", conf=0.02)]
    result, _ = world.run(verb, "--text", "taps 1", "--exact", *options)
    assert result["code"] == "TARGET_AMBIGUOUS"
    world.screen.pop()
    result, _ = world.run(verb, "--text", "taps 1", "--exact", *options)
    assert result["effect"] == "verified" and not world.sent


def test_restored_settings_page_accepts_an_alternative_after_two_readings(world):
    world.screen = annotated()
    world.on_tap = lambda w: setattr(w, "screen", [tok("About"), tok("Private item")])
    result, code = world.run(
        "tap", "--text", "설정", "--target", "home-icon", "--expect-any", "Bluetooth", "About"
    )
    assert result["effect"] == "verified" and code == 0
    assert result["data"]["verification"]["matched"] == ["About"]
    assert result["data"]["verification"]["policy"] == "any"
    assert "Private item" not in str(result)
    assert world.kinds == [1, 2] and world.reads.count("ocr_start") == 4
    assert world.reads.count("confirm") == 1


def test_alternating_outcomes_cannot_be_combined_into_a_success(world):
    def switch(w):
        w.screen = [tok("About" if w.reads.count("ocr_start") % 2 else "Music")]

    world.on_tap = lambda w: w.hooks.update(ocr_start=switch)
    result, code = world.run(
        "tap", "--text", "Settings", "--expect-any", "About", "Music", "--timeout", "3"
    )
    assert not result["ok"] and code == 6 and world.kinds == [1, 2]
    assert not result["data"]["verification"]["matched"]


def test_a_stable_subset_of_alternatives_is_enough(world):
    world.on_tap = lambda w: setattr(w, "screen", [tok("About"), tok("Music")])
    world.hooks[("ocr_start", 4)] = lambda w: setattr(w, "screen", [tok("About")])
    result, code = world.run("tap", "--text", "Settings", "--expect-any", "Music", "About")
    assert code == 0 and result["data"]["verification"]["matched"] == ["About"]
    assert world.kinds == [1, 2]


def test_all_alternatives_must_initially_be_absent(world):
    world.screen.append(tok("About"))
    result, code = world.run("tap", "--text", "Settings", "--expect-any", "Music", "About")
    assert code == 3 and result["code"] == "EXPECTATION_PRESENT" and not world.sent


def test_multiple_queries_cost_one_ocr_and_only_disclose_requested_exact_matches(world):
    world.screen = [tok("Settings"), tok("General"), tok("Private General"), tok("Hidden Control")]
    result, code = world.run("find", "Settings", "General", "About", "--exact")
    assert code == 0 and not result["data"]["ambiguous"]
    assert [match["text"] for match in result["data"]["matches"]] == ["Settings", "General"]
    assert result["data"]["counts"] == [1, 1, 0]
    assert "Private" not in str(result) and "Hidden Control" not in str(result)
    assert world.reads.count("ocr_start") == 1 and not world.sent


def test_each_query_in_an_exact_scan_keeps_its_own_ambiguity(world):
    world.screen = [tok("Settings"), tok("General"), tok("General", conf=0.1)]
    result, code = world.run("find", "Settings", "General", "--exact")
    assert code == 0 and result["data"]["ambiguous"]
    assert result["data"]["counts"] == [1, 2]


@pytest.mark.parametrize(
    "args",
    [
        ("find", "Home", "Settings"),
        ("find", "Home", " home ", "--exact"),
        ("find", "Home", "A", "--exact"),
        ("tap", "--text", "Settings", "--expect-any", "Done", "--expect", "Next"),
        ("tap", "--text", "Settings", "--expect-any", "Done", " Done "),
        ("tap", "--text", "Settings", "--expect-any", "Done", "Settings"),
    ],
)
def test_malformed_multi_query_or_expectations_refuse_before_observing(world, args):
    result, code = world.run(*args)
    assert code == 2 and result["code"] == "USAGE"
    assert world.reads == [] and not world.sent


def test_a_single_slow_ocr_after_the_deadline_is_not_a_verified_second_reading(world):
    world.on_tap = open_settings
    world.hooks[("ocr_start", 4)] = lambda w: setattr(w, "ocr_seconds", 3)
    result, code = world.run("tap", "--text", "Settings", "--expect", "일반", "--timeout", "2")
    assert code == 6 and result["effect"] == "unverified"
    assert world.kinds == [1, 2] and result["data"]["verification"]["readings"] == 2


def test_a_busy_approval_cannot_be_changed_during_effect_polling(world):
    world.on_tap = open_settings
    attempts = []

    def compete(w):
        other = World(w.lock.path.parent.parent)
        attempts.append(other.run("session", "clear")[0]["code"])

    world.hooks[("ocr_start", 3)] = compete
    result, code = world.run("tap", "--text", "Settings", "--expect", "일반")
    assert code == 0 and attempts == ["DEVICE_BUSY"] and result["effect"] == "verified"
    assert world.kinds == [1, 2]


@pytest.mark.parametrize("when", ["focus", "pointer", "keyboard"])
def test_strict_receipt_preserves_a_change_during_effect_ocr(world, when):
    world.on_tap = open_settings

    def change(w):
        if when == "pointer":
            w.focus = replace(w.focus, pointer_x=77)
        elif when == "keyboard":
            w.focus = replace(w.focus, keyboard_pid=34)
        else:
            w.focus = replace(w.focus, front_pid=w.window.pid)

    world.hooks[("ocr_end", 3)] = change
    result, code = world.run("tap", "--text", "Settings", "--mode", "strict", "--expect", "일반")
    assert code == 6 and result["delivery"] == "submitted" and world.kinds == [1, 2]
    key = {
        "pointer": "pointer_unchanged_at_samples",
        "keyboard": "keyboard_preserved",
        "focus": "foreground_preserved",
    }[when]
    assert result["focus"][key] is False


def test_interruption_between_effect_polls_stops_before_another_read(world):
    world.on_tap = open_settings

    def after_first(w):
        w.hooks["sleep"] = lambda w: setattr(w, "hit", MIRROR_WID)

    world.hooks[("ocr_end", 3)] = after_first
    result, code = world.run("tap", "--text", "Settings", "--expect", "일반")
    assert result["data"]["verification"]["reason"] == "HUMAN_ACTIVE"
    assert result["focus"]["conflict_detected"]
    assert code == 6 and world.kinds == [1, 2] and world.reads.count("ocr_start") == 3


def test_verified_step_cannot_turn_a_reporting_exception_into_a_pre_input_failure(
    world, monkeypatch
):
    from quietphone import session

    def fail(*args):
        raise RuntimeError("private diagnostic")

    monkeypatch.setattr(session, "_verify_after_tap", fail)
    result, code = world.run("tap", "--text", "Settings", "--expect", "Done")
    assert code == 6 and result["code"] == "EFFECT_UNVERIFIED"
    assert result["delivery"] == "submitted" and world.kinds == [1, 2] and not result["retry_safe"]
    assert "private diagnostic" not in str(result)


def test_timing_breakdown_is_local_and_nonnegative(world):
    search, _ = world.run("find", "Settings")
    world.on_tap = open_settings
    receipt, _ = world.run("tap", "--text", "Settings", "--expect", "일반")
    for result in (search, receipt):
        timing = result["data"]["timing_ms"]
        assert timing["preflight"] >= 0 and timing["target"] >= 0
        assert timing["total"] >= max(timing.values())
    assert receipt["data"]["timing_ms"]["delivery"] >= 0
    assert receipt["data"]["timing_ms"]["verification"] >= 0


def test_too_small_verification_budget_cannot_post_a_tap(world):
    result, code = world.run(
        "tap", "--text", "Settings", "--expect", "Bluetooth", "--timeout", "0.1"
    )
    assert code == 2 and result["code"] == "USAGE" and not world.sent


def test_changing_targets_during_the_final_guard_cannot_use_a_cached_point(world):
    world.screen = annotated()
    world.hooks[("sleep", 1)] = lambda w: setattr(w, "screen", [tok("Somewhere else")])
    result, code = verified_step(world)
    assert code == 3 and result["code"] == "TARGET_CHANGED" and not world.sent


def test_keyboard_interrupt_during_observation_preserves_submitted_state(world):
    def interrupt(w):
        raise KeyboardInterrupt

    world.hooks[("ocr_start", 3)] = interrupt
    result, code = world.run("tap", "--text", "Settings", "--expect", "About")
    assert code == 6 and result["delivery"] == "submitted" and result["effect"] == "unverified"
    assert not result["retry_safe"] and world.kinds == [1, 2]


def test_visible_destination_takes_precedence_over_a_missing_source(world):
    world.screen = [tok("About")]
    result, _ = world.run("tap", "--text", "Settings", "--expect-any", "About", "Music")
    assert result["code"] == "EXPECTATION_PRESENT"
    assert not result["retry_safe"] and not world.sent


def test_weak_exact_matching_is_not_evidence_of_an_absent_label(world):
    world.screen = [tok("Done", conf=0.3)]
    result, code = world.run("verify", "--text", "Done", "--exact")
    assert (code, result["effect"]) == (6, "unverified")
    result, _ = world.run("find", "Done", "--exact")
    assert result["data"]["matches"][0]["target"] == "unresolved"
    assert not world.sent


@pytest.mark.parametrize("verb", ["find", "verify", "wait"])
@pytest.mark.parametrize("text", ["홈", "  ", "  A ", "홈"])
def test_short_exact_queries_are_usage_errors_before_capture(world, verb, text):
    args = (text,) if verb == "find" else ("--text", text)
    world.screen = [tok(text)]
    result, code = world.run(verb, *args, "--exact")
    assert (code, result["code"], result["effect"]) == (2, "USAGE", "not_checked")
    assert not world.reads and not world.sent
