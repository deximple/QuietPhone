"""Time both full-resolution tap readers on this script's synthetic window.

No phone discovery, device approval, events or microphone. The fixture supplies its own
window number. No external window IDs or images can be selected. Requires macOS screen
recording permission. A failed reading is counted even if both methods agreed on it.
"""

import argparse
import json
import math
import statistics
import subprocess
import tempfile
from pathlib import Path
from time import perf_counter
from typing import Any

from quietphone.backends.benchmark_image import page
from quietphone.backends.frame_poll import FramePoll
from quietphone.backends.live_mac import _live_services
from quietphone.config import MIN_CONFIDENCE
from quietphone.matching import screen_blocks_input, whole_labels
from quietphone.models import OcrToken, Window
from quietphone.targets import resolve_target

EXPECTED = {"Clock": (247, 128), "설정": (153, 234)}


def verdict(words: list[OcrToken], window: Window) -> str:
    if screen_blocks_input(words):
        return "blocked"
    for name, (x, y) in EXPECTED.items():
        found = whole_labels(words, name)
        if len(found) != 1 or found[0].confidence < MIN_CONFIDENCE or found[0].detail_only:
            return "unresolved"
        item = resolve_target(found[0], window, "home-icon")
        if item is None:
            return "unresolved"
        if abs(item.point[0] - x) > 2 or abs(item.point[1] - y) > 2:
            return "wrong_icon"
    return "correct"


def owned(child: subprocess.Popen[bytes], number: int) -> None:
    q: Any = __import__("Quartz")
    if child.poll() is not None or number <= 0:
        raise RuntimeError("The fixture exited.")
    windows = q.CGWindowListCopyWindowInfo(q.kCGWindowListOptionIncludingWindow, number)
    if (
        not windows
        or len(windows) != 1
        or windows[0].get("kCGWindowOwnerPID") != child.pid
        or windows[0].get("kCGWindowNumber") != number
    ):
        raise RuntimeError("Missing or changed fixture.")


def trial(program: Path, count: int, *, dark: bool, scale: int) -> dict[str, Any]:
    image = program.with_suffix(".png")
    image.write_bytes(page(scale=scale, dark=dark))
    services = _live_services()
    methods = {"file": services.recognize_frame, "memory": services.recognize_live_frame}
    with subprocess.Popen([program, image], stdin=subprocess.PIPE, stdout=subprocess.PIPE) as child:
        assert child.stdout and child.stdin
        try:
            number = int(child.stdout.readline(32))
            # The in-memory reader accepts the same portrait Window value as in unit
            # tests. Only the private fixture PID and its own ID reach either reader.
            fixture = Window(child.pid, number, "", 0, 0, 400, 866)

            def read(method: str) -> dict[str, Any]:
                owned(child, number)
                observe = methods[method]
                if observe is None:
                    raise RuntimeError("Missing reader.")
                timer = FramePoll(measure_only=True)
                start = perf_counter()
                words = observe(fixture, "tap", timer)
                elapsed = round(1000 * (perf_counter() - start), 3)
                owned(child, number)
                return {
                    "ms": elapsed,
                    "verdict": verdict(words, fixture),
                    "io_ms": timer.timing()["timing_ms"],
                }

            warmup = {name: read(name) for name in methods}
            rows = []
            for i in range(count):
                order = tuple(methods) if i % 2 == 0 else tuple(reversed(methods))
                rows.append({name: read(name) for name in order})
        finally:
            child.stdin.close()
            services.end_observation()
    stats = {}
    for key in methods:
        values = sorted(pair[key]["ms"] for pair in rows)
        stats[key] = {
            "median_ms": round(statistics.median(values), 3),
            "p95_ms": values[math.ceil(0.95 * count) - 1],
            "correct": sum(pair[key]["verdict"] == "correct" for pair in rows),
        }
    stats["mismatches"] = sum(pair["file"]["verdict"] != pair["memory"]["verdict"] for pair in rows)
    return {"dark": dark, "source_scale": scale, "warmup": warmup, "stats": stats, "pairs": rows}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pairs", type=int, default=12, choices=range(2, 31))
    parser.add_argument("--source-scale", type=int, default=2, choices=(1, 2, 3))
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="quietphone-frame-") as folder:
        program = Path(folder) / "FrameFixture"
        subprocess.run(
            ["/usr/bin/swiftc", Path(__file__).with_name("FrameFixture.swift"), "-o", program],
            check=True,
        )
        tests = [trial(program, args.pairs, dark=d, scale=args.source_scale) for d in (True, False)]
    print(json.dumps({"synthetic": True, "cases": tests}, indent=2))
    if any(
        pair[m]["verdict"] != "correct"
        for case in tests
        for pair in [case["warmup"], *case["pairs"]]
        for m in ("memory", "file")
    ):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
