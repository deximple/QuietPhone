"""All conditions use one fresh frame. No cross-frame accumulation or input."""

import json
import unicodedata

import pytest
from tests.support import FakePlatform, token
from tests.unit.test_operating_path import World, tok

from quietphone import cli
from quietphone.matching import whole_label_groups, whole_labels


def test_group_scan_matches_existing_rules_in_request_order():
    names = ("A B", "도움말", "Straße", "NOT HERE", "x")
    tokens = [
        tok("strasse"),
        tok("  a   b "),
        tok(unicodedata.normalize("NFD", "도움말")),
        tok("STRASSE", conf=0.1),
        tok("x"),
        tok("A B C"),
    ]
    assert whole_label_groups(tokens, names) == [whole_labels(tokens, q) for q in names]
    assert whole_label_groups(tokens, ()) == []


def test_wait_any_uses_whole_labels_only_and_suppresses_unrelated_text(tmp_path):
    world = World(tmp_path)
    world.screen = [tok("Not Ready"), tok("Done"), tok("Private chat"), tok("Ready", conf=0.1)]
    result, code = world.run("wait", "--any", "Ready", "DONE", "--timeout", "1")
    assert code == 0 and result["effect"] == "verified"
    assert result["data"]["matched"] == ["DONE"] and result["data"]["policy"] == "any"
    assert result["data"]["readings"] == world.reads.count("ocr_start") == 1
    assert "Private" not in str(result) and "Not Ready" not in str(result)
    assert not result["privacy"]["ocr_text_returned"] and not world.sent


def test_success_includes_all_confirmed_labels_in_request_order(tmp_path):
    world = World(tmp_path)
    world.screen = [tok("Setup"), tok("Display"), tok("Network")]
    result, code = world.run("wait", "--all", "Network", "Setup", "--exact")
    assert code == 0 and result["data"]["matched"] == ["Network", "Setup"]
    assert "Display" not in str(result)
    assert world.reads.count("ocr_start") == 1 and not world.sent


def test_wait_all_does_not_combine_partial_or_weak_results(tmp_path):
    world = World(tmp_path)
    world.ocr_seconds = 0.05
    frames = iter(
        [
            [tok("First")],
            [tok("Second")],
            [tok("First"), tok("Second", conf=0.3)],
            [tok("Second"), tok("First")],
        ]
    )
    world.hooks["ocr_start"] = lambda w: setattr(w, "screen", next(frames))
    result, code = world.run("wait", "--all", "First", "Second", "--timeout", "2")
    assert code == 0 and result["data"]["readings"] == 4
    assert result["data"]["policy"] == "all" and result["data"]["matched"] == ["First", "Second"]
    assert not world.sent


@pytest.mark.parametrize("option", ["--any", "--all"])
def test_wait_groups_refuse_even_a_weak_duplicate_in_any_candidate(tmp_path, option):
    world = World(tmp_path)
    world.screen = [tok("Ready"), tok("Other"), tok("other", conf=0.01)]
    result, code = world.run("wait", option, "Ready", "Other")
    assert code == 5 and result["code"] == "TARGET_AMBIGUOUS"
    assert "Ready" not in str(result) and "matched" not in result["data"] and not world.sent


@pytest.mark.parametrize(
    "args",
    [
        ["--any", "Single"],
        ["--all", "Single"],
        ["--any", "one", " ONE "],
        ["--all", "도움말", unicodedata.normalize("NFD", "도움말")],
        ["--all", "xx", "a"],
        ["--any", "one", "two", "--all", "one", "two"],
        ["--text", "one", "--any", "one", "two"],
        ["--any", "one", "two", "--any", "one", "three"],
        ["--all", "one", "two", "--all", "new", "again"],
        ["--all", *[f"entry-{i}" for i in range(21)]],
    ],
)
def test_wait_group_usage_errors_before_acquiring_device(tmp_path, args):
    world = World(tmp_path)
    report, code = world.run("wait", *args)
    assert code == 2 and report["code"] == "USAGE"
    assert not world.reads and not world.sent


def test_timeout_and_refusals_never_echo_a_partial_or_sensitive_screen(tmp_path):
    world = World(tmp_path)
    world.screen = [tok("First")]
    report, code = world.run("wait", "--all", "First", "Second", "--timeout", "0.8")
    assert code == 4 and "First" not in str(report) and not report["retry_safe"]
    world.screen = [tok("First"), tok("Passcode")]
    report, code = world.run("wait", "--any", "First", "Second")
    assert code and report["code"] == "SENSITIVE_SCREEN" and not world.sent
    assert "First" not in str(report) and "Passcode" not in str(report)


def test_wait_any_cli_and_capabilities(capsys):
    platform = FakePlatform()
    platform.tokens = [token("Done"), token("Other")]
    assert cli.main(["wait", "--any", "Pending", "Done"], platform=platform) == 0
    text = capsys.readouterr().out
    assert 'Matched "Done"' in text and "Other" not in text
    assert cli.main(["capabilities", "--json"], platform=platform) == 0
    meta = json.loads(capsys.readouterr().out)["data"]["wait"]
    assert meta["max_labels"] == 20 and meta["policies"] == ["text", "any", "all"]


@pytest.mark.parametrize("policy", ["--any", "--all"])
def test_wait_groups_are_bounded_at_twenty_and_keep_the_deadline(tmp_path, policy):
    world = World(tmp_path)
    labels = [f"marker-{i}" for i in range(20)]
    world.screen = [tok(label) for label in labels]
    report, code = world.run("wait", policy, *labels)
    assert code == 0 and report["data"]["matched"] == labels
    world.ocr_seconds = 0.6
    report, code = world.run("wait", policy, *labels, "--timeout", "0.5")
    assert code and report["code"] == "TARGET_NOT_FOUND" and "marker-" not in str(report)
    assert not world.sent and not report["retry_safe"]
