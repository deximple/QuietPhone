"""Paired first-answer timings using synthetic screens and a simulated host.

Run from the checkout on macOS with a second, extracted QuietPhone version.
Only the candidate and baseline Python packages differ between arms.
"""

import argparse
import json
import math
import os
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]


def child(path: Path, delay_ms: int) -> None:
    from tests.unit.test_operating_path import World, busy_mac

    from quietphone import __version__
    from quietphone.backends.live_mac import _read_capture
    from quietphone.models import Window

    world = World(path.parent, window=Window(123, 456, "", 0, 0, 400, 866))
    world.real_time = True
    stamps = []
    services = world.platform._services
    # Match the live adapter's framework import points without calling any
    # real window, permission, focus, capture or event API.
    permissions = services.permissions

    def hit_testing_available():
        import AppKit  # noqa: F401

        return True

    def read_permissions():
        import ApplicationServices  # noqa: F401
        import Quartz  # noqa: F401

        return permissions()

    services.hit_testing_available = hit_testing_available
    services.permissions = read_permissions
    worker = None
    if hasattr(services, "prepare_reader"):
        from quietphone.backends.vision_process import VisionProcess

        worker = VisionProcess()
        if not delay_ms and hasattr(services, "preload_reader"):
            services.preload_reader = lambda: worker.start(warm=False)
        services.prepare_reader = lambda: worker.start(warm=bool(delay_ms))
        services.end_observation = worker.close

    def focus(w):
        stamps.append(time.perf_counter_ns())
        busy_mac(w)

    def confirm(_window):
        world._read("confirm")
        if not delay_ms:
            return "unavailable"
        time.sleep(delay_ms / 1000)
        return "confirmed"

    read_ms: list[float] = []

    def read(window, command, poll):
        import objc

        start = time.perf_counter_ns()
        with objc.autorelease_pool():
            if worker is None:
                tokens = _read_capture(path, window, command, poll)
            else:
                tokens = _read_capture(path.read_bytes(), window, command, poll, reader=worker)
        read_ms.append(ms(start))
        return tokens

    services.confirm_window = confirm
    world.hooks["focus"] = focus
    services.recognize_frame = read
    result, code = world.run("find", "설정", "Clock", "--exact")
    if (
        code
        or not result["ok"]
        or result["delivery"] != "not_attempted"
        or result["data"]["counts"] != [1, 1]
        or world.sent
        or world.reads.count("confirm") != 1
        or len(read_ms) != 1
        or not result["focus"]["human_activity_observed"]
    ):
        raise RuntimeError("Wrong answer or observation count")
    grid = path.stem.startswith("grid")
    if grid and result["data"]["matches"][0]["target"] != "home-icon":
        raise RuntimeError("Icon not measured")
    gaps = [(t2 - t1) / 1e6 for t1, t2 in zip(stamps, stamps[1:])]
    print(
        json.dumps(
            {
                "version": __version__,
                "read_ms": read_ms[0],
                "max_gap_ms": round(max(gaps), 4),
                "samples": len(stamps),
                "preflight_ms": result["data"]["timing_ms"]["preflight"],
            }
        )
    )


def ms(start: int) -> float:
    return round((time.perf_counter_ns() - start) / 1e6, 4)


def stats(values: list[float]) -> dict[str, float]:
    return {
        "p50": round(statistics.median(values), 4),
        "p95": sorted(values)[math.ceil(0.95 * len(values)) - 1],
        "max": max(values),
    }


def run(
    baseline: Path, samples: int, delay: int, folder: Path, reference: str = "0.7.0"
) -> dict[str, Any]:
    from tests.unit.test_native_vision import synthetic_page

    from quietphone import __version__

    fixtures = []
    for grid in (True, False):
        for dark in (False, True):
            p = folder / f"{'grid' if grid else 'list'}-{int(dark)}.png"
            synthetic_page(p, grid=grid, dark=dark, scale=2 if dark else 3)
            fixtures.append(p)

    rows: dict[str, list[dict[str, Any]]] = {"baseline": [], "candidate": []}
    for pair in range(samples):
        fixture = fixtures[(pair + pair // 4) % 4]
        for name in list(rows) if pair % 2 == 0 else list(reversed(rows)):
            package = baseline if name == "baseline" else ROOT / "src"
            env = {**os.environ, "PYTHONPATH": os.pathsep.join([str(package), str(ROOT)])}
            start = time.perf_counter_ns()
            raw = subprocess.check_output(
                [
                    sys.executable,
                    str(Path(__file__).resolve()),
                    "--child",
                    str(fixture),
                    "--helper-ms",
                    str(delay),
                ],
                timeout=35,
                env=env,
            )
            total_ms = ms(start)
            row = json.loads(raw)
            if row["version"] != (reference if name == "baseline" else __version__):
                raise RuntimeError("Unexpected package version")
            rows[name].append(dict(pair=pair, fixture=fixture.stem, total_ms=total_ms, **row))
    metrics = ("total_ms", "read_ms", "max_gap_ms", "preflight_ms")
    return {
        "helper_ms": delay,
        "summary": {
            name: {k: stats([r[k] for r in runs]) for k in metrics} for name, runs in rows.items()
        },
        "rows": rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--baseline", type=Path, help="Directory containing the reference quietphone/"
    )
    parser.add_argument("--reference", choices=("0.6.0", "0.7.0"), default="0.7.0")
    parser.add_argument("--samples", type=int, choices=range(1, 101), metavar="N", default=30)
    parser.add_argument("--helper-ms", type=int, choices=range(0, 3001), metavar="MS", default=750)
    parser.add_argument("--child", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.child:
        child(args.child, args.helper_ms)
        return
    if not args.baseline or not (args.baseline / "quietphone" / "__init__.py").is_file():
        parser.error("Supply a checkout src directory or an unpacked wheel")
    with tempfile.TemporaryDirectory(prefix="qp-first-") as tmp:
        print(
            json.dumps(
                run(
                    args.baseline.resolve(), args.samples, args.helper_ms, Path(tmp), args.reference
                ),
                indent=2,
            )
        )


if __name__ == "__main__":
    main()
