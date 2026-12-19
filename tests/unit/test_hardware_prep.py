"""Hardware-prep regressions. Post-tap identity and the hardware mode switch."""

from pathlib import Path

import pytest
from tests.support import FakePlatform, arm, token

from quietphone.config import FIXTURE_MARKER
from quietphone.hardware_protocol import (
    hardware_mode,
    public_hardware_record,
    run_fixture_check,
)
from quietphone.models import Window

RUN = "QP-RUN-AABBCCDD"


def _ready() -> list:
    return [
        token(FIXTURE_MARKER, y=40),
        token(RUN, y=80),
        token("Settings"),
        token("taps 0", y=120),
    ]


def _passed() -> list:
    return [
        token(FIXTURE_MARKER, y=40),
        token(RUN, y=80),
        token("English Passed"),
        token("taps 1", y=120),
    ]


def _after_tap(platform: FakePlatform, mutate) -> dict:
    platform.tokens = _ready()

    def submit(window: Window, local_x: int, local_y: int, probe: object = None) -> None:
        platform.submitted.append((window.window_id, local_x, local_y))
        platform.tokens = _passed()
        if probe is not None:
            probe()  # type: ignore[operator]
        mutate(platform)

    platform.submit_tap = submit  # type: ignore[method-assign]
    return run_fixture_check(platform, RUN, mode=platform.mode)  # type: ignore[attr-defined]


def _replace_window(platform: FakePlatform) -> None:
    platform.windows = [Window(42, 99, "QA Handset", 10, 20, 200, 500)]


def _restart_process(platform: FakePlatform) -> None:
    platform.process_epoch += 1


def _expire_session(platform: FakePlatform) -> None:
    platform.now = 900


@pytest.mark.parametrize("mode", ["strict", "parallel"])
@pytest.mark.parametrize(
    ("mutate", "reason"),
    [
        (_replace_window, "window_changed"),
        (_restart_process, "process_restart"),
        (_expire_session, "expired"),
    ],
)
def test_post_tap_target_change_is_not_a_pass(mode: str, mutate, reason: str) -> None:
    platform = arm(FakePlatform())
    platform.mode = mode  # type: ignore[attr-defined]
    report = _after_tap(platform, mutate)
    assert platform.submitted == [(7, 100, 200)]
    assert report["verify"]["effect"] == "unverified"
    assert report["verify"]["data"]["target"] == reason
    assert report["verdict"]["ok"] is False
    assert report["verdict"]["state"] == "unverified"


def test_hardware_mode_defaults_to_parallel_and_rejects_other_values() -> None:
    assert hardware_mode(None) == "parallel"
    assert hardware_mode("strict") == "strict"
    assert hardware_mode("parallel") == "parallel"
    with pytest.raises(ValueError):
        hardware_mode("")
    with pytest.raises(ValueError):
        hardware_mode("STRICT")
    with pytest.raises(ValueError):
        hardware_mode("loose")


def test_public_record_keeps_mode_and_conflict_without_screen_text() -> None:
    report = {
        "mode": "parallel",
        "verdict": {"ok": False, "state": "unverified"},
        "submitted": 1,
        "tap": {
            "delivery": "submitted",
            "code": None,
            "data": {"label": "Settings", "x": 100},
            "focus": {
                "conflict_detected": False,
                "attribution_unknown": False,
                "mirror_received_system_focus": False,
                "pointer_changed": True,
                "foreground_changed": True,
                "pointer_x": 12,
            },
        },
        "verify": {
            "effect": "unverified",
            "code": "EFFECT_UNVERIFIED",
            "data": {"target": "window_changed", "after": {"text": "QA Handset"}},
        },
    }
    record = public_hardware_record(report)
    blob = str(record)
    assert record["mode"] == "parallel"
    assert record["verdict"] == {"ok": False, "state": "unverified"}
    assert record["submitted"] == 1
    assert record["effect"] == "unverified"
    assert record["target"] == "window_changed"
    assert record["conflict"]["conflict_detected"] is False
    assert record["conflict"]["pointer_changed"] is True
    assert "Settings" not in blob
    assert "QA Handset" not in blob
    assert "pointer_x" not in blob


def test_hardware_opt_in_selects_mode_before_the_live_platform() -> None:
    text = Path("tests/hardware/test_opt_in.py").read_text(encoding="utf-8")
    assert "QUIETPHONE_HARDWARE_MODE" in text
    assert text.index("QUIETPHONE_HARDWARE_MODE") < text.index("live_platform")
    assert "confirm_session" not in text
    assert "retry_safe" not in text


def test_prepared_page_is_readable_and_self_contained() -> None:
    import base64
    import importlib.util

    from quietphone.matching import is_fixture_run_id

    spec = importlib.util.spec_from_file_location("prepare", Path("scripts/prepare_synthetic_qa.py"))
    assert spec is not None and spec.loader is not None
    prepare = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(prepare)
    for _ in range(50):
        run_id = prepare.new_run_id()
        assert is_fixture_run_id(run_id)
        assert not set(run_id.removeprefix("QP-RUN-")) & set("08BO")
    compact = prepare.compact_page("QP-RUN-12345679")
    address = prepare.data_url(compact)
    assert base64.b64decode(address.split(",", 1)[1]).decode("utf-8") == compact
    assert len(address) < 1000, "a person may have to type or paste it"
    assert "<script" not in compact, "Safari on a real iPhone did not run scripts in a data: page"
    assert compact.count("QP-RUN-12345679") == 1
    for count, label in (("taps 0", "Settings"), ("taps 1", "English Passed"), ("taps 2", "English Passed")):
        assert count in compact and label in compact
    full = prepare.SOURCE.read_text(encoding="utf-8")
    assert "taps 0" not in full.split("<script>", 1)[0], "the counter must come from the script"
    assert "http" not in full + compact


def test_public_record_explains_a_refused_tap() -> None:
    record = public_hardware_record({"tap": {"delivery": "refused", "code": "HUMAN_ACTIVE"}})
    assert record["tap_code"] == "HUMAN_ACTIVE"
    assert public_hardware_record({"tap": {"code": "QA Handset"}})["tap_code"] is None
