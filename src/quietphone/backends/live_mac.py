"""Live macOS adapters. Unit tests do not call these functions."""

import shutil
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from quietphone.backends.frame_poll import FramePoll
from quietphone.backends.locking import FileLock
from quietphone.backends.macos import MacPlatform, MacServices
from quietphone.backends.native_vision import image_data, recognize_words
from quietphone.backends.vision_process import Box, VisionProcess
from quietphone.backends.windows import window_from_record
from quietphone.capture import process_private_capture
from quietphone.config import (
    BUNDLE_ID,
    SESSION_TTL_SECONDS,
    VISION_TIMEOUT_SECONDS,
)
from quietphone.errors import NotDeliveredError, ObservationExpired, VisionTimeout
from quietphone.models import FocusSample, OcrToken, Permissions, Window


def live_platform() -> MacPlatform:
    if sys.platform != "darwin":
        raise NotDeliveredError("UNSUPPORTED_OS", "macOS is required")
    return MacPlatform(_live_services())


def _live_services() -> MacServices:
    def process_running() -> bool:
        apps = _appkit().NSRunningApplication.runningApplicationsWithBundleIdentifier_(BUNDLE_ID)
        return bool(apps)

    def list_windows() -> list[Window]:
        quartz = _quartz()
        apps = _appkit().NSRunningApplication.runningApplicationsWithBundleIdentifier_(BUNDLE_ID)
        pid = int(apps[0].processIdentifier()) if apps else -1
        raw = quartz.CGWindowListCopyWindowInfo(quartz.kCGWindowListOptionAll, 0) or []
        # Filter the fresh, all-Space list before bridging each dictionary to Python.
        # Still consider every window of this process, including ambiguous mirrors.
        filter_records = getattr(raw, "filteredArrayUsingPredicate_", None)
        if filter_records is not None:
            foundation: Any = __import__("Foundation")
            own = foundation.NSPredicate.predicateWithFormat_argumentArray_(
                "kCGWindowOwnerPID == %@", [pid]
            )
            raw = filter_records(own)
        windows: list[Window] = []
        for item in raw:
            if int(item.get("kCGWindowOwnerPID", -1)) != pid:
                continue
            bounds = item.get("kCGWindowBounds") or {}
            parsed = window_from_record(
                {
                    "pid": pid,
                    "window_id": item.get("kCGWindowNumber"),
                    "owner": item.get("kCGWindowOwnerName"),
                    "title": item.get("kCGWindowName") or "",
                    "layer": item.get("kCGWindowLayer") or 0,
                    "bundle_id": BUNDLE_ID,
                    "bounds": {
                        "x": bounds.get("X", 0),
                        "y": bounds.get("Y", 0),
                        "width": bounds.get("Width", 0),
                        "height": bounds.get("Height", 0),
                    },
                }
            )
            if parsed is not None:
                windows.append(parsed)
        return windows

    def accessibility() -> bool:
        try:
            services = __import__("ApplicationServices")
            return bool(services.AXIsProcessTrusted())
        except Exception:
            return False

    def screen_capture() -> bool:
        return bool(_quartz().CGPreflightScreenCaptureAccess())

    def post_event() -> bool:
        return bool(_quartz().CGPreflightPostEventAccess())

    def permissions() -> Permissions:
        return Permissions(
            accessibility=accessibility(),
            screen_capture=screen_capture(),
            post_event=post_event(),
        )

    def pointer_window_id() -> int | None:
        """Topmost window under the pointer, in AppKit's own coordinate space."""
        try:
            point = _appkit().NSEvent.mouseLocation()
        except Exception:
            return None
        return window_id_at(point)

    def hit_at(x: float, y: float) -> int | None:
        appkit = _appkit()
        height = appkit.NSScreen.screens()[0].frame().size.height
        return window_id_at(appkit.NSMakePoint(x, height - y))

    def hit_testing_available() -> bool:
        """The pointer is always over some window, so one query shows whether the test works."""
        return pointer_window_id() is not None

    def mirror_on_screen(window: Window) -> bool | None:
        """True when this window id is on the current Space. Occlusion is separate."""
        try:
            quartz = _quartz()
            ids = quartz.CGWindowListCreate(quartz.kCGWindowListOptionOnScreenOnly, 0)
            return None if ids is None else window.window_id in ids
        except Exception:
            return None

    def idle_seconds() -> float:
        quartz = _quartz()
        return float(
            quartz.CGEventSourceSecondsSinceLastEventType(
                quartz.kCGEventSourceStateCombinedSessionState,
                quartz.kCGAnyInputEventType,
            )
        )

    def sample_focus() -> FocusSample:
        from quietphone.backends.skylight import read_focus_pids

        pids = read_focus_pids()
        front_pid, keyboard_pid = pids if pids is not None else (0, 0)
        point = _quartz().CGEventGetLocation(_quartz().CGEventCreate(None))
        return FocusSample(front_pid, keyboard_pid, int(point.x), int(point.y))

    vision = VisionProcess()

    def preload_reader() -> None:
        # Without the optional helper, import Vision while the parent imports
        # AppKit and Quartz. No window, frame, OCR or synthetic work here.
        if not shutil.which("agent-desktop"):
            vision.start(warm=False)

    def prepare_reader() -> None:
        # Warm on generated pixels only when a window helper must also start.
        vision.start(warm=bool(shutil.which("agent-desktop")))

    def recognize(
        window: Window, command: str = "find", poll: FramePoll | None = None, *, live: bool = False
    ) -> list[OcrToken]:
        def writer(path: Path) -> None:
            subprocess.run(
                ["/usr/sbin/screencapture", "-l", str(window.window_id), "-x", "-o", "-t", "png", str(path)],
                stdin=subprocess.DEVNULL,
                check=True,
                timeout=10,
                capture_output=True,
            )

        started = time.monotonic()
        doubled = False
        # Live always reads a new, complete frame for the exact selected window.
        # A failed native capture stops the request. Never try a second capture path.
        if command == "home":
            from quietphone.backends.window_image import encode_window

            frame = encode_window(window)
        elif live:
            from quietphone.backends.window_image import encode_live_window

            frame, doubled = encode_live_window(window)
        else:
            frame = process_private_capture(writer, Path.read_bytes)
        captured = time.monotonic()
        if live and poll is not None:
            poll.captured_ns = time.perf_counter_ns()
        import objc

        try:
            with objc.autorelease_pool():
                return _read_capture(frame, window, command, poll, reader=vision, doubled=doubled)
        finally:
            if poll is not None:
                poll.record_io(captured - started, time.monotonic() - captured)

    from quietphone.backends.agent_desktop import Observer
    from quietphone.backends.snapshot_runner import SnapshotRunner

    runner = SnapshotRunner()

    observer: Observer | None = None

    def end_observation() -> None:
        nonlocal observer, runner
        current, observer = observer, None
        runner = SnapshotRunner()
        try:
            vision.close()
        finally:
            if current is not None:
                current.close()

    def confirm_window(window: Window) -> str:
        nonlocal observer
        binary = shutil.which("agent-desktop")
        if not binary:
            return "unavailable"

        if observer is None:
            observer = Observer(binary, runner, __import__("os").environ)
        if observer.binary != binary:
            return "unavailable"
        # Constrain AX enumeration to the process already selected by bundle ID.
        # A missing name keeps the original ID-only query. Never retry a failed snapshot.
        return observer.check(window.window_id, app=getattr(window, "helper_app", None))

    def doctor_readers() -> dict[str, Callable[[], Any]]:
        import platform

        return {
            "macos": lambda: platform.mac_ver()[0],
            "arch": platform.machine,
            "python": platform.python_version,
            "pyobjc_importable": _pyobjc_importable,
            "agent_desktop": lambda: bool(shutil.which("agent-desktop")),
            "screen_capture": screen_capture,
            "post_event": post_event,
            "accessibility": accessibility,
            "skylight_library_present": _skylight_present,
            "pointer_hit_test": hit_testing_available,
            "mirror_process_running": process_running,
            "interpreter": _interpreter_label,
            "interpreter_stable": _interpreter_stable,
            "hardware_verified": lambda: False,
        }

    from quietphone.backends.native_search import NativeSearchEvents
    from quietphone.backends.skylight import load_poster
    from quietphone.backends.watching import run_watched
    from quietphone.session_store import SessionStore

    support = Path.home() / "Library" / "Application Support" / "QuietPhone"
    store = SessionStore(support / "session-target.json")

    def session_get() -> tuple[int, int, float, float, float, float] | None:
        return store.geometry_if_current(
            process_epoch=_process_epoch(),
            mirror_generation=_mirror_generation(),
            now=time.time(),
        )

    def session_accept(window: Window) -> None:
        now = time.time()
        store.accept(
            window,
            process_epoch=_process_epoch(),
            mirror_generation=_mirror_generation(),
            expires_at=now + SESSION_TTL_SECONDS,
        )

    def session_clear() -> None:
        store.clear()

    def session_reason(window: Window | None) -> str | None:
        return store.reason(
            process_epoch=_process_epoch(),
            mirror_generation=_mirror_generation(),
            now=time.time(),
            window=window,
        )

    return MacServices(
        process_running=process_running,
        list_windows=list_windows,
        permissions=permissions,
        idle_seconds=idle_seconds,
        sample_focus=sample_focus,
        recognize=recognize,
        recognize_chat=lambda w: recognize(w, "chat"),
        recognize_frame=recognize,
        recognize_live_frame=lambda w, cmd, poll: recognize(w, cmd, poll, live=True),
        confirm_window=confirm_window,
        preload_reader=preload_reader,
        prepare_reader=prepare_reader,
        interrupt_reader=vision.interrupt,
        interrupt_confirmation=lambda: runner.cancel(),
        end_observation=end_observation,
        open_poster=load_poster,
        open_search=NativeSearchEvents,
        hit_at=hit_at,
        lock=FileLock(support / "device.lock"),
        monotonic=time.monotonic,
        sleep=time.sleep,
        doctor_readers=doctor_readers,
        session_get=session_get,
        session_accept=session_accept,
        session_clear=session_clear,
        session_reason=session_reason,
        pointer_window_id=pointer_window_id,
        hit_testing_available=hit_testing_available,
        mirror_on_screen=mirror_on_screen,
        while_busy=run_watched,
        process_epoch=_process_epoch,
    )


def window_id_at(point: Any) -> int | None:
    """Topmost window at an AppKit point. None when the answer cannot be trusted.

    windowNumberAtPoint answers 0 for every point until the process has a shared
    application. Creating one does not activate it or take focus.
    """
    from quietphone.hit_test import interpret_window_number

    try:
        appkit = _appkit()
        appkit.NSApplication.sharedApplication()
        number = appkit.NSWindow.windowNumberAtPoint_belowWindowWithWindowNumber_(point, 0)
    except Exception:
        return None
    return interpret_window_number(number)


def _appkit() -> Any:
    import AppKit

    return AppKit


def _quartz() -> Any:
    import Quartz

    return Quartz


def _pyobjc_importable() -> bool:
    try:
        import Quartz  # noqa: F401
    except Exception:
        return False
    return True


def _process_epoch() -> float:
    """Launch time of iPhone Mirroring. A restart changes it. Wall clock, not monotonic."""
    apps = _appkit().NSRunningApplication.runningApplicationsWithBundleIdentifier_(BUNDLE_ID)
    if not apps:
        return 0.0
    launched = apps[0].launchDate()
    if launched is None:
        return 0.0
    return float(launched.timeIntervalSince1970())


def _mirror_generation() -> int:
    """Whole seconds of the mirror process launch.

    A reconnect that keeps the pid, this launch time, and the window id is not
    visible here. `quietphone session clear` drops that approval.
    """
    return int(_process_epoch())


def _interpreter_path() -> str:
    import os
    import sys

    return os.path.realpath(sys.executable)


def _interpreter_label() -> str:
    """The path shown to a person. The home directory is shortened, so it carries no user name."""
    path = _interpreter_path()
    home = str(Path.home())
    return "~" + path[len(home) :] if path.startswith(home + "/") else path


def _interpreter_stable() -> bool:
    from quietphone.install_check import interpreter_is_stable

    return interpreter_is_stable(_interpreter_path())


def _skylight_present() -> bool:
    """The framework binary may live in the dyld cache, so a broken symlink is not absence."""
    import ctypes

    try:
        library = ctypes.CDLL("/System/Library/PrivateFrameworks/SkyLight.framework/SkyLight")
    except OSError:
        return False
    return hasattr(library, "SLPSPostEventRecordTo")


def _read_capture(
    path: Path | bytes, window: Window, command: str, poll: FramePoll | None = None,
    *, reader: VisionProcess | None = None, doubled: bool = False,
) -> list[OcrToken]:
    def read() -> list[OcrToken]:
        frame = path if isinstance(path, bytes) else path.read_bytes()
        width, height = window.width, window.height
        native_limit = time.monotonic() + VISION_TIMEOUT_SECONDS
        observation_limit = poll.deadline if poll is not None else None
        deadline = (
            min(native_limit, observation_limit) if observation_limit is not None else native_limit
        )
        prepare: Callable[[], bytearray] | None = None

        def recognize(
            data: bytes, cols: float, rows: float, kind: str, box: Box | None = None
        ) -> list[OcrToken]:
            if reader is not None:
                if deadline == observation_limit and time.monotonic() >= deadline:
                    raise ObservationExpired
                try:
                    if prepare is not None and kind == "auto":
                        return reader.read(
                            data, cols, rows, kind, box, deadline=deadline, prepare=prepare
                        )
                    return reader.read(data, cols, rows, kind, box, deadline=deadline)
                except VisionTimeout:
                    # Cleanup can cross the later limit. Use the deadline we sent.
                    if deadline == observation_limit:
                        raise ObservationExpired from None
                    raise
            # Offline fixture and benchmark entry point only.
            return recognize_words(data, cols, rows, kind, box)

        def words(kind: str, box: Box | None = None) -> list[OcrToken]:
            # Whole-frame magnification can make short Korean warnings look like
            # another script to automatic detection. Match the two live languages.
            if doubled and kind == "auto":
                kind = "fixed"
            return recognize(frame, width, height, kind, box)

        if command != "home":
            return _interpret_frame(frame, width, height, command, words)

        from quietphone.backends.home_poll import HomePoll

        if not isinstance(poll, HomePoll):
            return _interpret_frame(frame, width, height, "find", words)
        from quietphone.backends.window_image import HomeFrame
        from quietphone.home_icons import FRAME_WIDTH

        home = poll
        source = HomeFrame(frame)
        prepared: bytearray | None = None

        def home_pixels() -> bytearray:
            nonlocal prepared
            if prepared is None:
                prepared = _draw_icon_pixels(source.image, round(height * FRAME_WIDTH / width))
            return prepared

        # Draw the same normalized image while the isolated worker reads the
        # frame or its crop. Only the parent computes the final icon geometry.
        prepare = home_pixels

        def localized(kind: str, box: Box | None = None) -> list[OcrToken]:
            if kind != "auto" or box is not None:
                return words(kind, box)
            return home.recognize(
                source,
                window,
                lambda: words(kind),
                lambda data, cols, rows: recognize(data, cols, rows, kind),
            )

        result = _interpret_frame(frame, width, height, "find", localized, home_pixels)
        if home.needs_full_layout(result, window):
            # Clear the tile index. Interpret this same frame under its original
            # deadline. No recapture, and no promotion of partial words.
            home.clear()
            result = _interpret_frame(frame, width, height, "find", localized, home_pixels)
        return result

    return poll.read(path, window, command, read) if poll is not None else read()


def _interpret_frame(
    frame: bytes, width: float, height: float, command: str,
    words: Callable[[str, Box | None], list[OcrToken]],
    prepared_pixels: Callable[[], bytearray] | None = None,
) -> list[OcrToken]:
    from quietphone.home_icons import FRAME_WIDTH, annotate_icons

    # Sparse Korean search and chat controls need the fixed language order.
    general = command in {"find", "verify", "wait", "tap"}
    kind = "auto" if general else "chat" if command == "chat" else "fixed"
    tokens = words("system" if command == "text" else kind, None)

    def pixels() -> bytearray:
        if prepared_pixels is not None:
            return prepared_pixels()
        return _icon_pixels(image_data(frame), round(height * FRAME_WIDTH / width))

    if command == "text":
        from quietphone.draft import read_field

        return read_field(tokens, pixels(), width, height)
    if command == "chat":
        from quietphone.chat_screen import analyze_chat, isolate_input
        from quietphone.matching import screen_blocks_input

        if screen_blocks_input(tokens):
            return tokens
        chat_panel = analyze_chat(tokens, pixels(), width, height)
        return isolate_input(chat_panel, width, lambda region: words("detail", region))
    if {"도크", "빠른 명령"} <= {t.text for t in tokens}:
        from quietphone.backends.vision_tokens import merge_detail
        from quietphone.room_map import annotate_panel

        panel = annotate_panel(tokens, pixels(), FRAME_WIDTH)
        if panel.evidence["number_one"]:
            cx, cy = panel.evidence["badges"][0]
            scale = width / FRAME_WIDTH
            box = ((cx - 30) * scale, (cy + 13) * scale, 60 * scale, 28 * scale)
            x, y, w, h = box
            if x < 0 or y < 0 or x + w > width or y + h > height:
                return panel  # Keep full-frame evidence without an invalid detail request.
            panel[:] = merge_detail(tokens, words("detail", box))
        else:
            panel[:] = merge_detail(tokens, words("detail", None))
        return panel
    # Only geometry is optional. The room-detail pass can add safety cues.
    if command not in {"verify", "wait"}:
        tokens = annotate_icons(tokens, width, height, pixels)
    if command in {"find", "verify", "wait"}:
        from quietphone.backends.caption_gap import supplement

        return supplement(tokens, width, height, lambda box: words("caption", box))
    return tokens


def _icon_pixels(data: Any, rows: int) -> bytearray:
    """Downsample the same private image as Vision. There is no second window capture."""
    quartz = _quartz()
    source = quartz.CGImageSourceCreateWithData(data, None)
    if source is None:
        raise RuntimeError("Unreadable frame")
    image = quartz.CGImageSourceCreateImageAtIndex(source, 0, None)
    if image is None:
        raise RuntimeError("Unreadable image")
    return _draw_icon_pixels(image, rows)


def _draw_icon_pixels(image: Any, rows: int) -> bytearray:
    from quietphone.home_icons import FRAME_WIDTH

    if not FRAME_WIDTH <= rows <= 3 * FRAME_WIDTH:
        raise ValueError("Unsupported mirror aspect ratio")
    quartz = _quartz()
    ratio = quartz.CGImageGetHeight(image) / quartz.CGImageGetWidth(image)
    if abs(ratio * FRAME_WIDTH - rows) > 2:
        raise ValueError("Frame and window disagree")
    stride = FRAME_WIDTH * 4
    pixels = bytearray(rows * stride)
    context = quartz.CGBitmapContextCreate(
        pixels, FRAME_WIDTH, rows, 8, stride, quartz.CGColorSpaceCreateDeviceRGB(),
        quartz.kCGImageAlphaPremultipliedLast | quartz.kCGBitmapByteOrder32Big,
    )
    if context is None:
        raise RuntimeError("No image context")
    quartz.CGContextDrawImage(context, ((0, 0), (FRAME_WIDTH, rows)), image)
    return pixels
