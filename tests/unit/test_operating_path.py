"""The production CLI, MacPlatform, FileLock, SessionStore, and record encoder, run unmodified.

Only the operating-system boundary is simulated. A small world model owns the phone screen, so
what the phone did stays separate from what the program claims. Nothing here touches a desktop.
"""

import io
import json
import struct
import subprocess
import sys
from contextlib import redirect_stdout
from threading import Event, get_ident

import pytest

from quietphone import cli
from quietphone.backends.locking import FileLock
from quietphone.backends.macos import MacPlatform, MacServices
from quietphone.backends.skylight import RecordPoster
from quietphone.backends.watching import run_watched
from quietphone.hardware_protocol import public_hardware_record, run_fixture_check
from quietphone.models import FocusSample, OcrToken, Permissions, Window
from quietphone.session_store import SessionStore

MIRROR_PID, MIRROR_WID, EDITOR_WID = 582, 271, 7225
RUN = "QP-RUN-1A2B3C4D"


def tok(text, x=190, y=300, conf=1.0):
    return OcrToken(text, conf, x, y)


class World(RecordPoster):
    """Simulated Mac and phone. Every OS read advances `tick` and fires scheduled events."""

    def __init__(self, tmp_path, *, window=None):
        self.window = window or Window(MIRROR_PID, MIRROR_WID, "iPhone Mirroring", 83, 169, 391, 862)
        self.windows = [self.window]
        self.focus = FocusSample(9, 9, 1400, 900)
        self.hit = EDITOR_WID
        self.visible = True
        self.idle = 10.0
        self.now = 1_000_000.0
        self.epoch, self.generation = 5.0, 5
        self.screen = [tok("Settings")]
        self.records = []  # positioned presses: these are what can touch the phone
        self.sent = []  # every record, as (kind, app state or None, has no location)
        self.pressed_at = []
        self.reads = []
        self.hooks = {}
        self.on_tap = None
        self.poster_status = {}
        self.confirm = lambda window: "confirmed"
        self.ocr_seconds = 0.4
        self.real_time = False
        self.store = SessionStore(tmp_path / "QuietPhone" / "session-target.json")
        self.lock = FileLock(tmp_path / "QuietPhone" / "device.lock")
        self.platform = MacPlatform(self._services())

    # --- OS boundary -------------------------------------------------
    def _read(self, name):
        self.reads.append(name)
        for key in (name, (name, self.reads.count(name))):
            hook = self.hooks.get(key)
            if hook:
                hook(self)

    def _services(self):
        def call(name, value):
            def inner(*_args):
                self._read(name)
                return value()
            return inner

        def recognize(_window):
            self._read("ocr_start")
            self.now += self.ocr_seconds
            shot = list(self.screen)
            self._read("ocr_end")
            return shot

        def sleep(seconds):
            self.now += seconds
            self._read("sleep")

        def confirm(window):
            self._read("confirm")
            return self.confirm(window)

        return MacServices(
            process_running=lambda: bool(self.windows),
            list_windows=call("windows", lambda: list(self.windows)),
            permissions=lambda: Permissions(True, True, True),
            idle_seconds=call("idle", lambda: self.idle),
            sample_focus=call("focus", lambda: self.focus),
            recognize=recognize,
            confirm_window=confirm,
            open_poster=lambda: self,
            lock=self.lock,
            monotonic=lambda: self.now,
            sleep=sleep,
            doctor_readers=lambda: {k: (lambda v=v: v) for k, v in {
                "macos": "27.2.1", "arch": "arm64", "python": "3.12.13", "pyobjc_importable": True,
                "agent_desktop": True, "screen_capture": True, "post_event": True, "accessibility": True,
                "skylight_library_present": True, "mirror_process_running": True, "interpreter_stable": True,
                "pointer_hit_test": True}.items()},
            session_get=lambda: self.store.geometry_if_current(process_epoch=self.epoch, mirror_generation=self.generation, now=self.now),
            session_accept=lambda w: self.store.accept(w, process_epoch=self.epoch, mirror_generation=self.generation, expires_at=self.now + 900),
            session_clear=self.store.clear,
            session_reason=lambda w: self.store.reason(process_epoch=self.epoch, mirror_generation=self.generation, now=self.now, window=w),
            pointer_window_id=call("hit", lambda: self.hit),
            hit_testing_available=lambda: True,
            mirror_on_screen=lambda _w: self.visible,
            while_busy=self._while_busy,
        )

    def _while_busy(self, work, tick):
        return run_watched(work, tick) if self.real_time else work()

    # --- record poster -----------------------------------------------
    def process_serial(self, pid):
        self.serial_pid = pid
        return pid

    def post_record(self, serial, record):
        kind = record[8]
        blank = bytes(record[0x20:0x30]) == b"\xff" * 16
        self.sent.append((kind, record[0x8A] if kind == 13 else None, blank))
        if kind == 13 or blank:
            if "prepare" in self.poster_status:
                raise self.poster_status["prepare"]
            return
        self.records.append((serial, kind, struct.unpack_from("<I", record, 0x3C)[0],
                             struct.unpack_from("<dd", record, 0x10), struct.unpack_from("<dd", record, 0x20)))
        self.pressed_at.append(self.now)
        if kind in self.poster_status:
            raise self.poster_status[kind]
        if kind == 2 and self.on_tap:
            self.on_tap(self)

    # --- driving the real CLI ------------------------------------------
    def run(self, *argv):
        out = io.StringIO()
        with redirect_stdout(out):
            code = cli.main([*argv, "--json"], platform=self.platform)
        return json.loads(out.getvalue()), code

    def armed(self):
        result, _ = self.run("session", "confirm")
        assert result["ok"]
        self.reads.clear()
        return self

    @property
    def kinds(self):
        return [r[1] for r in self.records]


@pytest.fixture
def world(tmp_path):
    return World(tmp_path).armed()


def busy_mac(w):
    """The person types, moves, and switches apps at every single observation."""
    n = len(w.reads)
    w.idle = 0.0
    w.focus = FocusSample(100 + n % 5, 100 + n % 5, 1000 + n, 700 - n)
    w.hit = EDITOR_WID + n % 4


# ---------------------------------------------------------------- A. other apps in use
@pytest.mark.parametrize("command", [("find", "Settings"), ("verify", "--text", "Settings"), ("wait", "--text", "Settings")])
def test_parallel_observation_while_the_person_works(world, command):
    world.hooks["focus"] = busy_mac
    result, code = world.run(*command, "--mode", "parallel")
    assert (result["ok"], code, world.records) == (True, 0, [])


def test_parallel_tap_while_the_person_works_posts_one_pair_to_the_approved_window(world):
    world.hooks["focus"] = busy_mac
    result, _ = world.run("tap", "--text", "Settings", "--mode", "parallel")
    assert result["ok"] and result["delivery"] == "submitted"
    assert world.kinds == [1, 2]
    assert {(r[0], r[2], r[3], r[4]) for r in world.records} == {(MIRROR_PID, MIRROR_WID, (273.0, 469.0), (190.0, 300.0))}
    assert result["focus"]["human_activity_observed"] and not result["focus"]["conflict_detected"]


def test_strict_never_taps_while_the_person_works(world):
    world.idle = 0.2
    result, _ = world.run("tap", "--text", "Settings", "--mode", "strict")
    assert result["code"] == "HUMAN_ACTIVE" and world.records == []


# ---------------------------------------------------------------- B. the person takes the phone
def total_hits(tmp_path):
    w = World(tmp_path / "count").armed()
    w.run("tap", "--text", "Settings", "--mode", "parallel")
    return w.reads.count("hit"), w.reads.count("focus")


@pytest.mark.parametrize("kind", ["pointer", "front", "keyboard"])
def test_a_one_sample_conflict_at_every_position_is_never_reported_as_success(tmp_path, kind):
    hits, samples = total_hits(tmp_path)
    for index in range(1, (hits if kind == "pointer" else samples) + 1):
        w = World(tmp_path / f"{kind}{index}").armed()
        def seize(world):
            if kind == "pointer":
                world.hit = MIRROR_WID
            else:
                world.focus = FocusSample(MIRROR_PID if kind == "front" else 9, MIRROR_PID if kind == "keyboard" else 9, 1400, 900)
        def release(world):
            world.hit, world.focus = EDITOR_WID, FocusSample(9, 9, 1400, 900)
        name = "hit" if kind == "pointer" else "focus"
        w.hooks[(name, index)] = seize
        w.hooks[(name, index + 1)] = release
        result, _ = w.run("tap", "--text", "Settings", "--mode", "parallel")
        assert not result["ok"], (kind, index)
        assert w.kinds in ([], [1, 2]), (kind, index)
        assert (result["delivery"] == "unknown") == bool(w.records), (kind, index, result["delivery"])


@pytest.mark.parametrize("slow_call", ["ocr_start", "confirm"])
def test_parallel_notices_a_person_who_uses_the_phone_during_a_slow_call(world, slow_call):
    """The pointer is on the mirror only while one blocking call runs, and has left when it returns."""
    world.real_time = True
    sampled = Event()
    hit = world.platform.pointer_window_id

    def observed_hit():
        value = hit()
        if value == MIRROR_WID:
            sampled.set()
        return value

    def visit(w):
        w.hit = MIRROR_WID
        assert sampled.wait(timeout=5), "no pointer sample during the blocking call"
        w.hit = EDITOR_WID

    world.platform.pointer_window_id = observed_hit
    world.hooks[(slow_call, 1)] = visit
    result, _ = world.run("tap", "--text", "Settings", "--mode", "parallel")
    assert result["code"] == "HUMAN_ACTIVE" and world.records == []


def test_watching_a_slow_call_returns_its_result_and_its_error():
    # Let two actual samples complete. A fixed sleep races the CI scheduler.
    caller = get_ident()
    sampled = Event()
    ticks = []

    def work():
        assert get_ident() != caller
        assert sampled.wait(timeout=5), "no repeated sampling during the blocking call"
        return "done"

    def tick():
        ticks.append(get_ident())
        if len(ticks) == 2:
            sampled.set()

    assert run_watched(work, tick) == "done"
    assert len(ticks) >= 2 and set(ticks) == {caller}
    with pytest.raises(OSError):
        run_watched(lambda: (_ for _ in ()).throw(OSError("x")), lambda: None)


def test_hit_zero_is_not_accepted_when_a_window_is_known_to_be_there(world):
    """AppKit answers 0 for every point when the process has no shared application."""
    world.focus = FocusSample(9, 9, 83 + 190, 169 + 400)
    world.hit = 0
    result, _ = world.run("tap", "--text", "Settings", "--mode", "parallel")
    assert not result["ok"] and world.records == []


def test_strict_stops_when_the_pointer_rests_on_the_phone(world):
    """README drawing: 'user points at the phone window -> both modes stop and do not tap'."""
    world.focus = FocusSample(9, 9, 83 + 190, 169 + 400)
    world.hit = MIRROR_WID
    result, _ = world.run("tap", "--text", "Settings", "--mode", "strict")
    assert not result["ok"] and world.records == []


# ---------------------------------------------------------------- C. windows, displays, hit-test failures
def test_negative_display_coordinates_reach_the_record(tmp_path):
    w = World(tmp_path, window=Window(MIRROR_PID, MIRROR_WID, "iPhone Mirroring", -1800.5, -1300, 391, 862)).armed()
    result, _ = w.run("tap", "--text", "Settings", "--mode", "parallel")
    assert result["ok"] and w.records[0][3] == (-1610.5, -1000.0) and w.records[0][4] == (190.0, 300.0)


@pytest.mark.parametrize("bad", [None, "raise"])
def test_hit_test_failure_refuses(world, bad):
    if bad is None:
        world.hit = None
    else:
        def boom(_w):
            raise RuntimeError("window server")
        world.hooks["hit"] = boom
    result, _ = world.run("tap", "--text", "Settings", "--mode", "parallel")
    assert result["code"] == "ACTIVITY_UNKNOWN" and world.records == []


def test_a_window_change_at_every_lookup_never_posts_to_the_wrong_window(tmp_path):
    probe = World(tmp_path / "n").armed()
    probe.run("tap", "--text", "Settings", "--mode", "parallel")
    moved = [Window(MIRROR_PID, MIRROR_WID, "iPhone Mirroring", 500, 169, 391, 862)]
    replaced = [Window(MIRROR_PID, 999, "iPhone Mirroring", 83, 169, 391, 862)]
    for label, after in (("moved", moved), ("replaced", replaced), ("gone", []), ("two", [probe.window, replaced[0]])):
        for index in range(1, probe.reads.count("windows") + 1):
            w = World(tmp_path / f"{label}{index}").armed()
            kinds_at_change = []

            def change(world):
                kinds_at_change.extend(world.kinds)
                world.windows = after

            w.hooks[("windows", index)] = change
            result, _ = w.run("tap", "--text", "Settings", "--mode", "parallel")
            assert not result["ok"], (label, index)
            if kinds_at_change:
                assert w.kinds == [1, 2] and result["delivery"] == "unknown"
                assert not result["retry_safe"]
            else:
                assert not w.records, (label, index)


# ---------------------------------------------------------------- D. labels and OCR
@pytest.mark.parametrize("second", [[tok("Settings", y=340)], [], [tok("Settings"), tok("Settings", y=500)], [tok("Settings"), tok("암호 입력", y=100)]])
def test_screen_change_between_readings_posts_nothing(world, second):
    world.hooks[("ocr_start", 2)] = lambda w: setattr(w, "screen", second)
    result, _ = world.run("tap", "--text", "Settings", "--mode", "parallel")
    assert not result["ok"] and world.records == []


@pytest.mark.parametrize("query,only_visible", [("OK", "Book now"), ("Allow", "Don't Allow"), ("허용", "허용 안 함"), ("Settings", "Settings and more"), ("Delete", "Don't Delete"), ("Pay", "Repay all")])
def test_a_label_inside_a_different_label_is_not_tapped(world, query, only_visible):
    world.screen = [tok(only_visible)]
    result, _ = world.run("tap", "--text", query, "--mode", "parallel")
    assert not result["ok"] and world.records == [], f"asked for {query!r}, tapped {only_visible!r}"


def test_a_blurry_duplicate_still_makes_the_label_ambiguous(world):
    world.screen = [tok("Settings", y=300), tok("Settings", y=600, conf=0.45)]
    result, _ = world.run("tap", "--text", "Settings", "--mode", "parallel")
    assert not result["ok"] and world.records == []


@pytest.mark.parametrize("text", ["Connection Paused", "Connection Interrupted", "연결 일시 정지", "Enter PIN", "Use your passkey", "Confirm Payment", "보안코드", "계좌번호", "송금하기", "OTP 입력"])
def test_paused_or_sensitive_screens_refuse_a_tap(world, text):
    world.screen = [tok("Settings"), tok(text, y=120)]
    result, _ = world.run("tap", "--text", "Settings", "--mode", "parallel")
    assert not result["ok"] and world.records == []


def test_an_empty_reading_is_not_a_successful_search(world):
    world.screen = []
    result, _ = world.run("find", "Settings", "--mode", "parallel")
    assert not result["ok"]


# ---------------------------------------------------------------- E. approval and its file
def test_approval_expiring_at_every_clock_step_never_posts(tmp_path):
    for start in (899.9, 899.5, 899.1, 899.0, 898.9):
        w = World(tmp_path / str(start)).armed()
        w.now += start
        result, _ = w.run("tap", "--text", "Settings", "--mode", "parallel")
        assert all(at < 1_000_000.0 + 900 for at in w.pressed_at), (start, w.pressed_at)
        assert result["ok"] == bool(w.records)


CORRUPT = ["", "{", "[]", "null", "7", '"x"', "{}", '{"pid": true}', "\x00\x01", '{"pid": Infinity}', '{"pid": 1e999}', '{"pid": NaN}']


@pytest.mark.parametrize("body", CORRUPT)
def test_corrupt_session_file_is_a_structured_refusal(world, body):
    world.store.path.write_text(body, encoding="utf-8")
    result, _ = world.run("tap", "--text", "Settings", "--mode", "parallel")
    assert result["code"] == "DEVICE_IDENTITY_UNVERIFIED" and world.records == []


@pytest.mark.parametrize("expiry", ["Infinity", "NaN", "99999999999"])
def test_an_approval_cannot_outlive_the_documented_fifteen_minutes(world, expiry):
    record = json.loads(world.store.path.read_text())
    body = json.dumps({**record, "expires_at": 0}).replace('"expires_at": 0', f'"expires_at": {expiry}')
    world.store.path.write_text(body)
    world.now += 86_400
    result, _ = world.run("tap", "--text", "Settings", "--mode", "parallel")
    assert not result["ok"] and world.records == []


# ---------------------------------------------------------------- F. delivery and the output contract
@pytest.mark.parametrize("mode", ["strict", "parallel"])
@pytest.mark.parametrize("where", ["focus", "hit"])
def test_a_crash_after_the_post_still_reports_that_input_was_sent(tmp_path, mode, where):
    """An agent that sees a traceback and no JSON has no way to know a tap already happened."""
    w = World(tmp_path).armed()
    def after_post(world):
        if 2 in world.kinds:
            raise OSError("window server went away")
    w.hooks[where] = after_post
    result, _ = w.run("tap", "--text", "Settings", "--mode", mode)
    assert w.kinds == [1, 2] and result["delivery"] == "unknown"
    assert not result["retry_safe"]


@pytest.mark.parametrize("error", [subprocess.TimeoutExpired("agent-desktop", 8), OSError("exec format error")])
def test_agent_desktop_failure_is_a_structured_refusal(world, error):
    def fail(_window):
        raise error
    world.confirm = fail
    result, _ = world.run("tap", "--text", "Settings", "--mode", "parallel")
    assert not result["ok"] and world.records == []


@pytest.mark.parametrize("error", [subprocess.CalledProcessError(1, "screencapture"), subprocess.TimeoutExpired("screencapture", 10)])
def test_capture_failure_is_a_structured_refusal(world, error):
    def fail(_w):
        raise error
    world.hooks["ocr_start"] = fail
    result, _ = world.run("find", "Settings", "--mode", "parallel")
    assert not result["ok"]


def test_the_lock_is_free_after_a_host_failure(world):
    def fail(_w):
        raise OSError("/private/secret/path")
    world.hooks["ocr_start"] = fail
    result, code = world.run("find", "Settings", "--mode", "parallel")
    assert (result["code"], code, result["data"]) == ("HOST_FAILURE", 3, {"error": "OSError"})
    assert "secret" not in json.dumps(result)
    world.hooks.clear()
    assert world.run("find", "Settings", "--mode", "parallel")[0]["ok"]


def test_a_refused_mouse_down_is_unknown_and_not_replayed(world):
    from quietphone.errors import DeliveryUnknownError
    world.poster_status[1] = DeliveryUnknownError("status")
    result, _ = world.run("tap", "--text", "Settings", "--mode", "parallel")
    assert result["delivery"] == "unknown" and world.kinds.count(1) == 1


def test_a_second_process_is_refused(world):
    holder = subprocess.Popen(
        [sys.executable, "-c", "import fcntl,sys,time;h=open(sys.argv[1],'a+');fcntl.flock(h,fcntl.LOCK_EX);print('held',flush=True);time.sleep(30)", str(world.lock.path)],
        stdout=subprocess.PIPE, text=True)
    try:
        assert holder.stdout.readline().strip() == "held"
        result, _ = world.run("tap", "--text", "Settings", "--mode", "parallel")
        assert result["code"] == "DEVICE_BUSY" and world.records == []
    finally:
        holder.kill()
        holder.wait()


def test_wait_rejects_a_timeout_that_never_ends(world):
    world.screen = [tok("Other")]
    class Endless(Exception):
        pass
    def limit(w):
        if w.reads.count("sleep") > 500:
            raise Endless
    world.hooks["sleep"] = limit
    try:
        result, _ = world.run("wait", "--text", "Settings", "--timeout", "nan", "--mode", "parallel")
    except Endless:
        pytest.fail("wait --timeout nan polled more than 500 times without ending")
    assert result["code"] == "USAGE"


@pytest.mark.parametrize("argv", [("type", "hello"), ("type",), ("swipe", "up"), ("launch",), ("unlock",), ("clipboard", "get")])
def test_documented_refusals_use_the_documented_code(world, argv):
    result, _ = world.run(*argv)
    assert result["code"] == "UNSUPPORTED_ACTION"


# ---------------------------------------------------------------- G. can the hardware verdict be fooled?
def fixture(taps, label="Settings", run=RUN):
    return [tok("QP-SYNTHETIC-QA", y=60), tok(run, y=90), tok(f"taps {taps}", y=120), tok(label, y=200)]


def phone_counts(w):
    """The phone honours a tap."""
    count = int(w.screen[2].text.split()[1]) + 1
    w.screen = fixture(count, "English Passed")


@pytest.fixture
def fixture_world(world):
    world.screen = fixture(0)
    world.on_tap = phone_counts
    return world


@pytest.mark.parametrize("mode", ["strict", "parallel"])
def test_verdict_passes_for_one_real_effect(fixture_world, mode):
    report = run_fixture_check(fixture_world.platform, RUN, mode=mode)
    assert report["verdict"] == {"ok": True, "state": "passed"} and fixture_world.kinds == [1, 2]


def test_verdict_fails_when_the_phone_ignores_the_tap(fixture_world):
    fixture_world.on_tap = None
    report = run_fixture_check(fixture_world.platform, RUN, mode="parallel")
    assert report["verdict"]["ok"] is False and fixture_world.kinds == [1, 2]


def test_verdict_fails_when_the_phone_counts_twice(fixture_world):
    fixture_world.on_tap = lambda w: (phone_counts(w), phone_counts(w))
    assert run_fixture_check(fixture_world.platform, RUN, mode="parallel")["verdict"]["ok"] is False


def test_verdict_fails_for_a_reused_page(fixture_world):
    fixture_world.screen = fixture(1, "English Passed")
    report = run_fixture_check(fixture_world.platform, RUN, mode="parallel")
    assert report["verdict"]["ok"] is False and fixture_world.records == []


def test_verdict_fails_when_another_phone_shows_the_expected_screen(fixture_world):
    def swap(w):
        phone_counts(w)
        w.windows = [Window(MIRROR_PID, 999, "iPhone Mirroring", 83, 169, 391, 862)]
    fixture_world.on_tap = swap
    assert run_fixture_check(fixture_world.platform, RUN, mode="parallel")["verdict"]["ok"] is False


def test_verdict_is_not_fooled_by_a_human_click_the_hit_test_cannot_see(fixture_world):
    """QuietPhone's tap does nothing and the person clicks Settings in the mirror."""
    def person_clicks(w):
        phone_counts(w)
    fixture_world.on_tap = None
    fixture_world.hit = 0
    fixture_world.hooks[("sleep", 5)] = person_clicks
    report = run_fixture_check(fixture_world.platform, RUN, mode="parallel")
    assert report["verdict"]["ok"] is False


def test_control_a_human_click_is_caught_when_the_hit_test_works(fixture_world):
    """Same story as above, but the hit test reports the mirror while the person is on it."""
    def person_clicks(w):
        phone_counts(w)
        w.hit = MIRROR_WID
    fixture_world.on_tap = None
    fixture_world.hooks[("sleep", 5)] = person_clicks
    assert run_fixture_check(fixture_world.platform, RUN, mode="parallel")["verdict"]["ok"] is False


def test_an_unchecked_effect_is_unverified_not_failed(fixture_world):
    """Strict: the tap works, then the person touches the mouse before the effect is read."""
    release = fixture_world.platform.release_lock
    def release_then_active():
        release()
        if fixture_world.kinds == [1, 2]:
            fixture_world.idle = 0.0
    fixture_world.platform.release_lock = release_then_active
    report = run_fixture_check(fixture_world.platform, RUN, mode="strict")
    assert report["submitted"] == 1 and report["verify"]["code"] == "HUMAN_ACTIVE"
    assert report["verdict"]["state"] == "unverified"


def test_the_saved_record_explains_a_refusal(fixture_world):
    fixture_world.hit = MIRROR_WID
    record = public_hardware_record(run_fixture_check(fixture_world.platform, RUN, mode="parallel"))
    assert record["delivery"] == "refused"
    assert "HUMAN_ACTIVE" in json.dumps(record), record


def test_the_exact_label_is_tapped_next_to_a_longer_one(world):
    world.screen = [tok("Don't Allow", y=300), tok("  ALLOW ", y=500)]
    result, _ = world.run("tap", "--text", "allow", "--mode", "parallel")
    assert result["ok"] and world.records[0][4] == (190.0, 500.0)


def test_strict_refuses_when_the_pointer_window_is_unknown(world):
    world.hit = None
    result, _ = world.run("tap", "--text", "Settings", "--mode", "strict")
    assert result["code"] == "ACTIVITY_UNKNOWN" and world.records == []


@pytest.mark.parametrize("text", ["Pin chat", "Pinned", "일시 정지", "Shipping", "Laptop"])
def test_ordinary_words_are_not_treated_as_sensitive(world, text):
    world.screen = [tok("Settings"), tok(text, y=120)]
    assert world.run("tap", "--text", "Settings", "--mode", "parallel")[0]["ok"]


def test_a_page_without_javascript_is_not_the_fixture(fixture_world):
    """The Files preview shows the file name as a title but never runs the page script."""
    fixture_world.screen = [tok(RUN, y=40), tok("QP-SYNTHETIC-QA", y=60), tok("Script is off", y=120), tok("Settings", y=200)]
    report = run_fixture_check(fixture_world.platform, RUN, mode="parallel")
    assert report["tap"]["delivery"] == "refused" and fixture_world.records == []


@pytest.mark.parametrize("broken", ["windows", "poster"])
def test_a_host_failure_before_the_post_says_nothing_was_sent(world, broken):
    """For example, a macOS update that removes the private symbol."""
    def fail(*_args):
        raise AttributeError("symbol not found")
    if broken == "poster":
        world.platform._services.open_poster = fail
    else:
        world.hooks[("windows", 2)] = fail
    result, _ = world.run("tap", "--text", "Settings")
    assert (result["code"], result["delivery"], world.records) == ("HOST_FAILURE", "refused", [])


def test_an_unexpected_mouse_up_error_is_counted_and_unknown(world):
    world.poster_status[2] = ValueError("ctypes")
    result, _ = world.run("tap", "--text", "Settings")
    assert result["delivery"] == "unknown" and world.kinds == [1, 2]
    assert world.platform.submitted_count == 1


def test_a_lock_release_error_does_not_hide_a_submitted_tap(world):
    def fail():
        raise OSError("flock")
    world.platform._services.lock.release_lock = fail
    result, _ = world.run("tap", "--text", "Settings")
    assert result["ok"] and result["delivery"] == "submitted"


@pytest.mark.parametrize("text", ["Create a pin", "Choose a PIN code", "enter a pin", "New pin"])
def test_pin_prompts_in_any_case_refuse_a_tap(world, text):
    world.screen = [tok("Settings"), tok(text, y=120)]
    assert world.run("tap", "--text", "Settings")[0]["code"] == "SENSITIVE_SCREEN"


def test_a_map_pin_is_not_a_pin_prompt(world):
    world.screen = [tok("Settings"), tok("Drop a pin", y=120)]
    assert world.run("tap", "--text", "Settings")[0]["ok"]


def test_the_press_is_held_between_down_and_up(world):
    """Both upstream drivers hold 50 to 60 ms. A shorter press was lost on a real phone."""
    result, _ = world.run("tap", "--text", "Settings")
    assert result["ok"] and world.kinds == [1, 2]
    assert world.pressed_at[1] - world.pressed_at[0] == pytest.approx(0.05)


def test_a_conflict_during_the_hold_still_completes_one_pair(world):
    def visit(w):
        if w.kinds == [1]:
            w.hit = MIRROR_WID
    world.hooks["sleep"] = visit
    result, _ = world.run("tap", "--text", "Settings", "--mode", "parallel")
    assert result["delivery"] == "unknown" and world.kinds == [1, 2]


ACTIVATED, DEACTIVATED = (13, 1, False), (13, 2, False)
PREPARED = [ACTIVATED, (1, None, True), (2, None, True)]


def test_a_tap_tells_the_mirror_it_is_active_and_then_that_it_is_not(world):
    """Without this, only the first press after a real activation reached a real phone."""
    result, _ = world.run("tap", "--text", "Settings", "--mode", "parallel")
    assert result["ok"]
    assert world.sent == [*PREPARED, (1, None, False), (2, None, False), DEACTIVATED]


@pytest.mark.parametrize("mode", ["strict", "parallel"])
def test_a_person_who_arrives_while_the_mirror_is_prepared_gets_no_tap(world, mode):
    def arrive(w):
        if w.sent[-1:] == [(2, None, True)]:
            w.hit, w.idle = MIRROR_WID, 0.0
    world.hooks["sleep"] = arrive
    result, _ = world.run("tap", "--text", "Settings", "--mode", mode)
    assert (result["code"], result["delivery"], world.records) == ("HUMAN_ACTIVE", "refused", [])
    assert world.sent == [*PREPARED, DEACTIVATED]


def test_a_person_who_takes_the_mirror_is_not_told_it_went_inactive(world):
    """They are using the phone now. Deactivating it under them would break their input."""
    def take(w):
        if (2, None, False) in w.sent:
            w.focus = FocusSample(MIRROR_PID, MIRROR_PID, 1400, 900)
    world.hooks["focus"] = take
    result, _ = world.run("tap", "--text", "Settings", "--mode", "parallel")
    assert result["delivery"] in {"submitted", "unknown"} and not result["ok"]
    assert DEACTIVATED not in world.sent


def test_a_mirror_that_cannot_be_prepared_gets_no_tap(world):
    from quietphone.errors import DeliveryUnknownError
    world.poster_status["prepare"] = DeliveryUnknownError("status")
    result, _ = world.run("tap", "--text", "Settings")
    assert (result["code"], result["delivery"], world.records) == ("HOST_FAILURE", "refused", [])


def test_a_failed_press_still_releases_the_mirror(world):
    from quietphone.errors import DeliveryUnknownError
    world.poster_status[1] = DeliveryUnknownError("status")
    result, _ = world.run("tap", "--text", "Settings")
    assert result["delivery"] == "unknown" and world.sent[-1] == DEACTIVATED


def test_default_mode_does_not_replay_an_ineffective_home_screen_label_tap(world):
    world.screen = [tok("설정", x=88, y=308)]
    world.hooks["focus"] = busy_mac
    result, _ = world.run("tap", "--text", "설정")
    assert result["data"]["mode"] == "parallel"
    assert (result["delivery"], result["effect"], result["retry_safe"]) == (
        "submitted", "unverified", False
    )
    assert result["focus"]["human_activity_observed"]
    waited, _ = world.run("wait", "--text", "일반", "--timeout", "1")
    assert not waited["ok"] and not waited["retry_safe"]
    assert world.kinds == [1, 2]


@pytest.mark.parametrize("mode", ["strict", "parallel"])
@pytest.mark.parametrize("during_press", [False, True])
def test_space_switch_during_post_never_triggers_a_second_press(world, mode, during_press):
    def leave(w):
        if w.sent and bool(w.records) == during_press:
            w.visible = False

    world.hooks["sleep"] = leave
    result, _ = world.run("tap", "--text", "Settings", "--mode", mode)
    assert not result["ok"] and not result["retry_safe"]
    if during_press:
        assert result["delivery"] == "unknown" and world.kinds == [1, 2]
    else:
        assert result["code"] == "ACTIVITY_UNKNOWN" and not world.records
