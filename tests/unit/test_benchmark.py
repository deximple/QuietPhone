"""Only invented fixture labels and a simulated lock, clock and mirror."""

import sys
from dataclasses import replace

import pytest
from tests.unit.test_operating_path import RUN, World, busy_mac, tok

from quietphone.config import FIXTURE_MARKER
from quietphone.models import Permissions

ARGS = ("benchmark", "--fixture-run", RUN)


@pytest.fixture
def bench(tmp_path):
    world = World(tmp_path).armed()
    world.screen = [
        tok(FIXTURE_MARKER),
        tok(RUN),
        tok("Settings"),
        tok("taps 0"),
        tok("private unrelated word"),
    ]
    world.closed = []
    services = world.platform._services
    services.process_epoch = lambda: world.epoch
    services.end_observation = lambda: world.closed.append(True)

    def read(window, command, poll):
        assert poll.measure_only and command == "find"
        poll.record_io(0.04, 0.08)
        return world.platform.recognize(window)

    services.recognize_frame = read
    return world


@pytest.mark.parametrize(
    "args",
    [
        (),
        ("--fixture-run", "anything"),
        ("--fixture-run", RUN, "--fixture-run", RUN),
        ("--fixture-run", RUN, "--samples", "0"),
        ("--fixture-run", RUN, "--samples", "31"),
        ("--fixture-run", RUN, "--samples", "3", "--samples", "1"),
        ("--fixture-run", RUN, "--mode", "no"),
        ("--fixture-run", RUN, "--text", "Private"),
    ],
)
def test_bad_options_stop_before_a_window_check(bench, args):
    report, code = bench.run("benchmark", *args)
    assert code == 2 and report["code"] == "USAGE"
    assert not bench.reads and not bench.sent and not bench.closed


def test_fixture_keeps_anonymous_stage_times_and_never_reuses_a_picture(bench):
    bench.hooks["focus"] = busy_mac
    data, code = bench.run(*ARGS)
    assert code == 0 and data["ok"] and data["command"] == "benchmark"
    assert data["delivery"] == "not_attempted" and not data["retry_safe"]
    assert not data["privacy"]["ocr_text_returned"] and data["focus"]["human_activity_observed"]
    stats = data["data"]
    assert stats["completed"] == stats["requested"] == 3 and stats["mode"] == "parallel"
    assert len(stats["samples_ms"]) == 3
    for row in stats["samples_ms"]:
        assert set(row) == {"total", "preflight", "capture", "recognition"}
        assert row["capture"] == 40 and row["recognition"] == 80
    assert stats["first_ms"] == stats["samples_ms"][0]["total"]
    assert stats["warm_ms"]["p95"] >= stats["warm_ms"]["p50"] >= 0
    for secret in (RUN, FIXTURE_MARKER, "private unrelated word", "Settings", "taps 0", "x", "y"):
        assert f"'{secret}'" not in str(data)
    assert bench.reads.count("confirm") == bench.reads.count("ocr_start") == 3
    assert bench.closed == [True] and not bench.sent and bench.lock.try_lock()
    bench.lock.release_lock()


def test_one_sample_has_no_warm_claim(bench):
    result, code = bench.run(*ARGS, "--samples", "1", "--mode", "strict")
    assert code == 0 and result["data"]["warm_ms"] is None
    assert result["data"]["mode"] == "strict" and not bench.sent


@pytest.mark.parametrize(
    "change,code",
    [
        (lambda w: w.store.clear(), "DEVICE_IDENTITY_UNVERIFIED"),
        (lambda w: setattr(w, "hit", None), "ACTIVITY_UNKNOWN"),
        (lambda w: setattr(w, "visible", False), "ACTIVITY_UNKNOWN"),
        (lambda w: setattr(w, "hit", w.window.window_id), "HUMAN_ACTIVE"),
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
    ],
)
def test_no_approval_or_conflict_cannot_reach_a_capture(bench, change, code):
    change(bench)
    report, status = bench.run(*ARGS)
    assert status and report["code"] == code and report["data"]["completed"] == 0
    assert "ocr_start" not in bench.reads and not bench.sent and not report["retry_safe"]


@pytest.mark.parametrize(
    "change",
    [
        lambda w: w.screen.append(tok("QP-RUN-ABCD1234", conf=0.1)),
        lambda w: w.screen.append(tok("English Passed")),
        lambda w: w.screen.append(tok("taps 1")),
        lambda w: w.screen.pop(0),
        lambda w: w.screen.append(tok("Settings", conf=0.01)),
        lambda w: setattr(w, "screen", [tok("private unrelated word")]),
        lambda w: setattr(w, "generation", w.generation + 1),
        lambda w: setattr(w, "hit", w.window.window_id),
        lambda w: setattr(w, "windows", [replace(w.window, x=0)]),
        lambda w: w.screen.append(tok("Passcode")),
    ],
)
def test_second_read_change_stops_before_a_third_capture(bench, change):
    bench.hooks[("ocr_start", 2)] = change
    report, status = bench.run(*ARGS, "--samples", "4")
    assert status and not report["ok"] and not report["retry_safe"]
    assert report["data"]["completed"] == 1 and len(report["data"]["samples_ms"]) == 1
    assert bench.reads.count("ocr_start") == 2 and not bench.sent and bench.closed == [True]
    assert RUN not in str(report) and "private unrelated word" not in str(report)


def test_lost_session_during_helper_check_cannot_reach_ocr(bench):
    bench.hooks[("confirm", 2)] = lambda world: world.store.clear()
    report, status = bench.run(*ARGS)
    assert status and report["code"] == "DEVICE_IDENTITY_UNVERIFIED"
    assert report["data"]["completed"] == 1 and bench.reads.count("ocr_start") == 1
    assert not bench.sent


def test_strict_mode_stops_at_unrelated_activity(bench):
    bench.idle = 0
    report, status = bench.run(*ARGS, "--mode", "strict")
    assert status and report["code"] == "HUMAN_ACTIVE"
    assert not bench.sent and "ocr_start" not in bench.reads


def test_verified_sample_can_be_followed_by_refusal_on_a_mirror_restart(bench):
    bench.hooks[("ocr_end", 1)] = lambda w: setattr(w, "epoch", w.epoch + 1)
    report, status = bench.run(*ARGS)
    assert status and report["data"]["completed"] == 0 and not bench.sent
    assert bench.reads.count("ocr_start") == 1 and bench.closed == [True]


def test_benchmark_checks_approval_again_after_ocr(bench):
    bench.hooks[("ocr_end", 1)] = lambda w: w.store.clear()
    report, status = bench.run(*ARGS)
    assert status and report["code"] == "DEVICE_IDENTITY_UNVERIFIED"
    assert report["data"]["completed"] == 0 and bench.reads.count("ocr_start") == 1
    assert not bench.sent


def test_counts_and_quantiles_use_only_valid_completed_samples():
    from quietphone.benchmark import _stats

    rows = [{"total": 1000}] + [{"total": i} for i in reversed(range(1, 21))]
    data = _stats(rows, 30, "strict")
    assert data["completed"] == 21 and data["first_ms"] == 1000
    assert data["warm_ms"] == {"p50": 10.5, "p95": 19}


def test_cli_report_hides_screen_labels_and_identity(bench, capsys):
    from quietphone import cli

    assert cli.main([*ARGS, "--samples", "3"], platform=bench.platform) == 0
    shown = capsys.readouterr().out
    assert "First read" in shown and "p95" in shown and RUN not in shown
    assert "private unrelated word" not in shown and "Settings" not in shown


@pytest.mark.parametrize(
    "args",
    [
        ("--synthetic", "--fixture-run", RUN),
        ("--synthetic", "--mode", "strict"),
        ("--synthetic", "--samples", "31"),
        ("--synthetic", "--samples", "0"),
    ],
)
def test_bad_synthetic_request_never_reaches_live_or_native_apis(bench, args):
    report, code = bench.run("benchmark", *args)
    assert code == 2 and report["code"] == "USAGE" and not bench.reads and not bench.sent


def test_synthetic_option_never_constructs_a_platform(monkeypatch, capsys):
    import json

    from quietphone import benchmark, cli
    from quietphone.results import make_result

    monkeypatch.setattr(cli, "default_platform", lambda: pytest.fail("live setup"))
    monkeypatch.setattr(
        benchmark,
        "synthetic",
        lambda samples: make_result(
            "benchmark", ok=True, message="tested", data={"samples": samples}
        ),
    )
    assert cli.main(["benchmark", "--synthetic", "--samples", "4", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["data"] == {"samples": 4}


@pytest.mark.skipif(sys.platform != "darwin", reason="Requires Apple Vision")
def test_first_and_repeated_synthetic_answers_validate_a_grid_and_a_list(
    tmp_path, monkeypatch, bench
):
    isolated = tmp_path / "offline"
    isolated.mkdir()
    monkeypatch.chdir(isolated)
    report, code = bench.run("benchmark", "--synthetic", "--samples", "4")
    assert code == 0 and report["ok"] and report["delivery"] == "not_attempted"
    data = report["data"]
    assert report["privacy"]["ocr_text_returned"] is False and data["mode"] == "synthetic"
    assert data["completed"] == 4 and data["warm_ms"]["p50"] > 0
    assert [v["layout"] for v in data["samples_ms"]] == ["grid", "list", "grid", "list"]
    assert not bench.reads and not bench.sent and not list(isolated.iterdir())


def test_invalid_ocr_result_never_counts_as_a_success(bench, monkeypatch):
    from quietphone import benchmark

    monkeypatch.setattr(benchmark.sys, "platform", "darwin")
    monkeypatch.setattr(
        benchmark, "_synthetic_reads", lambda count: iter([{"layout": "grid", "total": 73}])
    )
    report, code = bench.run("benchmark", "--synthetic", "--samples", "2")
    assert code and report["code"] == "HOST_FAILURE" and not report["retry_safe"]
    assert report["data"]["completed"] == 1 and not bench.reads and not bench.sent


@pytest.mark.parametrize("phase", ["confirm", "ocr_end"])
def test_revoked_permission_disqualifies_a_sample(bench, phase):
    def revoke(w):
        w.platform._services.permissions = lambda: Permissions(True, False, True)

    bench.hooks[(phase, 2)] = revoke
    result, code = bench.run(*ARGS)
    assert code and result["code"] == "PERMISSION_REQUIRED"
    assert result["data"]["completed"] == 1
    assert bench.reads.count("ocr_start") == (1 if phase == "confirm" else 2)
    assert not bench.sent and bench.closed == [True]


def test_reader_failure_never_exposes_exception_text(bench, monkeypatch):
    from quietphone import benchmark

    def fail(samples):
        raise RuntimeError("private unrelated word")

    monkeypatch.setattr(benchmark.sys, "platform", "darwin")
    monkeypatch.setattr(benchmark, "_synthetic_reads", fail)
    result, code = bench.run("benchmark", "--synthetic")
    assert code and result["code"] == "HOST_FAILURE" and "private unrelated word" not in str(result)
    assert result["data"]["completed"] == 0 and not bench.reads and not bench.sent


def _assert_interrupted(bench, args, completed):
    try:
        result, code = bench.run("benchmark", *args)
    except KeyboardInterrupt:
        pytest.fail("Cancellation escaped without the requested JSON")
    assert code == 130 and result["code"] == "HOST_FAILURE" and not result["ok"]
    assert result["data"]["reason"] == "interrupted"
    assert result["data"]["completed"] == len(result["data"]["samples_ms"]) == completed
    assert result["data"]["requested"] == 3
    assert result["data"]["warm_ms"] is None
    assert not result["retry_safe"] and not bench.sent
    assert "private unrelated word" not in str(result) and RUN not in str(result)
    return result["data"]


@pytest.mark.parametrize("stop_at", [1, 2])
@pytest.mark.parametrize("mode", ["strict", "parallel"])
def test_fixture_interrupt_releases_lock_and_preserves_completed_timings(bench, stop_at, mode):
    def interrupt(world):
        raise KeyboardInterrupt("private unrelated word")

    bench.hooks["ocr_start", stop_at] = interrupt
    data = _assert_interrupted(bench, [*ARGS[1:], "--mode", mode], stop_at - 1)
    assert data["mode"] == mode and bench.reads.count("ocr_start") == stop_at
    assert bench.closed == [True] and bench.lock.try_lock()
    bench.lock.release_lock()


@pytest.mark.parametrize("stop_at", [1, 2])
def test_synthetic_interrupt_returns_partial_json_without_reader_details(
    bench, monkeypatch, stop_at
):
    from quietphone import benchmark

    closed = []

    def readings(samples):
        try:
            if stop_at > 1:
                yield {"layout": "grid", "total": 124}
            raise KeyboardInterrupt("private unrelated word")
        finally:
            closed.append(True)

    monkeypatch.setattr(benchmark.sys, "platform", "darwin")
    monkeypatch.setattr(benchmark, "_synthetic_reads", readings)
    data = _assert_interrupted(bench, ["--synthetic"], stop_at - 1)
    assert data["mode"] == "synthetic"
    assert data["first_ms"] == (None if stop_at == 1 else 124)
    assert closed == [True] and not bench.reads


def test_expired_fixture_does_not_start_helper(bench):
    bench.now += 901
    result, code = bench.run(*ARGS)
    assert code and result["code"] == "DEVICE_IDENTITY_UNVERIFIED"
    assert "confirm" not in bench.reads and "ocr_start" not in bench.reads
    assert not bench.sent
