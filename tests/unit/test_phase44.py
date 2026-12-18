"""Phase 4.4. Parallel mode allows other Mac apps and blocks mirror conflicts."""

from tests.support import FakePlatform, arm, token

from quietphone.backends.locking import FileLock
from quietphone.backends.macos import MacPlatform, MacServices
from quietphone.backends.unsupported import UnsupportedPlatform
from quietphone.cli import main
from quietphone.config import FIXTURE_MARKER
from quietphone.errors import ACTIVITY_UNKNOWN
from quietphone.hardware_protocol import hardware_verdict, run_fixture_check
from quietphone.hit_test import interpret_window_number
from quietphone.models import FocusSample, Permissions, Window
from quietphone.reporting import exit_code
from quietphone.session import (
    _commit_gate,
    _observe_guard,
    _preface,
    _reread,
    capabilities,
    find_text,
    tap_text,
    verify_text,
    wait_for_text,
)

RUN = "QP-RUN-AABBCCDD"
OTHER = "QP-RUN-BBBBBBBB"


def _ready(run_id: str = RUN) -> list:
    return [
        token(FIXTURE_MARKER, y=40),
        token(run_id, y=80),
        token("Settings"),
        token("taps 0", y=120),
    ]


def _passed(run_id: str = RUN, *, english: str = "English Passed", confidence: float = 0.9) -> list:
    return [
        token(FIXTURE_MARKER, y=40),
        token(run_id, y=80),
        token(english, y=160, confidence=confidence),
        token("taps 1", y=120),
    ]


def _forbid_idle(platform: FakePlatform) -> None:
    def idle_seconds() -> float:
        raise AssertionError("parallel mode consulted global idle")

    platform.idle_seconds = idle_seconds  # type: ignore[method-assign]


def _parallel(idle: float = 0.0) -> FakePlatform:
    platform = arm(FakePlatform())
    platform.idle = idle
    platform.tokens = [token("Settings")]
    platform.pointer_window = 99
    return platform


def _post(platform: FakePlatform, after: list | None = None) -> None:
    def submit(window: Window, local_x: int, local_y: int, probe: object = None) -> None:
        platform.submitted.append((window.window_id, local_x, local_y))
        if after is not None:
            platform.tokens = list(after)
        if probe is not None:
            probe()  # type: ignore[operator]

    platform.submit_tap = submit  # type: ignore[method-assign]


def test_window_number_rejects_unusable_hits() -> None:
    assert interpret_window_number(99) == 99
    assert interpret_window_number(0) is None
    assert interpret_window_number(7) == 7
    assert interpret_window_number(-1) is None
    assert interpret_window_number(True) is None
    assert interpret_window_number(1.2) is None
    assert interpret_window_number(None) is None
    assert interpret_window_number(99) != 7


def test_parallel_allows_typing_pointer_scroll_and_app_switch() -> None:
    typing = _parallel()
    _forbid_idle(typing)
    assert tap_text(typing, "Settings", mode="parallel")["ok"] is True
    assert typing.submitted == [(7, 100, 200)]

    moving = _parallel()
    _forbid_idle(moving)
    step = {"n": 0}

    def sample_focus() -> FocusSample:
        step["n"] += 1
        return FocusSample(9, 9, 3 + step["n"], 3)

    moving.sample_focus = sample_focus  # type: ignore[method-assign]
    moved = tap_text(moving, "Settings", mode="parallel")
    assert moved["ok"] is True
    assert moved["focus"]["pointer_changed"] is True
    assert moved["focus"]["conflict_detected"] is False
    assert moved["focus"]["human_activity_observed"] is True
    assert moved["focus"]["automation_requested_activation"] is False
    assert moved["focus"]["automation_requested_pointer_movement"] is False
    assert moved["focus"]["input_target_verified"] is True
    assert moved["focus"]["attribution_unknown"] is False

    scrolling = _parallel()
    _forbid_idle(scrolling)
    scroll = {"n": 0}

    def scroll_focus() -> FocusSample:
        scroll["n"] += 1
        return FocusSample(8, 8, 40, 80 + scroll["n"])

    scrolling.sample_focus = scroll_focus  # type: ignore[method-assign]
    assert tap_text(scrolling, "Settings", mode="parallel")["ok"] is True

    switching = _parallel()
    _forbid_idle(switching)
    switching.sample_queue = [FocusSample(9, 9, 3, 3)]
    switching.sample_default = FocusSample(11, 11, 3, 3)
    switched = tap_text(switching, "Settings", mode="parallel")
    assert switched["ok"] is True
    assert switched["focus"]["foreground_changed"] is True
    assert switched["focus"]["conflict_detected"] is False
    assert switched["code"] is None


def test_parallel_allows_a_covered_mirror_and_another_display() -> None:
    covered = _parallel()
    _forbid_idle(covered)
    covered.sample_default = FocusSample(9, 9, 100, 200)
    covered.pointer_window = 55
    assert tap_text(covered, "Settings", mode="parallel")["ok"] is True
    assert covered.submitted == [(7, 100, 200)]

    other_display = _parallel()
    _forbid_idle(other_display)
    other_display.sample_default = FocusSample(9, 9, -1800, 400)
    other_display.pointer_window = 55
    assert tap_text(other_display, "Settings", mode="parallel")["ok"] is True


def test_parallel_reads_during_other_app_work() -> None:
    platform = _parallel()
    _forbid_idle(platform)
    assert find_text(platform, "Settings", mode="parallel")["ok"] is True
    assert verify_text(platform, "Settings", mode="parallel")["ok"] is True
    assert wait_for_text(platform, "Settings", 1, mode="parallel")["ok"] is True
    assert platform.submitted == []

    switching = _parallel()
    _forbid_idle(switching)
    switching.sample_default = FocusSample(11, 11, 30, 40)
    found = find_text(switching, "Settings", mode="parallel")
    assert found["ok"] is True
    assert found["delivery"] == "not_attempted"


def test_parallel_refuses_direct_mirror_interaction() -> None:
    pointed = _parallel()
    pointed.pointer_window = 7
    refused = tap_text(pointed, "Settings", mode="parallel")
    assert refused["code"] == "HUMAN_ACTIVE"
    assert pointed.submitted == []
    assert refused["focus"]["conflict_detected"] is True
    assert refused["focus"]["mirror_interaction_detected"] is True

    front = _parallel()
    front.sample_default = FocusSample(42, 9, 3, 3)
    assert tap_text(front, "Settings", mode="parallel")["code"] == "FOCUS_CHANGED"
    assert front.submitted == []

    keyboard = _parallel()
    keyboard.sample_default = FocusSample(9, 42, 3, 3)
    assert tap_text(keyboard, "Settings", mode="parallel")["code"] == "FOCUS_CHANGED"

    reading = _parallel()
    reading.sample_default = FocusSample(42, 9, 3, 3)
    assert find_text(reading, "Settings", mode="parallel")["code"] == "FOCUS_CHANGED"
    assert reading.recognize_calls == 0

    over_text = _parallel()
    over_text.pointer_window = 7
    assert find_text(over_text, "Settings", mode="parallel")["code"] == "HUMAN_ACTIVE"
    assert over_text.recognize_calls == 0


def test_parallel_refuses_geometry_and_target_changes() -> None:
    original = Window(42, 7, "QA Handset", 10, 20, 200, 500)
    for changed in (
        Window(42, 7, "QA Handset", 40, 20, 200, 500),
        Window(42, 7, "QA Handset", 10, 20, 180, 500),
        Window(42, 8, "QA Handset", 10, 20, 200, 500),
    ):
        platform = _parallel()
        platform.window_lists = [[original], [changed]]
        assert tap_text(platform, "Settings", mode="parallel")["code"] == "TARGET_CHANGED"
        assert platform.submitted == []

    epoch = _parallel()
    epoch.process_epoch += 1
    assert tap_text(epoch, "Settings", mode="parallel")["code"] == "DEVICE_IDENTITY_UNVERIFIED"
    assert epoch.submitted == []

    generation = _parallel()
    generation.mirror_generation += 1
    assert tap_text(generation, "Settings", mode="parallel")["code"] == "DEVICE_IDENTITY_UNVERIFIED"


def test_parallel_refuses_when_the_hit_cannot_be_trusted() -> None:
    unknown_hit = _parallel()
    unknown_hit.pointer_window = None
    assert tap_text(unknown_hit, "Settings", mode="parallel")["code"] == ACTIVITY_UNKNOWN
    assert unknown_hit.submitted == []

    unknown_focus = _parallel()
    unknown_focus.sample_default = FocusSample(0, 9, 3, 3)
    assert tap_text(unknown_focus, "Settings", mode="parallel")["code"] == ACTIVITY_UNKNOWN

    off_space = _parallel()
    off_space.on_screen = False
    assert tap_text(off_space, "Settings", mode="parallel")["code"] == ACTIVITY_UNKNOWN

    unseen = _parallel()
    unseen.on_screen = None
    assert tap_text(unseen, "Settings", mode="parallel")["code"] == ACTIVITY_UNKNOWN

    def explode() -> int:
        raise RuntimeError("hit test failed")

    raised = _parallel()
    raised.pointer_window_id = explode  # type: ignore[method-assign]
    assert tap_text(raised, "Settings", mode="parallel")["code"] == ACTIVITY_UNKNOWN
    assert raised.submitted == []

    def hide(_window: Window) -> bool:
        raise RuntimeError("window list failed")

    hidden = _parallel()
    hidden.mirror_on_screen = hide  # type: ignore[method-assign]
    assert tap_text(hidden, "Settings", mode="parallel")["code"] == ACTIVITY_UNKNOWN

    blind = _parallel()
    blind.hit_testing = False
    _forbid_idle(blind)
    assert tap_text(blind, "Settings", mode="parallel")["code"] == ACTIVITY_UNKNOWN
    assert find_text(blind, "Settings", mode="parallel")["code"] == ACTIVITY_UNKNOWN
    assert tap_text(UnsupportedPlatform(), "Settings", mode="parallel")["code"] == ACTIVITY_UNKNOWN
    host = UnsupportedPlatform()
    assert host.hit_testing_available() is False
    assert host.pointer_window_id() is None
    assert host.mirror_on_screen(Window(1, 2, "", 0, 0, 1, 1)) is None


def test_parallel_keeps_a_conflict_and_yields_during_delivery() -> None:
    sticky = _parallel()
    seen = {"n": 0}

    def pointer_window_id() -> int:
        seen["n"] += 1
        return 7 if seen["n"] == 1 else 99

    sticky.pointer_window_id = pointer_window_id  # type: ignore[method-assign]
    assert tap_text(sticky, "Settings", mode="parallel")["code"] == "HUMAN_ACTIVE"
    assert sticky.submitted == []

    entered = _parallel()
    calls = {"n": 0}

    def later_hit() -> int:
        calls["n"] += 1
        return 7 if calls["n"] >= 8 else 99

    entered.pointer_window_id = later_hit  # type: ignore[method-assign]
    assert tap_text(entered, "Settings", mode="parallel")["code"] == "HUMAN_ACTIVE"
    assert entered.submitted == []

    inflight = _parallel()
    samples = {"n": 0}

    def sample_focus() -> FocusSample:
        samples["n"] += 1
        if samples["n"] >= 9:
            return FocusSample(9, 42, 3, 3)
        return FocusSample(9, 9, 3, 3)

    inflight.sample_focus = sample_focus  # type: ignore[method-assign]
    delivered = tap_text(inflight, "Settings", mode="parallel")
    assert delivered["code"] == "DELIVERY_UNKNOWN"
    assert delivered["delivery"] == "unknown"
    assert inflight.submitted == [(7, 100, 200)]

    after = _parallel()

    def submit(window: Window, local_x: int, local_y: int, probe: object = None) -> None:
        after.submitted.append((window.window_id, local_x, local_y))
        if probe is not None:
            probe()  # type: ignore[operator]
        after.pointer_window = 7

    after.submit_tap = submit  # type: ignore[method-assign]
    late = tap_text(after, "Settings", mode="parallel")
    assert late["code"] == "DELIVERY_UNKNOWN"
    assert after.submitted == [(7, 100, 200)]


def test_parallel_keeps_session_sensitive_and_lock_gates() -> None:
    sensitive = _parallel()
    sensitive.tokens = [token("Settings"), token("password")]
    assert tap_text(sensitive, "Settings", mode="parallel")["code"] == "SENSITIVE_SCREEN"
    assert sensitive.submitted == []

    unconfirmed = FakePlatform()
    unconfirmed.confirmation = "unavailable"
    unconfirmed.tokens = [token("Settings")]
    assert tap_text(unconfirmed, "Settings", mode="parallel")["code"] == "DEVICE_IDENTITY_UNVERIFIED"

    unsigned = FakePlatform()
    unsigned.tokens = [token("Settings")]
    assert tap_text(unsigned, "Settings", mode="parallel")["code"] == "DEVICE_IDENTITY_UNVERIFIED"

    busy = _parallel()
    busy.busy = True
    assert tap_text(busy, "Settings", mode="parallel")["code"] == "DEVICE_BUSY"
    assert busy.submitted == []


def test_strict_mode_still_yields_to_global_activity() -> None:
    platform = _parallel()
    platform.pointer_window = 99
    assert tap_text(platform, "Settings", mode="strict")["code"] == "HUMAN_ACTIVE"
    assert platform.submitted == []
    assert tap_text(platform, "Settings")["code"] == "HUMAN_ACTIVE"
    assert find_text(platform, "Settings")["code"] == "HUMAN_ACTIVE"

    quiet = arm(FakePlatform())
    quiet.tokens = [token("Settings")]
    assert tap_text(quiet, "Settings")["ok"] is True
    assert quiet.submitted == [(7, 100, 200)]


def test_two_run_ids_on_one_screen_submit_nothing() -> None:
    both = arm(FakePlatform())
    both.tokens = _ready() + [token(OTHER, x=60, y=90)]
    report = run_fixture_check(both, RUN)
    assert both.submitted == []
    assert report["verdict"]["ok"] is False

    faint = arm(FakePlatform())
    faint.tokens = _ready() + [token(OTHER, x=60, y=90, confidence=0.2)]
    assert run_fixture_check(faint, RUN)["submitted"] == 0
    assert faint.submitted == []


def test_focus_or_expiry_during_the_last_ocr_submits_nothing() -> None:
    focused = arm(FakePlatform())
    focused.tokens = _ready()

    def recognize_focus(window: Window) -> list:
        focused.recognize_calls += 1
        if focused.recognize_calls >= 3:
            focused.sample_default = FocusSample(42, 9, 3, 3)
        return list(focused.tokens)

    focused.recognize = recognize_focus  # type: ignore[method-assign]
    report = run_fixture_check(focused, RUN)
    assert focused.submitted == []
    assert report["tap"]["code"] == "FOCUS_CHANGED"
    assert report["tap"]["delivery"] != "unknown"

    expired = arm(FakePlatform())
    expired.tokens = _ready()

    def recognize_expiry(window: Window) -> list:
        expired.recognize_calls += 1
        if expired.recognize_calls >= 3:
            expired.now = 900
        return list(expired.tokens)

    expired.recognize = recognize_expiry  # type: ignore[method-assign]
    report = run_fixture_check(expired, RUN)
    assert expired.submitted == []
    assert report["tap"]["code"] == "DEVICE_IDENTITY_UNVERIFIED"
    assert report["verdict"]["ok"] is False
    assert report["verdict"]["state"] != "passed"


def test_uncertain_success_text_does_not_pass_the_verdict() -> None:
    faint = arm(FakePlatform())
    _post(faint, _passed(confidence=0.2))
    faint.tokens = _ready()
    faint_report = run_fixture_check(faint, RUN)
    assert faint.submitted == [(7, 100, 200)]
    assert faint_report["verify"]["effect"] == "contradicted"
    assert faint_report["verdict"]["ok"] is False
    assert faint_report["verdict"]["state"] != "passed"

    doubled = arm(FakePlatform())
    _post(doubled, _passed() + [token("English Passed", x=40, y=180)])
    doubled.tokens = _ready()
    doubled_report = run_fixture_check(doubled, RUN)
    assert doubled_report["verify"]["effect"] == "contradicted"
    assert doubled_report["verdict"]["state"] == "failed"

    contradicted = hardware_verdict(
        {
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
                "english_passed_sure": True,
                "english_passed_count": 1,
                "taps": 1,
            },
            "submitted": 1,
            "tap": {"ok": True, "delivery": "submitted", "focus": {"conflict_detected": False}},
            "verify": {"ok": False, "effect": "contradicted"},
        }
    )
    assert contradicted["ok"] is False
    assert contradicted["state"] != "passed"


def test_parallel_pointer_motion_can_still_pass_a_fixture() -> None:
    platform = arm(FakePlatform())
    _forbid_idle(platform)
    step = {"n": 0}

    def sample_focus() -> FocusSample:
        step["n"] += 1
        return FocusSample(9, 9, 20 + step["n"], 30)

    platform.sample_focus = sample_focus  # type: ignore[method-assign]

    def recognize(window: Window) -> list:
        platform.recognize_calls += 1
        if platform.submitted:
            return _passed()
        return _ready()

    platform.recognize = recognize  # type: ignore[method-assign]
    _post(platform)
    report = run_fixture_check(platform, RUN, mode="parallel")
    assert report["tap"]["focus"]["pointer_changed"] is True
    assert report["tap"]["focus"]["conflict_detected"] is False
    assert report["verdict"] == {"ok": True, "state": "passed"}

    built = hardware_verdict(
        {
            "before": {"marker": True, "run_id": True, "settings": True, "english_passed": False, "taps": 0},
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
                "focus": {
                    "pointer_changed": True,
                    "foreground_changed": True,
                    "conflict_detected": False,
                },
            },
            "verify": {"ok": True, "effect": "verified"},
        }
    )
    assert built == {"ok": True, "state": "passed"}


def test_parallel_helpers_refuse_without_a_watch() -> None:
    platform = _parallel()
    _window, _sample, failed = _preface(platform, "tap", needs_input=True, mode="parallel", watch=None)
    assert failed is not None
    assert failed["code"] == ACTIVITY_UNKNOWN
    reread = _reread(platform, platform.windows[0], "tap", platform.sample_default, mode="parallel")
    assert reread is not None and reread["code"] == ACTIVITY_UNKNOWN
    guard = _observe_guard(
        platform, platform.sample_default, platform.windows[0], "tap", [], mode="parallel"
    )
    assert guard is not None and guard["code"] == ACTIVITY_UNKNOWN
    commit = _commit_gate(platform, platform.windows[0], platform.sample_default, "tap", "parallel", None)
    assert commit is not None and commit["code"] == ACTIVITY_UNKNOWN
    assert tap_text(platform, "Settings", mode="sideways")["code"] == "USAGE"
    assert exit_code({"ok": False, "code": ACTIVITY_UNKNOWN}) == 6


def test_capabilities_and_cli_keep_strict_as_the_default(capsys) -> None:
    report = capabilities()
    assert report["data"]["modes"] == {"default": "strict", "parallel": "experimental"}
    assert "mirror foreground or keyboard focus" in report["data"]["parallel_blocks"]

    platform = _parallel()
    assert main(["tap", "--text", "Settings", "--mode", "parallel", "--json"], platform=platform) == 0
    payload_out = capsys.readouterr().out
    assert '"mode": "parallel"' in payload_out
    platform.submitted.clear()
    assert main(["tap", "--text", "Settings", "--json"], platform=platform) == 3
    assert main(["find", "Settings", "--mode", "nope", "--json"], platform=platform) == 2


def test_mac_platform_delegates_hit_testing(tmp_path) -> None:
    window = Window(4, 8, "QA Handset", 0, 0, 200, 500)
    services = MacServices(
        process_running=lambda: True,
        list_windows=lambda: [window],
        permissions=lambda: Permissions(True, True, True),
        idle_seconds=lambda: 5,
        sample_focus=lambda: FocusSample(1, 1, 0, 0),
        recognize=lambda _window: [],
        confirm_window=lambda _window: "confirmed",
        open_poster=lambda: None,
        lock=FileLock(tmp_path / "device.lock"),
        monotonic=lambda: 0,
        sleep=lambda _seconds: None,
        doctor_readers=lambda: {},
        session_get=lambda: None,
        session_accept=lambda _window: None,
        pointer_window_id=lambda: 4,
        hit_testing_available=lambda: True,
        mirror_on_screen=lambda item: item.window_id == 8,
    )
    platform = MacPlatform(services)
    assert platform.hit_testing_available() is True
    assert platform.pointer_window_id() == 4
    assert platform.mirror_on_screen(window) is True
