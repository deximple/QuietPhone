"""Regression tests for Phase 4.1. These failed before the input gates existed."""

from tests.support import FakePlatform, arm, token

from quietphone.hardware_protocol import run_synthetic_cases
from quietphone.hostfacts import collect
from quietphone.install_check import interpreter_is_stable
from quietphone.models import FocusSample, Window
from quietphone.session import confirm_session, status, tap_text
from quietphone.session_store import SessionStore


def _handset(**kwargs: object) -> Window:
    values: dict[str, object] = {
        "pid": 42,
        "window_id": 7,
        "title": "",
        "x": 10,
        "y": 20,
        "width": 200,
        "height": 500,
    }
    values.update(kwargs)
    return Window(**values)  # type: ignore[arg-type]


def test_blank_title_and_unverified_model_do_not_submit() -> None:
    platform = FakePlatform()
    platform.windows = [_handset()]
    platform.tokens = [token("Settings")]
    result = tap_text(platform, "Settings")
    assert result["delivery"] != "submitted"
    assert result["code"] == "DEVICE_IDENTITY_UNVERIFIED"
    assert platform.submitted == []
    report = status(platform, show_title=False)
    assert report["data"]["device_model"] == "unverified"
    assert report["data"]["device_identity"] == "unverified"
    assert report["data"]["window_identity"] == "unique"


def test_unavailable_window_confirmation_blocks_input() -> None:
    platform = FakePlatform()
    platform.confirmation = "unavailable"
    platform.tokens = [token("Settings")]
    result = tap_text(platform, "Settings")
    assert result["code"] == "DEVICE_IDENTITY_UNVERIFIED"
    assert platform.submitted == []
    assert platform.recognize_calls == 0


def test_window_title_is_not_a_device_model() -> None:
    platform = FakePlatform()
    platform.windows = [_handset(title="iPhone 17 Pro")]
    platform.tokens = [token("Settings")]
    result = tap_text(platform, "Settings")
    assert result["code"] == "DEVICE_IDENTITY_UNVERIFIED"
    assert platform.submitted == []
    report = status(platform, show_title=True)
    assert report["data"]["device_model"] == "unverified"
    assert report["data"]["title"] == "iPhone 17 Pro"


def test_doctor_is_not_input_ready_without_required_dependencies() -> None:
    report = collect(
        {
            "macos": lambda: "27.0",
            "arch": lambda: "arm64",
            "python": lambda: "3.12.0",
            "pyobjc_importable": lambda: True,
            "agent_desktop": lambda: False,
            "screen_capture": lambda: True,
            "post_event": lambda: True,
            "accessibility": lambda: True,
            "skylight_library_present": lambda: False,
            "mirror_process_running": lambda: False,
            "interpreter": lambda: "/tmp/uv-quietphone-pythons/bin/python",
        }
    )
    assert report["observation_ready"] is False
    assert report["input_ready"] is False
    assert report["device_verified"] is False
    assert report["ready"] is False
    assert "skylight_library_present" in report["dependencies"]["required_for_input"]
    assert report["dependencies"]["required_for_input"]["agent_desktop_on_path"] is False


def test_stale_ocr_before_submit_is_target_changed() -> None:
    platform = arm(FakePlatform())
    platform.tokens = [token("Settings", x=100, y=200)]

    def recognize(window: Window) -> list:
        platform.recognize_calls += 1
        if platform.recognize_calls == 1:
            return [token("Settings", x=100, y=200)]
        return [token("Settings", x=140, y=200)]

    platform.recognize = recognize  # type: ignore[method-assign]
    result = tap_text(platform, "Settings")
    assert result["code"] == "TARGET_CHANGED"
    assert platform.submitted == []
    assert platform.recognize_calls >= 2


def test_focus_change_during_delivery_is_not_retried() -> None:
    platform = arm(FakePlatform())
    platform.tokens = [token("Settings")]

    def sample_focus() -> FocusSample:
        if platform.submitted:
            return FocusSample(9, 9, 80, 3)
        return FocusSample(9, 9, 3, 3)

    platform.sample_focus = sample_focus  # type: ignore[method-assign]
    result = tap_text(platform, "Settings", mode="strict")
    assert result["code"] == "DELIVERY_UNKNOWN"
    assert result["delivery"] == "unknown"
    assert result["retry_safe"] is False
    assert platform.submitted == [(7, 100, 200)]


def test_session_confirm_allows_one_tap_without_naming_a_model(tmp_path) -> None:
    platform = FakePlatform()
    platform.tokens = [token("Settings")]
    refused = tap_text(platform, "Settings")
    assert refused["code"] == "DEVICE_IDENTITY_UNVERIFIED"
    confirmed = confirm_session(platform)
    assert confirmed["data"]["device_model"] == "unverified"
    assert confirmed["data"]["device_identity"] == "session_confirmed"
    result = tap_text(platform, "Settings")
    assert result["delivery"] == "submitted"
    assert result["data"]["label"] == "Settings"
    store = SessionStore(tmp_path / "session-target.json")
    store.accept(
        _handset(title="ignored model text"),
        process_epoch=1.0,
        mirror_generation=1,
        expires_at=1_000_000.0,
    )
    stored = store.path.read_text(encoding="utf-8")
    assert "title" not in stored
    assert "process_epoch" in stored
    assert interpreter_is_stable("/opt/quietphone/bin/python") is True
    assert interpreter_is_stable("/tmp/uv-quietphone-pythons/bin/python") is False


def test_synthetic_protocol_covers_duplicates_and_intervention() -> None:
    platform = FakePlatform()
    platform.tokens = [token("Settings"), token("OK", x=40), token("OK", x=120, y=220)]
    results = run_synthetic_cases(
        platform,
        [
            {"name": "confirm", "action": "confirm"},
            {"name": "duplicate", "action": "tap", "text": "OK"},
            {"name": "english", "action": "tap", "text": "Settings"},
        ],
    )
    assert results[0]["result"]["ok"] is True
    assert results[1]["result"]["code"] == "TARGET_AMBIGUOUS"
    assert results[2]["result"]["delivery"] == "submitted"
    platform.idle = 0.1
    blocked = tap_text(platform, "Settings", mode="strict")
    assert blocked["code"] == "HUMAN_ACTIVE"
    assert len(platform.submitted) == 1
