"""Live macOS adapters. Unit tests do not call these functions."""

import shutil
import subprocess
import sys
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

from quietphone.backends.frame_poll import FramePoll
from quietphone.backends.locking import FileLock
from quietphone.backends.macos import MacPlatform, MacServices
from quietphone.backends.windows import window_from_record
from quietphone.capture import process_private_capture
from quietphone.config import BUNDLE_ID, SESSION_TTL_SECONDS
from quietphone.errors import NotDeliveredError
from quietphone.models import FocusSample, OcrToken, Permissions, Window


def live_platform() -> MacPlatform:
    if sys.platform != "darwin":
        raise NotDeliveredError("UNSUPPORTED_OS", "macOS is required")
    return MacPlatform(_live_services())


def _live_services() -> MacServices:
    import time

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

    def recognize(
        window: Window, command: str = "find", poll: FramePoll | None = None
    ) -> list[OcrToken]:
        def writer(path: Path) -> None:
            subprocess.run(
                ["/usr/sbin/screencapture", "-l", str(window.window_id), "-x", "-o", "-t", "png", str(path)],
                stdin=subprocess.DEVNULL,
                check=True,
                timeout=10,
                capture_output=True,
            )

        def reader(path: Path) -> list[OcrToken]:
            captured = time.monotonic()
            import objc

            with objc.autorelease_pool():  # This may run on a worker thread.
                tokens = _read_capture(path, window, command, poll)
            if poll is not None:
                poll.record_io(captured - started, time.monotonic() - captured)
            return tokens

        started = time.monotonic()
        return process_private_capture(writer, reader)

    from quietphone.backends.agent_desktop import Observer

    observer: Observer | None = None

    def end_observation() -> None:
        nonlocal observer
        current, observer = observer, None
        if current is not None:
            current.close()

    def confirm_window(window: Window) -> str:
        nonlocal observer
        binary = shutil.which("agent-desktop")
        if not binary:
            return "unavailable"

        def run(args: Sequence[str], env: Mapping[str, str]) -> tuple[int, str]:
            completed = subprocess.run(
                list(args), stdin=subprocess.DEVNULL, capture_output=True, text=True,
                timeout=8, env=dict(env), check=False,
            )
            return completed.returncode, completed.stdout

        if observer is None:
            observer = Observer(binary, run, __import__("os").environ)
        if observer.binary != binary:
            return "unavailable"
        return observer.check(window.window_id)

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
        confirm_window=confirm_window,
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


def _profile_actions(candidate: Any) -> list[tuple[str, float, float, float, float, float]]:
    from quietphone.backends.vision_tokens import profile_actions

    def measure(start: int, length: int) -> tuple[float, float, float, float] | None:
        part, error = candidate.boundingBoxForRange_error_((start, length), None)
        if error or part is None:
            return None
        b = part.boundingBox()
        return float(b.origin.x), float(b.origin.y), float(b.size.width), float(b.size.height)

    return profile_actions(str(candidate.string()), float(candidate.confidence()), measure)


def _read_capture(
    path: Path, window: Window, command: str, poll: FramePoll | None = None
) -> list[OcrToken]:
    def read() -> list[OcrToken]:
        # Sparse Korean search and chat controls need the fixed language order.
        return _read_vision(
            path, window.width, window.height, chat=command == "chat",
            auto_language=command in {"find", "verify", "wait", "tap"},
            text_only=command in {"verify", "wait"},
            recover_caption=command in {"find", "verify", "wait"},
        )

    return poll.read(path, window, command, read) if poll is not None else read()


def _read_vision(
    path: Path, width: float, height: float, *, chat: bool = False,
    auto_language: bool = False, text_only: bool = False, recover_caption: bool = False,
) -> list[OcrToken]:
    # PyObjC resolves these framework symbols dynamically.
    vision: Any = __import__("Vision")
    foundation: Any = __import__("Foundation")

    request = vision.VNRecognizeTextRequest.alloc().init()
    request.setRecognitionLanguages_(["ko-KR", "en-US"])
    request.setRecognitionLevel_(vision.VNRequestTextRecognitionLevelAccurate)
    if auto_language and hasattr(request, "setAutomaticallyDetectsLanguage_"):
        request.setAutomaticallyDetectsLanguage_(True)
    url = foundation.NSURL.fileURLWithPath_(str(path))
    handler = vision.VNImageRequestHandler.alloc().initWithURL_options_(url, None)
    ok, _error = handler.performRequests_error_([request], None)
    if not ok:
        raise RuntimeError("Vision could not read the capture")
    from quietphone.backends.vision_tokens import tokens_from_normalized

    rows: list[tuple[str, float, float, float, float, float]] = []
    for observation in request.results() or []:
        top = observation.topCandidates_(1)
        if not top:
            continue
        if chat:
            parts = _profile_actions(top[0])
            if parts:
                rows.extend(parts)
                continue
        box = observation.boundingBox()
        rows.append(
            (
                str(top[0].string()),
                float(top[0].confidence()),
                float(box.origin.x),
                float(box.origin.y),
                float(box.size.width),
                float(box.size.height),
            )
        )
    from quietphone.home_icons import FRAME_WIDTH, annotate_icons

    tokens = tokens_from_normalized(rows, width, height)
    if chat:
        from quietphone.chat_screen import analyze_chat, isolate_input
        from quietphone.matching import screen_blocks_input

        if screen_blocks_input(tokens):
            return tokens
        chat_panel = analyze_chat(
            tokens, _icon_pixels(url, round(height * FRAME_WIDTH / width)), width, height
        )
        return isolate_input(
            chat_panel, width, lambda region: _detail_vision(url, width, height, region)
        )
    if {"도크", "빠른 명령"} <= {t.text for t in tokens}:
        from quietphone.backends.vision_tokens import merge_detail
        from quietphone.room_map import annotate_panel

        panel = annotate_panel(
            tokens, _icon_pixels(url, round(height * (FRAME_WIDTH / width))), FRAME_WIDTH
        )
        if panel.evidence["number_one"]:
            cx, cy = panel.evidence["badges"][0]
            scale = width / FRAME_WIDTH
            box = ((cx - 30) * scale, (cy + 13) * scale, 60 * scale, 28 * scale)
            panel[:] = merge_detail(tokens, _detail_vision(url, width, height, box))
        else:
            panel[:] = merge_detail(tokens, _detail_vision(url, width, height))
        return panel
    # Only geometry is optional. The room-detail pass can add safety cues.
    if not text_only:
        tokens = annotate_icons(
            tokens, width, height, lambda: _icon_pixels(url, round(height * (FRAME_WIDTH / width)))
        )
    if recover_caption:
        from quietphone.backends.caption_gap import supplement

        return supplement(
            tokens, width, height, lambda box: _detail_vision(url, width, height, box, box_zoom=1)
        )
    return tokens


def _icon_pixels(url: Any, rows: int) -> bytearray:
    """Downsample the same private PNG as Vision. There is no second window capture."""
    from quietphone.home_icons import FRAME_WIDTH

    if not FRAME_WIDTH <= rows <= 3 * FRAME_WIDTH:
        raise ValueError("Unsupported mirror aspect ratio")
    quartz = _quartz()
    source = quartz.CGImageSourceCreateWithURL(url, None)
    if source is None:
        raise RuntimeError("Unreadable frame")
    image = quartz.CGImageSourceCreateImageAtIndex(source, 0, None)
    if image is None:
        raise RuntimeError("Unreadable image")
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


def _detail_vision(
    url: Any,
    width: float,
    height: float,
    box_local: tuple[float, float, float, float] | None = None,
    *, box_zoom: int = 6,
) -> list[OcrToken]:
    """Read a small control in the original image. No new capture or file write."""
    vision: Any = __import__("Vision")
    q = _quartz()
    source = q.CGImageSourceCreateWithURL(url, None)
    image = q.CGImageSourceCreateImageAtIndex(source, 0, None)
    iw, ih = q.CGImageGetWidth(image), q.CGImageGetHeight(image)
    top = round(ih * 0.29)
    bottom = round(ih * 0.802)
    left, span, zoom = 0, iw, 3
    if box_local:
        x, y, bw, bh = box_local
        left, top, span, bottom = (
            round(x * iw / width),
            round(y * ih / height),
            round(bw * iw / width),
            round((y + bh) * ih / height),
        )
        if left < 0 or left + span > iw or top < 0 or bottom > ih:
            return []
        zoom = box_zoom
    crop = q.CGImageCreateWithImageInRect(image, ((left, top), (span, bottom - top)))
    w, h = span * zoom, (bottom - top) * zoom
    # The small read-only caption pass can encounter an intentionally empty cell.
    # Only a byte-identical solid fill can skip OCR. Keep all faint marks.
    pixels = bytearray(w * h * 4) if zoom == 1 else None
    ctx = q.CGBitmapContextCreate(
        pixels, w, h, 8, 4 * w, q.CGColorSpaceCreateDeviceRGB(), q.kCGImageAlphaPremultipliedLast
    )
    q.CGContextSetInterpolationQuality(ctx, q.kCGInterpolationHigh)
    q.CGContextDrawImage(ctx, ((0, 0), (w, h)), crop)
    if pixels is not None and pixels == pixels[:4] * (w * h):
        return []
    detail = q.CGBitmapContextCreateImage(ctx)
    request = vision.VNRecognizeTextRequest.alloc().init()
    request.setRecognitionLanguages_(["ko-KR", "en-US"])
    request.setRecognitionLevel_(vision.VNRequestTextRecognitionLevelAccurate)
    request.setMinimumTextHeight_(0.005)
    handler = vision.VNImageRequestHandler.alloc().initWithCGImage_options_(detail, None)
    ok, _ = handler.performRequests_error_([request], None)
    if not ok:
        raise RuntimeError("Could not read small controls")
    result = []
    for observation in request.results() or []:
        labels = observation.topCandidates_(1)
        if not labels:
            continue
        box = observation.boundingBox()
        result.append(
            OcrToken(
                str(labels[0].string()),
                float(labels[0].confidence()),
                (left + (box.origin.x + box.size.width / 2) * span) * width / iw,
                (top + (1 - box.origin.y - box.size.height / 2) * (bottom - top)) * height / ih,
                box.size.width * span * width / iw,
                box.size.height * (bottom - top) * height / ih,
            )
        )
    return result
