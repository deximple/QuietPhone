"""Compare fresh Clock caption reads on our synthetic, nonactivating Mac window.

Only the pinned capture and OCR functions are loaded. No iPhone discovery,
driver initialization, fallback capture, app activation, speech or input.
"""

import argparse
import ast
import hashlib
import json
import math
import statistics
import subprocess
import tempfile
from collections.abc import Callable
from pathlib import Path
from time import perf_counter
from typing import Any

from benchmark_grouped import REVISION, reference
from benchmark_live_frames import owned

from quietphone.backends.benchmark_image import page
from quietphone.backends.frame_poll import FramePoll
from quietphone.backends.live_mac import _live_services
from quietphone.config import MIN_CONFIDENCE
from quietphone.matching import screen_blocks_input, whole_labels
from quietphone.models import Window
from quietphone.targets import resolve_target

BACKGROUND_SHA256 = "fbff9e12871a765618eacd569ccfbe6680227c53521f450849dfc624cff70903"


def capture_function(module: Path, fixture: dict[str, int]) -> Callable[..., Any]:
    source = module.read_bytes()
    if hashlib.sha256(source).hexdigest() != BACKGROUND_SHA256:
        raise ValueError(f"Expected src/phone_harness/background.py at {REVISION}")
    tree = ast.parse(source)
    (capture,) = [
        node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "capture"
    ]

    def reject(*_args: Any) -> None:
        raise RuntimeError("Only the fixture's first native capture is allowed.")

    scope = {
        "Quartz": __import__("Quartz"),
        "find_window": lambda: fixture,
        "ensure_window": reject,
        "_screencapture": reject,
    }
    exec(compile(ast.Module([capture], []), "background.py", "exec"), scope)
    return scope["capture"]


def label_ok(confidence: float, x: float, y: float) -> bool:
    # The generated face is centred at (247, 128). Its caption is below it.
    return confidence >= MIN_CONFIDENCE and abs(x - 247) <= 3 and abs(y - 171) <= 4


def trial(program: Path, root: Path, count: int, dark: bool, scale: int) -> dict[str, Any]:
    picture = program.with_suffix(".png")
    picture.write_bytes(page(scale=scale, dark=dark))
    png = program.with_name("phone-harness.png")
    recognize = reference(root / "ocr.py")
    objc: Any = __import__("objc")
    services = _live_services()
    live = services.recognize_live_frame
    assert live is not None
    with subprocess.Popen(
        [program, picture], stdin=subprocess.PIPE, stdout=subprocess.PIPE
    ) as child:
        assert child.stdout and child.stdin
        try:
            number = int(child.stdout.readline(32))
            win = Window(child.pid, number, "", 0, 0, 400, 866)
            # Both methods receive local points relative to the same generated window.
            capture = capture_function(
                root / "background.py", {"x": 0, "y": 0, "w": 400, "h": 866, "id": number}
            )

            def read(method: str) -> dict[str, Any]:
                owned(child, number)
                with objc.autorelease_pool():
                    start = perf_counter()
                    if method == "reference":
                        name, bounds = capture(str(png), retries=0)
                        rows = [r for r in recognize(name, bounds) if r["text"] == "Clock"]
                        ok = len(rows) == 1 and label_ok(
                            rows[0]["confidence"], rows[0]["x"], rows[0]["y"]
                        )
                        geometry = None
                    else:
                        tokens = live(win, "tap", FramePoll(measure_only=True))
                        hits = whole_labels(tokens, "Clock")
                        ok = len(hits) == 1 and label_ok(hits[0].confidence, hits[0].x, hits[0].y)
                        target = resolve_target(hits[0], win, "home-icon") if ok else None
                        geometry = (
                            target is not None
                            and not screen_blocks_input(tokens)
                            and abs(target.point[0] - 247) <= 2
                            and abs(target.point[1] - 128) <= 2
                        )
                    elapsed = round(1000 * (perf_counter() - start), 3)
                owned(child, number)
                return {"ms": elapsed, "caption": ok, "icon": geometry}

            def pair(i: int) -> dict[str, Any]:
                order = ("reference", "quietphone")
                return {name: read(name) for name in (order if i % 2 == 0 else reversed(order))}

            warmup = pair(1)
            pairs = [pair(i) for i in range(count)]
        finally:
            child.stdin.close()
            services.end_observation()
    return {"dark": dark, "source_scale": scale, "warmup": warmup, "pairs": pairs}


def summarize(cases: list[dict[str, Any]]) -> dict[str, Any]:
    rows = [row for case in cases for row in case["pairs"]]
    agreed = [row for row in rows if all(value["caption"] for value in row.values())]
    result: dict[str, Any] = {
        "pairs": len(rows),
        "both_correct": len(agreed),
        "icons": sum(row["quietphone"]["icon"] for row in rows),
    }
    for name in ("reference", "quietphone"):
        times = sorted(row[name]["ms"] for row in agreed)
        result[name] = {
            "captions": sum(row[name]["caption"] for row in rows),
            "median_ms": round(statistics.median(times), 3) if times else None,
            "p95_ms": times[math.ceil(0.95 * len(times)) - 1] if times else None,
        }
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path, help="Pinned src/phone_harness directory")
    parser.add_argument("--pairs", type=int, choices=range(2, 31), default=8)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="quietphone-grid-") as directory:
        program = Path(directory) / "FrameFixture"
        subprocess.run(
            ["/usr/bin/swiftc", Path(__file__).with_name("FrameFixture.swift"), "-o", program],
            check=True,
        )
        cases = [
            trial(program, args.reference, args.pairs, dark, scale)
            for scale in (1, 2, 3)
            for dark in (True, False)
        ]
    summary = summarize(cases)
    print(json.dumps({"synthetic": True, "revision": REVISION, "summary": summary, "cases": cases}))
    if summary["icons"] != summary["pairs"] or summary["both_correct"] != summary["pairs"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
