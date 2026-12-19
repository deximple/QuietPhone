"""Phase 4.2 regressions. These describe defects reproduced on FakePlatform."""

import inspect
from pathlib import Path

from tests.support import FakePlatform, arm, token

from quietphone.backends.locking import FileLock
from quietphone.backends.macos import MacPlatform, MacServices
from quietphone.backends.unsupported import UnsupportedPlatform
from quietphone.config import FIXTURE_MARKER, FOCUS_GUARD_SAMPLES
from quietphone.hardware_protocol import hardware_verdict, run_fixture_check
from quietphone.hostfacts import collect, required_input_met
from quietphone.models import FocusSample, OcrToken, Permissions, Window
from quietphone.session import clear_session, session_status, tap_text
from quietphone.session_store import SessionStore


def _ready_facts(**overrides):
    facts = {
        "macos": lambda: "27.0",
        "arch": lambda: "arm64",
        "python": lambda: "3.12.0",
        "pyobjc_importable": lambda: True,
        "agent_desktop": lambda: True,
        "screen_capture": lambda: True,
        "post_event": lambda: True,
        "accessibility": lambda: True,
        "skylight_library_present": lambda: True,
        "mirror_process_running": lambda: True,
        "interpreter_stable": lambda: True,
        "pointer_hit_test": lambda: True,
        "hardware_verified": lambda: False,
    }
    facts.update(overrides)
    return facts


def test_activity_during_final_guard_sleep_submits_nothing() -> None:
    platform = arm(FakePlatform())
    platform.tokens = [token("Settings")]
    sleeps = {"n": 0}

    def sleep(seconds: float) -> None:
        platform.now += seconds
        sleeps["n"] += 1
        if sleeps["n"] >= FOCUS_GUARD_SAMPLES:
            platform.idle = 0.0

    platform.sleep = sleep  # type: ignore[method-assign]
    result = tap_text(platform, "Settings", mode="strict")
    assert platform.submitted == []
    assert result["code"] == "HUMAN_ACTIVE"
    assert result["delivery"] == "refused"


def test_tap_uses_the_same_input_requirements_as_doctor() -> None:
    report = collect(_ready_facts(accessibility=lambda: False))
    assert report["input_ready"] is False
    platform = arm(FakePlatform())
    platform.permissions_state = Permissions(False, True, True)
    platform.tokens = [token("Settings")]
    result = tap_text(platform, "Settings")
    assert result["delivery"] != "submitted"
    assert platform.submitted == []


def test_retry_safe_false_is_not_hardware_success() -> None:

    missed = hardware_verdict(
        {
            "marker_before": False,
            "marker_after": False,
            "run_id_before": False,
            "run_id_after": False,
            "submitted": 0,
            "tap": {"ok": False, "delivery": "refused", "effect": "not_checked", "retry_safe": False, "focus": None},
            "verify": {"ok": False, "effect": "not_checked"},
        }
    )
    assert missed["ok"] is False
    uncertain = hardware_verdict(
        {
            "marker_before": True,
            "marker_after": True,
            "run_id_before": True,
            "run_id_after": True,
            "submitted": 1,
            "tap": {
                "ok": True,
                "delivery": "submitted",
                "effect": "unverified",
                "retry_safe": False,
                "focus": {
                    "foreground_preserved": True,
                    "keyboard_preserved": True,
                    "pointer_unchanged_at_samples": True,
                },
            },
            "verify": {"ok": False, "effect": "unverified"},
        }
    )
    assert uncertain["ok"] is False
    assert uncertain["state"] == "unverified"
    passed = hardware_verdict(
        {
            "marker_before": True,
            "marker_after": True,
            "run_id_before": True,
            "run_id_after": True,
            "before": {
                "marker": True,
                "run_id": True,
                "settings": True,
                "english_passed": False,
                "taps": 0,
            },
            "after": {
                "marker": True,
                "run_id": True,
                "settings": False,
                "english_passed": True,
                "taps": 1,
            },
            "submitted": 1,
            "tap": {
                "ok": True,
                "delivery": "submitted",
                "effect": "unverified",
                "retry_safe": False,
                "focus": {
                    "foreground_preserved": True,
                    "keyboard_preserved": True,
                    "pointer_unchanged_at_samples": True,
                },
            },
            "verify": {"ok": True, "effect": "verified"},
        }
    )
    assert passed["ok"] is True
    assert passed["state"] == "passed"


def test_process_restart_expiry_generation_and_window_drop_approval() -> None:
    fresh = arm(FakePlatform())
    fresh.tokens = [token("Settings")]
    assert session_status(fresh)["data"]["valid"] is True
    fresh.process_epoch += 1
    assert tap_text(fresh, "Settings")["code"] == "DEVICE_IDENTITY_UNVERIFIED"
    assert fresh.submitted == []
    assert session_status(fresh)["data"]["reason"] == "process_restart"

    restarted = arm(FakePlatform())
    restarted.tokens = [token("Settings")]
    restarted.mirror_generation += 1
    assert tap_text(restarted, "Settings")["code"] == "DEVICE_IDENTITY_UNVERIFIED"
    assert restarted.submitted == []
    assert session_status(restarted)["data"]["reason"] == "mirror_reconnected"

    expired = arm(FakePlatform())
    expired.tokens = [token("Settings")]
    expired.now = 900
    assert tap_text(expired, "Settings")["code"] == "DEVICE_IDENTITY_UNVERIFIED"
    assert expired.submitted == []
    assert session_status(expired)["data"]["reason"] == "expired"

    moved = arm(FakePlatform())
    moved.tokens = [token("Settings")]
    moved.windows = [Window(42, 99, "QA Handset", 10, 20, 200, 500)]
    moved.pointer_window = 55
    assert tap_text(moved, "Settings")["code"] == "DEVICE_IDENTITY_UNVERIFIED"
    assert moved.submitted == []
    assert session_status(moved)["data"]["reason"] == "window_changed"


def test_session_clear_and_commands_drop_the_target() -> None:
    from quietphone.cli import main

    platform = arm(FakePlatform())
    assert main(["session", "status"], platform) == 0
    cleared = clear_session(platform)
    assert cleared["data"]["reason"] == "cleared"
    assert cleared["data"]["device_model"] == "unverified"
    assert main(["session", "clear"], platform) == 0
    report = session_status(platform)
    assert report["ok"] is True
    assert report["data"]["valid"] is False
    assert report["data"]["reason"] == "missing"
    assert report["data"]["device_model"] == "unverified"
    assert platform.session_target() is None


def test_old_session_file_without_epoch_is_not_approval(tmp_path: Path) -> None:
    path = tmp_path / "session-target.json"
    path.write_text('{"height": 20, "pid": 1, "width": 10, "window_id": 2, "x": 0, "y": 0}', encoding="utf-8")
    store = SessionStore(path)
    assert store.geometry_if_current(process_epoch=1, mirror_generation=1, now=1) is None
    assert store.reason(process_epoch=1, mirror_generation=1, now=1, window=None) == "missing"


def test_fixture_check_refuses_a_normal_settings_button() -> None:
    platform = arm(FakePlatform())
    approved = platform.session_target()
    platform.tokens = [token("Settings")]
    report = run_fixture_check(platform, "QP-RUN-1")
    assert platform.submitted == []
    assert platform.session_target() == approved
    assert report["verdict"]["ok"] is False
    assert report["verdict"]["state"] == "failed"
    assert "confirm_session" not in inspect.getsource(run_fixture_check)


def test_fixture_check_requires_one_verified_change() -> None:
    platform = arm(FakePlatform())
    run_id = "QP-RUN-AABBCCDD"
    platform.tokens = [
        token(FIXTURE_MARKER, y=40),
        token(run_id, y=80),
        token("Settings"),
        token("taps 0", y=120),
    ]

    def submit(window: Window, local_x: int, local_y: int, probe: object = None) -> None:
        platform.submitted.append((window.window_id, local_x, local_y))
        platform.tokens = [
            token(FIXTURE_MARKER, y=40),
            token(run_id, y=80),
            token("English Passed"),
            token("taps 1", y=120),
        ]
        if probe is not None:
            probe()  # type: ignore[operator]

    platform.submit_tap = submit  # type: ignore[method-assign]
    report = run_fixture_check(platform, run_id)
    assert platform.submitted == [(7, 100, 200)]
    assert report["marker_before"] is True
    assert report["marker_after"] is True
    assert report["run_id_before"] is True
    assert report["run_id_after"] is True
    assert report["submitted"] == 1
    assert report["verify"]["effect"] == "verified"
    assert report["verdict"] == {"ok": True, "state": "passed"}


def test_hardware_module_does_not_confirm_or_use_retry_safe() -> None:
    root = Path(__file__).resolve().parents[2]
    text = (root / "tests" / "hardware" / "test_opt_in.py").read_text(encoding="utf-8")
    assert "confirm_session" not in text
    assert "retry_safe" not in text
    page = (root / "tests" / "fixtures" / "synthetic_qa.html").read_text(encoding="utf-8")
    for phrase in (FIXTURE_MARKER, "English Passed", "한국어 확인 완료", "Working", "완료", "taps 0"):
        assert phrase in page
    assert page.count(">OK</button>") == 2


def test_hardware_only_mark_disables_the_unit_coverage_gate() -> None:
    from tests.conftest import pytest_configure

    class Options:
        markexpr = "hardware"
        no_cov = False
        cov_fail_under = 80

    class PluginOptions:
        no_cov = False
        cov_fail_under = 80

    class Plugin:
        def __init__(self) -> None:
            self.options = PluginOptions()
            self._disabled = False

    class Manager:
        def __init__(self) -> None:
            self.plugin = Plugin()

        def get_plugin(self, name: str) -> Plugin:
            assert name == "_cov"
            return self.plugin

    class Config:
        def __init__(self) -> None:
            self.option = Options()
            self.pluginmanager = Manager()

    config = Config()
    pytest_configure(config)
    assert config.option.no_cov is True
    assert config.option.cov_fail_under is None
    assert config.pluginmanager.plugin.options.cov_fail_under is None
    assert config.pluginmanager.plugin._disabled is True

    class Kept:
        markexpr = "not hardware"
        no_cov = False
        cov_fail_under = 80

    class KeptConfig:
        def __init__(self) -> None:
            self.option = Kept()
            self.pluginmanager = Manager()

    kept = KeptConfig()
    pytest_configure(kept)
    assert kept.option.no_cov is False
    assert kept.option.cov_fail_under == 80
    assert kept.pluginmanager.plugin._disabled is False


def test_platforms_share_the_doctor_input_predicate(tmp_path: Path) -> None:
    assert required_input_met(UnsupportedPlatform().input_checks()) is False
    readers = {
        "macos": lambda: "27.0",
        "arch": lambda: "arm64",
        "python": lambda: "3.12.0",
        "pyobjc_importable": lambda: True,
        "agent_desktop": lambda: True,
        "screen_capture": lambda: True,
        "post_event": lambda: True,
        "accessibility": lambda: False,
        "skylight_library_present": lambda: True,
        "mirror_process_running": lambda: True,
        "interpreter_stable": lambda: True,
        "pointer_hit_test": lambda: True,
        "hardware_verified": lambda: False,
    }
    services = MacServices(
        process_running=lambda: True,
        list_windows=lambda: [],
        permissions=lambda: Permissions(False, True, True),
        idle_seconds=lambda: 5,
        sample_focus=lambda: FocusSample(1, 1, 0, 0),
        recognize=lambda _window: [OcrToken("Settings", 1, 100, 200)],
        confirm_window=lambda _window: "confirmed",
        open_poster=lambda: None,
        lock=FileLock(tmp_path / "device.lock"),
        monotonic=lambda: 0,
        sleep=lambda _seconds: None,
        doctor_readers=lambda: readers,
        session_get=lambda: None,
        session_accept=lambda _window: None,
    )
    platform = MacPlatform(services)
    assert collect(readers)["input_ready"] is False
    assert required_input_met(platform.input_checks()) is False
    platform.clear_target()
    assert platform.session_block_reason(None) == "missing"
