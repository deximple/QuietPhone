"""Phase 4.3 regressions. Fixture taps must fail closed when the screen is not one reading."""

from tests.support import FakePlatform, arm, token

from quietphone.config import FIXTURE_MARKER
from quietphone.hardware_protocol import hardware_verdict, run_fixture_check
from quietphone.models import Window

RUN = "QP-RUN-AABBCCDD"
OTHER = "QP-RUN-BBBBBBBB"


def _ready(run_id: str = RUN, *, english: bool = False, taps: str = "taps 0") -> list:
    rows = [
        token(FIXTURE_MARKER, y=40),
        token(run_id, y=80),
        token("Settings"),
        token(taps, y=120),
    ]
    if english:
        rows.append(token("English Passed", y=160))
    return rows


def _passed(run_id: str = RUN, *, taps: str = "taps 1") -> list:
    rows = [
        token(FIXTURE_MARKER, y=40),
        token(run_id, y=80),
        token("English Passed"),
    ]
    if taps:
        rows.append(token(taps, y=120))
    return rows


def _script(platform: FakePlatform, screens: list[list]) -> None:
    cursor = {"n": 0}

    def recognize(window: Window) -> list:
        platform.recognize_calls += 1
        index = min(cursor["n"], len(screens) - 1)
        cursor["n"] += 1
        return list(screens[index])

    platform.recognize = recognize  # type: ignore[method-assign]


def _refused(platform: FakePlatform, run_id: str = RUN) -> dict:
    report = run_fixture_check(platform, run_id)
    assert platform.submitted == []
    assert report["verdict"]["ok"] is False
    return report


def test_screen_change_after_marker_lookups_submits_nothing() -> None:
    platform = arm(FakePlatform())
    _script(platform, [_ready(), _ready(), [token("Settings")]])
    report = _refused(platform)
    assert report["tap"]["code"] == "TARGET_CHANGED"


def test_second_reading_without_marker_submits_nothing() -> None:
    platform = arm(FakePlatform())
    faded = [token(RUN, y=80), token("Settings"), token("taps 0", y=120)]
    _script(platform, [_ready(), faded])
    report = _refused(platform)
    assert report["tap"]["code"] == "TARGET_CHANGED"


def test_settings_at_the_same_point_on_another_screen_submits_nothing() -> None:
    platform = arm(FakePlatform())
    _script(platform, [_ready(), _ready(), [token("Settings", x=100, y=200)]])
    report = _refused(platform)
    assert report["tap"]["code"] == "TARGET_CHANGED"
    assert platform.submitted == []


def test_marker_and_run_id_on_different_screens_submits_nothing() -> None:
    platform = arm(FakePlatform())
    marker_only = [token(FIXTURE_MARKER, y=40), token("Settings"), token("taps 0", y=120)]
    run_only = [token(RUN, y=80), token("Settings"), token("taps 0", y=120)]
    _script(platform, [marker_only, run_only])
    _refused(platform)


def test_run_id_must_be_exact_eight_hex_digits() -> None:
    platform = arm(FakePlatform())
    platform.tokens = _ready()
    _refused(platform, "QP-RUN-")
    platform.submitted.clear()
    platform.tokens = _ready("QP-RUN-AABBCCDDFF")
    _refused(platform, RUN)
    platform.submitted.clear()
    platform.tokens = _ready("QP-RUN-AABBCC")
    _refused(platform, "QP-RUN-AABBCC")
    platform.submitted.clear()
    platform.tokens = _ready(OTHER)
    _refused(platform, RUN)


def test_duplicate_or_uncertain_run_id_submits_nothing() -> None:
    platform = arm(FakePlatform())
    platform.tokens = _ready() + [token(RUN, x=60, y=90)]
    _refused(platform)
    platform.tokens = [
        token(FIXTURE_MARKER, y=40),
        token(RUN, y=80, confidence=0.9),
        token(RUN, x=60, y=90, confidence=0.2),
        token("Settings"),
        token("taps 0", y=120),
    ]
    _refused(platform)


def test_existing_success_text_submits_nothing() -> None:
    platform = arm(FakePlatform())
    platform.tokens = _ready(english=True)
    _refused(platform)


def test_initial_counter_other_than_zero_submits_nothing() -> None:
    platform = arm(FakePlatform())
    platform.tokens = _ready(taps="taps 2")
    _refused(platform)


def test_screen_counter_must_match_one_submission() -> None:
    platform = arm(FakePlatform())
    platform.tokens = _ready()

    def submit(window: Window, local_x: int, local_y: int, probe: object = None) -> None:
        platform.submitted.append((window.window_id, local_x, local_y))
        platform.tokens = _passed(taps="taps 2")
        if probe is not None:
            probe()  # type: ignore[operator]

    platform.submit_tap = submit  # type: ignore[method-assign]
    report = run_fixture_check(platform, RUN)
    assert len(platform.submitted) == 1
    assert report["verdict"]["ok"] is False

    platform = arm(FakePlatform())
    platform.tokens = _ready()

    def submit_ten(window: Window, local_x: int, local_y: int, probe: object = None) -> None:
        platform.submitted.append((window.window_id, local_x, local_y))
        platform.tokens = _passed(taps="taps 10")
        if probe is not None:
            probe()  # type: ignore[operator]

    platform.submit_tap = submit_ten  # type: ignore[method-assign]
    report = run_fixture_check(platform, RUN)
    assert report["verdict"]["ok"] is False

    platform = arm(FakePlatform())
    platform.tokens = _ready()

    def submit_missing(window: Window, local_x: int, local_y: int, probe: object = None) -> None:
        platform.submitted.append((window.window_id, local_x, local_y))
        platform.tokens = _passed(taps="")
        if probe is not None:
            probe()  # type: ignore[operator]

    platform.submit_tap = submit_missing  # type: ignore[method-assign]
    report = run_fixture_check(platform, RUN)
    assert report["verdict"]["ok"] is False


def test_delayed_screen_is_observed_without_a_second_tap() -> None:
    platform = arm(FakePlatform())
    after = {"n": 0}

    def recognize(window: Window) -> list:
        platform.recognize_calls += 1
        if not platform.submitted:
            return _ready()
        after["n"] += 1
        if after["n"] <= 3:
            return _ready()
        return _passed()

    def submit(window: Window, local_x: int, local_y: int, probe: object = None) -> None:
        platform.submitted.append((window.window_id, local_x, local_y))
        if probe is not None:
            probe()  # type: ignore[operator]

    platform.recognize = recognize  # type: ignore[method-assign]
    platform.submit_tap = submit  # type: ignore[method-assign]
    report = run_fixture_check(platform, RUN)
    assert platform.submitted == [(7, 100, 200)]
    assert report["verdict"] == {"ok": True, "state": "passed"}


def test_verdict_rejects_a_counter_the_program_did_not_check() -> None:
    focus = {
        "foreground_preserved": True,
        "keyboard_preserved": True,
        "pointer_unchanged_at_samples": True,
    }
    report = hardware_verdict(
        {
            "marker_before": True,
            "marker_after": True,
            "run_id_before": True,
            "run_id_after": True,
            "submitted": 1,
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
                "taps": 2,
            },
            "tap": {
                "ok": True,
                "delivery": "submitted",
                "effect": "unverified",
                "retry_safe": False,
                "focus": focus,
            },
            "verify": {"ok": True, "effect": "verified"},
        }
    )
    assert report["ok"] is False
    assert report["state"] == "failed"
