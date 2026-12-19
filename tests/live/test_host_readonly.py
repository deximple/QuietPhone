"""Opt-in checks of the real macOS adapters. They send no input, capture nothing, and print no titles.

The unit suite replaces these adapters, so it cannot notice one that stops working.
"""

import os

import pytest

pytestmark = pytest.mark.live


@pytest.fixture
def mac():
    if os.environ.get("QUIETPHONE_LIVE_READONLY") != "1":
        pytest.skip("set QUIETPHONE_LIVE_READONLY=1 on a Mac with a visible desktop")
    import AppKit
    import Quartz

    from quietphone.backends import live_mac

    return live_mac, AppKit, Quartz


def _ordinary_windows(quartz) -> list:
    listed = quartz.CGWindowListCopyWindowInfo(quartz.kCGWindowListOptionOnScreenOnly, 0) or []
    return [item for item in listed if item["kCGWindowLayer"] == 0 and item.get("kCGWindowAlpha", 1) > 0]


def _topmost(windows: list, x: float, y: float) -> int | None:
    for item in windows:
        box = item["kCGWindowBounds"]
        if box["X"] <= x < box["X"] + box["Width"] and box["Y"] <= y < box["Y"] + box["Height"]:
            return int(item["kCGWindowNumber"])
    return None


def test_the_hit_test_agrees_with_the_window_list(mac) -> None:
    live_mac, appkit, quartz = mac
    from quietphone.backends.skylight import read_focus_pids

    before = read_focus_pids()
    height = appkit.NSScreen.screens()[0].frame().size.height
    windows = _ordinary_windows(quartz)
    checked = matched = 0
    for item in windows:
        box = item["kCGWindowBounds"]
        if box["Width"] < 300 or box["Height"] < 300:
            continue
        x, y = box["X"] + box["Width"] / 2, box["Y"] + box["Height"] / 2
        checked += 1
        matched += live_mac.window_id_at(appkit.NSMakePoint(x, height - y)) == _topmost(windows, x, y)
    assert checked > 0, "open at least one ordinary window"
    # Panels on other layers can cover a few centres. A dead hit test matches none.
    assert matched / checked >= 0.8, f"{matched} of {checked} window centres matched"
    assert read_focus_pids() == before


def test_the_platform_reports_a_working_hit_test(mac) -> None:
    live_mac, _appkit, _quartz = mac
    platform = live_mac.live_platform()
    assert platform.hit_testing_available() is True
    assert platform.doctor_readers()["pointer_hit_test"]() is True


def test_a_pointer_over_the_mirror_is_a_conflict(mac, monkeypatch) -> None:
    """Only the reported pointer location is replaced. The real pointer does not move."""
    live_mac, appkit, _quartz = mac
    from types import SimpleNamespace

    from quietphone.discovery import select_mirror
    from quietphone.session import _resting_pointer

    platform = live_mac.live_platform()
    window, _code = select_mirror(platform.list_windows(), process_running=platform.process_running())
    if window is None or platform.mirror_on_screen(window) is not True:
        pytest.skip("no visible iPhone Mirroring window")
    height = appkit.NSScreen.screens()[0].frame().size.height
    point = appkit.NSMakePoint(window.x + window.width / 2, height - window.y - window.height / 2)
    if live_mac.window_id_at(point) != window.window_id:
        pytest.skip("another window covers the centre of the mirror")
    stand_in = SimpleNamespace(
        NSEvent=SimpleNamespace(mouseLocation=lambda: point),
        NSApplication=appkit.NSApplication,
        NSWindow=appkit.NSWindow,
        NSRunningApplication=appkit.NSRunningApplication,
    )
    monkeypatch.setattr(live_mac, "_appkit", lambda: stand_in)
    refused = _resting_pointer(platform, "tap", window)
    assert refused is not None and refused["code"] == "HUMAN_ACTIVE"


def test_constructs_unicode_key_and_windowserver_wheel_without_posting(mac, monkeypatch):
    import ctypes
    import struct

    from quietphone.backends.native_search import NativeSearchEvents
    from quietphone.config import EVENT_RECORD_LENGTH

    _, _, quartz = mac
    native = NativeSearchEvents()

    def reject(*_args):
        pytest.fail("This test may only construct events")

    monkeypatch.setattr(native, "post_key", reject)
    monkeypatch.setattr(native, "post_wheel", reject)
    for text in ("한글", "Hello there", "점심 먹을까요?", "ABCDEFGHIJKLMNOP"):
        for down in (True, False):
            key = native.keyboard(0, down, False, text)
            assert quartz.CGEventKeyboardGetUnicodeString(key, 16, None, None) == (len(text), text)
            assert quartz.CGEventGetFlags(key) == 0
    wheel, pointer = native.wheel(200.5, 317.5)
    assert wheel is not None
    data = ctypes.string_at(pointer, EVENT_RECORD_LENGTH)
    assert struct.unpack_from("<dd", data, 0x10) == (200.5, 317.5)
    assert struct.unpack_from("<II", data, 4) == (EVENT_RECORD_LENGTH, quartz.kCGEventScrollWheel)
