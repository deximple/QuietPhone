"""Group eight generated icon labels in one call per reader. Never access a window."""

import argparse
import hashlib
import json
import math
import statistics
import tempfile
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from quietphone.backends.benchmark_image import page
from quietphone.backends.live_mac import _read_capture
from quietphone.backends.native_vision import image_data
from quietphone.backends.vision_process import VisionProcess
from quietphone.backends.window_image import encode_image
from quietphone.checked_read import HomeGrid
from quietphone.config import MIN_CONFIDENCE
from quietphone.matching import screen_blocks_input, whole_label_groups
from quietphone.models import Window
from quietphone.targets import resolve_target

# Pin the unmodified, standalone Phone Harness OCR module. No driver or device integration.
REVISION = "8f1e0ffb6adbceab5c869fb0e8922cbfbf7319a0"
DIGEST = "e29a307a70e028e4a12489a760dcedde1c3d12271459d48c8ab247ef60f4861e"
LABELS = ("Maps", "Notes", "Files", "Music", "Books", "Store", "Mail", "Photos", "Calendar")
EXPECTED = [True] * 8 + [False]
WINDOW = Window(1, 1, "", 0, 0, 400, 866)


def reference(path: Path) -> Callable[..., list[dict[str, Any]]]:
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != DIGEST:
        raise ValueError(f"Expected src/phone_harness/ocr.py at {REVISION}")
    scope: dict[str, Any] = {}
    exec(compile(raw, "phone_harness/ocr.py", "exec"), scope)
    return scope["recognize"]


def frame(scenario: str, n: int) -> bytes:
    """Move a hand, alternate themes, or also change both ends of every frame."""
    q: Any = __import__("Quartz")
    foundation: Any = __import__("Foundation")
    dark = scenario == "clock" or n % 2 == 0
    src = q.CGImageSourceCreateWithData(image_data(page(dark=dark)), None)
    img = q.CGImageSourceCreateImageAtIndex(src, 0, None)
    ctx = q.CGBitmapContextCreate(
        None, 800, 1732, 8, 3200, q.CGColorSpaceCreateDeviceRGB(), q.kCGImageAlphaPremultipliedLast
    )
    q.CGContextDrawImage(ctx, ((0, 0), (800, 1732)), img)
    angle = n * math.tau / 60
    x, y = 494, 2 * (866 - 128)
    q.CGContextSetRGBStrokeColor(ctx, 0.05, 0.05, 0.15, 1)
    q.CGContextSetLineWidth(ctx, 3)
    q.CGContextMoveToPoint(ctx, x, y)
    q.CGContextAddLineToPoint(ctx, x + 23 * math.sin(angle), y + 23 * math.cos(angle))
    q.CGContextStrokePath(ctx)
    if scenario == "scattered":
        # Exactly two themes would allow a recent appearance to return. Add
        # separate moving marks near the status bar and dock to require full OCR.
        q.CGContextSetRGBFillColor(ctx, 0.4, 0.55, 0.72, 1)
        for y in (32, 1692):
            q.CGContextFillEllipseInRect(ctx, ((40 + n * 11, y), (10, 10)))
    return encode_image(q, foundation, q.CGBitmapContextCreateImage(ctx))


def read_home(raw: bytes, grid: HomeGrid, worker: VisionProcess) -> list[bool]:
    grid.poll.request(LABELS)
    grid.poll.reset_timing()
    tokens = _read_capture(raw, WINDOW, "home", grid.poll, reader=worker)
    if screen_blocks_input(tokens) or not grid.check(tokens, WINDOW):
        raise RuntimeError("Synthetic Home check rejected")
    groups = whole_label_groups(tokens, LABELS)
    if any(len(group) > 1 for group in groups):
        raise RuntimeError("Duplicate synthetic label")
    return [
        len(group) == 1
        and group[0].confidence >= MIN_CONFIDENCE
        and not group[0].detail_only
        and resolve_target(group[0], WINDOW, "home-icon") is not None
        for group in groups
    ]


def trial(
    recognize: Callable[..., list[dict[str, Any]]],
    path: Path,
    case: str,
    samples: int,
    worker: VisionProcess,
) -> dict[str, Any]:
    objc: Any = __import__("objc")
    grid = HomeGrid()
    rows: list[dict[str, Any]] = []
    previous = None
    for n in range(samples + 1):
        with objc.autorelease_pool():
            raw = frame(case, n)
            stamp = hashlib.sha256(raw).digest()
            if stamp == previous:
                raise RuntimeError("Expected visibly different frames")
            previous = stamp
            path.write_bytes(raw)
            record: dict[str, Any] = {"n": n}
            order = ["reference", "quietphone"]
            if n % 2:
                order.reverse()
            for arm in order:
                start = time.perf_counter_ns()
                if arm == "reference":
                    hits = recognize(str(path), {"x": 0, "y": 0, "w": 400, "h": 866})
                    found = [
                        sum(
                            item["text"] == label and item["confidence"] >= MIN_CONFIDENCE
                            for item in hits
                        )
                        == 1
                        for label in LABELS
                    ]
                else:
                    found = read_home(raw, grid, worker)
                record[arm] = round((time.perf_counter_ns() - start) / 1e6, 3)
                record[arm + "_correct"] = sum(a == b for a, b in zip(found, EXPECTED, strict=True))
            record["partial"] = grid.poll.partial
            record["alternate"] = getattr(grid.poll, "alternate", False)
            if grid.poll.reused:
                raise RuntimeError("Unexpected identical frame")
            if case == "scattered" and record["partial"]:
                raise RuntimeError("Distant changes require a full read")
            rows.append(record)
    steady = rows[1:]
    summary = {}
    for name in ("reference", "quietphone"):
        times = sorted(r[name] for r in steady)
        summary[name] = {
            "p50": round(statistics.median(times), 3),
            "p95": times[math.ceil(len(times) * 0.95) - 1],
            "correct": sum(r[name + "_correct"] for r in steady),
            "complete": sum(r[name + "_correct"] == len(LABELS) for r in steady),
        }
    return {
        "summary": summary,
        "partial": sum(r["partial"] for r in steady),
        "alternate": sum(r["alternate"] for r in steady),
        "wins": sum(r["quietphone"] < r["reference"] for r in steady),
        "warmup": rows[0],
        "pairs": steady,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", required=True, type=Path)
    parser.add_argument("--samples", type=int, choices=range(1, 61), default=30, metavar="N")
    args = parser.parse_args()
    recognize = reference(args.reference)
    report: dict[str, Any] = {"revision": REVISION, "sha256": DIGEST, "checks": len(LABELS)}
    worker = VisionProcess()
    try:
        with tempfile.TemporaryDirectory(prefix="qp-generated-") as directory:
            for case in ("clock", "theme", "scattered"):
                report[case] = trial(
                    recognize, Path(directory) / "generated.tiff", case, args.samples, worker
                )
        print(json.dumps(report, indent=2))
    finally:
        worker.close()


if __name__ == "__main__":
    main()
