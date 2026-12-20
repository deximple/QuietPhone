import ctypes
import importlib
import json
from pathlib import Path

import pytest

from quietphone import __version__
from quietphone.backends.agent_desktop import (
    confirm,
    interpret,
    sanitized_env,
    session_start,
    snapshot,
)
from quietphone.backends.locking import FileLock
from quietphone.backends.macos import MacPlatform, MacServices
from quietphone.backends.skylight import encode_mouse_record, post_tap
from quietphone.backends.vision_tokens import tokens_from_normalized
from quietphone.backends.windows import window_from_record
from quietphone.capture import process_private_capture
from quietphone.errors import DeliveryUnknownError, NotDeliveredError
from quietphone.models import FocusSample, OcrToken, Permissions, Window
from quietphone.skill_install import install_skill, uninstall_skill


def test_record_layout_targets_one_window() -> None:
    record = encode_mouse_record(1, 99, 4.5, 6.5, 1.5, 2.5)
    assert len(record) == 0xF8
    assert record[4] == 0xF8
    assert record[8] == 1
    assert record[0x3A] == 0x10
    assert int.from_bytes(record[0x3C:0x40], "little") == 99


class _Poster:
    def __init__(self, fail_on: int | None = None) -> None:
        self.records: list[bytes] = []
        self.fail_on = fail_on

    def process_serial(self, pid: int) -> object:
        assert pid == 5
        return "serial"

    def post_record(self, serial: object, record: bytes) -> None:
        if self.fail_on is not None and len(self.records) == self.fail_on:
            self.fail_on = None
            raise DeliveryUnknownError("rejected")
        self.records.append(record)


def test_tap_posts_down_and_up_without_a_front_process_call() -> None:
    poster = _Poster()
    post_tap(poster, 5, 9, 1, 2, 3, 4)
    assert [record[8] for record in poster.records] == [13, 1, 2, 1, 2, 13]
    assert [poster.records[0][0x8A], poster.records[5][0x8A]] == [1, 2]
    positioned = [record for record in poster.records[1:5] if bytes(record[0x20:0x30]) != b"\xff" * 16]
    assert [record[8] for record in positioned] == [1, 2]
    assert all(int.from_bytes(record[0x3C:0x40], "little") == 9 for record in poster.records)


def test_failed_mouse_up_is_unknown() -> None:
    poster = _Poster(fail_on=4)
    with pytest.raises(DeliveryUnknownError):
        post_tap(poster, 5, 9, 1, 2, 3, 4)
    assert [record[8] for record in poster.records] == [13, 1, 2, 1, 13], "the failed up is not posted again"
    assert poster.records[-1][0x8A] == 2, "the app is still released"


def test_importing_skylight_does_not_open_the_library(monkeypatch: pytest.MonkeyPatch) -> None:
    import quietphone.backends.skylight as skylight

    monkeypatch.setattr(ctypes, "CDLL", lambda *_args, **_kwargs: (_ for _ in ()).throw(AssertionError("loaded")))
    importlib.reload(skylight)


def test_private_capture_is_removed(tmp_path: Path) -> None:
    seen: list[Path] = []

    def writer(path: Path) -> None:
        path.write_bytes(b"png")
        seen.append(path)

    def reader(path: Path) -> str:
        return path.read_text(encoding="utf-8") if False else path.read_bytes().decode()

    assert process_private_capture(writer, reader) == "png"
    assert seen and not seen[0].exists()

    def boom(path: Path) -> None:
        path.write_bytes(b"x")
        raise RuntimeError("stop")

    with pytest.raises(RuntimeError):
        process_private_capture(boom, reader)


def test_file_lock_is_exclusive(tmp_path: Path) -> None:
    path = tmp_path / "locks" / "device.lock"
    first = FileLock(path)
    second = FileLock(path)
    assert first.try_lock() is True
    assert second.try_lock() is False
    first.release_lock()
    assert second.try_lock() is True
    second.release_lock()


def test_agent_desktop_commands_stay_headless() -> None:
    start = session_start("/bin/agent-desktop")
    shot = snapshot("/bin/agent-desktop", "session-1", 12)
    assert "--no-trace" in start
    assert "--headed" not in start + shot
    assert "--screenshot" not in shot
    assert sanitized_env({"AGENT_DESKTOP_TRACE": "1", "PATH": "/bin"}) == {"PATH": "/bin"}
    payload = {"ok": True, "data": {"app": "iPhone Mirroring", "window": {"id": "w-12"}, "ref_count": 0}}
    assert interpret(payload, 12) == "confirmed"
    assert interpret({"ok": True, "data": {"app": "Notes", "window": {"id": "w-12"}, "ref_count": 0}}, 12) == "rejected"

    def run(args: list[str], env: dict[str, str]) -> tuple[int, str]:
        if args[1:3] == ["session", "start"]:
            return 0, json.dumps({"ok": True, "data": {"session_id": "s1"}})
        if "snapshot" in args:
            return 0, json.dumps(payload)
        return 0, ""

    assert confirm("/bin/agent-desktop", 12, run, {"AGENT_DESKTOP_HEADED": "1"}) == "confirmed"


def test_vision_and_window_conversion() -> None:
    tokens = tokens_from_normalized([("설정", 0.8, 0.25, 0.25, 0.5, 0.5)], 200, 400)
    assert tokens[0].text == "설정"
    assert tokens[0].x == 100
    assert tokens[0].y == 200
    assert window_from_record({"pid": "4", "window_id": "8", "bounds": {"x": 1, "y": 2, "width": 3, "height": 4}})
    assert window_from_record({"pid": 1}) is None


def test_mac_platform_does_not_post_when_the_window_moves(tmp_path: Path) -> None:
    window = Window(4, 8, "QA Handset", 0, 0, 200, 500)
    moved = Window(4, 8, "QA Handset", 5, 0, 200, 500)
    posted: list[tuple[float, float]] = []

    class Poster:
        def process_serial(self, pid: int) -> object:
            return pid

        def post_record(self, serial: object, record: bytes) -> None:
            posted.append((record[8], serial))

    services = MacServices(
        process_running=lambda: True,
        list_windows=lambda: [moved],
        permissions=lambda: Permissions(True, True, True),
        idle_seconds=lambda: 5,
        sample_focus=lambda: FocusSample(1, 1, 0, 0),
        recognize=lambda _window: [OcrToken("Settings", 1, 100, 200)],
        confirm_window=lambda _window: "confirmed",
        open_poster=lambda: Poster(),
        lock=FileLock(tmp_path / "device.lock"),
        monotonic=lambda: 0,
        sleep=lambda _seconds: None,
        doctor_readers=lambda: {},
        session_get=lambda: None,
        session_accept=lambda _window: None,
    )
    platform = MacPlatform(services)
    with pytest.raises(NotDeliveredError):
        platform.submit_tap(window, 100, 200)
    assert posted == []


def test_skill_apply_is_opt_in(tmp_path: Path) -> None:
    dest = tmp_path / "skill"
    dry = install_skill(dest, apply=False)
    assert dry["ok"] is True
    assert not dest.exists()
    applied = install_skill(dest, apply=True)
    assert applied["ok"] is True
    text = (dest / "SKILL.md").read_text(encoding="utf-8")
    assert f"quietphone-skill-marker: v{__version__}" in text
    assert text == (Path("skills") / "quietphone" / "SKILL.md").read_text(encoding="utf-8")
    for previous in ("0.1.0", "0.2.0", "0.2.1", "0.2.2", "0.3.0", "0.3.1", "0.4.0", "0.5.0", "0.6.0", "0.7.0", "0.8.0", "0.9.0"):
        (dest / "SKILL.md").write_text(f"quietphone-skill-marker: v{previous}\n", encoding="utf-8")
        assert install_skill(dest, apply=True)["ok"] is True
        assert (dest / "SKILL.md").read_text(encoding="utf-8") == text
    (dest / "SKILL.md").write_text("foreign", encoding="utf-8")
    assert uninstall_skill(dest, apply=True)["ok"] is False
    (dest / "SKILL.md").unlink()
    assert install_skill(dest, apply=True)["ok"] is True
    assert uninstall_skill(dest, apply=True)["ok"] is True
    assert not (dest / "SKILL.md").exists()


def test_ctypes_poster_refuses_without_posting_twice() -> None:
    from quietphone.backends.skylight import _CTypesPoster

    class _Fn:
        def __init__(self, status: int) -> None:
            self.status = status
            self.argtypes = None
            self.restype = None

        def __call__(self, *_args: object) -> int:
            return self.status

    class _Lib:
        def __init__(self, status: int) -> None:
            self.GetProcessForPID = _Fn(status)
            self.SLPSPostEventRecordTo = _Fn(status)

    poster = _CTypesPoster(_Lib(0), _Lib(1))
    with pytest.raises(NotDeliveredError):
        poster.process_serial(4)
    poster = _CTypesPoster(_Lib(7), _Lib(0))
    serial = poster.process_serial(4)
    with pytest.raises(DeliveryUnknownError):
        poster.post_record(serial, encode_mouse_record(1, 1, 0, 0, 0, 0))


def test_unsupported_platform_refuses_the_phone() -> None:
    from quietphone.backends.unsupported import UnsupportedPlatform
    from quietphone.session import tap_text

    platform = UnsupportedPlatform()
    result = tap_text(platform, "Settings")
    assert result["code"] == "UNSUPPORTED_OS"
    assert platform.confirm_window(Window(1, 1, "", 0, 0, 1, 1)) == "unavailable"


def test_src_has_no_foreground_fallback() -> None:
    root = Path(__file__).resolve().parents[2] / "src"
    banned = (
        "_SLPSSetFrontProcessWithOptions",
        "activateWithOptions_",
        "CGEventPost",
        "CGEventTapPostEvent",
        "CGWarpMouseCursorPosition",
        "NSPasteboard",
        "pbcopy",
        "--headed",
        "CGRequestScreenCaptureAccess",
    )
    for path in root.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        if path.relative_to(root).as_posix() == "quietphone/backends/native_search.py":
            # Only the reviewed, PID-directed key sink and guarded wheel adapter.
            assert text.count("self.q.CGEventPostToPid(pid, event)") == 1
            text = text.replace("self.q.CGEventPostToPid(pid, event)", "")
            assert text.count("sky.SLSPostEventRecord") == 1
            text = text.replace("sky.SLSPostEventRecord", "")
        for item in (*banned, "SLSPostEventRecord"):
            assert item not in text


def test_skill_upgrade_respects_unmanaged_files_and_symlinks(tmp_path: Path) -> None:
    target = tmp_path / "SKILL.md"
    target.write_text("Example: quietphone-skill-marker: v0.1.0", encoding="utf-8")
    assert not install_skill(tmp_path, apply=True)["ok"]
    assert not uninstall_skill(tmp_path, apply=True)["ok"]
    target.unlink()
    other = tmp_path / "other.md"
    original = "quietphone-skill-marker: v0.1.0\n"
    other.write_text(original, encoding="utf-8")
    target.symlink_to(other)
    assert not install_skill(tmp_path, apply=True)["ok"]
    assert not uninstall_skill(tmp_path, apply=True)["ok"]
    assert other.read_text(encoding="utf-8") == original


@pytest.mark.parametrize("count", [None, False, "0", 0.0, 1, -1])
def test_only_an_integer_zero_confirms_a_mirror(count) -> None:
    data = {"app": "iPhone Mirroring", "window": {"id": "w-12"}, "ref_count": count}
    assert interpret({"ok": True, "data": data}, 12) == "rejected"
