"""Measure read-only host operations or the CLI with fabricated screens and an event sink.

Run from a checkout using PYTHONPATH=. uv run python scripts/benchmark_observation.py.
No capture, live approval or device input. Host timings contain no window IDs or titles.
"""

import argparse
import json
import math
import tempfile
from collections.abc import Callable
from pathlib import Path
from statistics import median
from time import perf_counter_ns
from typing import Any

from quietphone import __version__


def stats(values: list[float]) -> dict[str, Any]:
    warm = values[1:]
    return {
        "first_ms": values[0],
        "warm_p50_ms": round(median(warm), 4),
        "warm_p95_ms": sorted(warm)[math.ceil(0.95 * len(warm)) - 1],
        "warm_ms": warm,
    }


def timed(work: Callable[[], Any]) -> tuple[Any, float]:
    start = perf_counter_ns()
    value = work()
    return value, round((perf_counter_ns() - start) / 1_000_000, 4)


def host(samples: int) -> dict[str, Any]:
    from quietphone.backends.live_mac import live_platform
    from quietphone.discovery import select_mirror

    platform = live_platform()
    checks, listings, spaces = [], [], []
    ready = 0
    for _ in range(samples + 1):
        flags, elapsed = timed(platform.input_checks)
        checks.append(elapsed)
        ready += int(all(flags.values()))
        windows, elapsed = timed(platform.list_windows)
        listings.append(elapsed)
        mirror, _ = select_mirror(windows, process_running=platform.process_running())
        if mirror is not None:
            _, elapsed = timed(lambda current=mirror: platform.mirror_on_screen(current))
            spaces.append(elapsed)
    return {
        "input_checks": stats(checks),
        "checks_passing": ready,
        "list_windows": stats(listings),
        "space_lookup": stats(spaces) if len(spaces) == samples + 1 else None,
        "unavailable_mirror_samples": samples + 1 - len(spaces),
    }


def simulated(samples: int, folder: Path) -> dict[str, Any]:
    import objc
    from tests.unit.test_native_vision import synthetic_page
    from tests.unit.test_operating_path import World, tok
    from tests.unit.test_search_path import (
        Events,
        _scrolling_results,
        app_results,
        empty,
        page,
        spotlight,
    )

    from quietphone.backends.live_mac import _read_capture
    from quietphone.models import Window
    from quietphone.session import capabilities

    window = Window(123, 456, "", 0, 0, 400, 866)
    files = [folder / "dark.png", folder / "light.png"]
    for i, path in enumerate(files):
        synthetic_page(path, dark=i == 0, grid=False)
    labels = ["Maps", "Clock", "Music", "Photos"]
    commands = ["separate", "find"]
    if "all" in capabilities()["data"].get("wait", {}).get("policies", []):
        commands.append("all")
    values: dict[str, list[float]] = {name: [] for name in commands}
    counts: dict[str, list[int]] = {name: [] for name in [*commands, "app", "pages"]}
    failures = {name: 0 for name in counts}

    for i in range(samples + 1):
        for name in commands[i % len(commands) :] + commands[: i % len(commands)]:
            world = World(folder, window=window)
            reads = 0

            def recognize(w, command, poll):
                nonlocal reads
                reads += 1
                with objc.autorelease_pool():
                    return _read_capture(files[i % 2], w, command, poll)

            world.platform._services.recognize_frame = recognize

            def exercise():
                if name == "separate":
                    reports = [world.run("wait", "--text", label, "--exact") for label in labels]
                    return all(
                        code == 0 and result["effect"] == "verified" for result, code in reports
                    )
                if name == "all":
                    result, code = world.run("wait", "--all", *labels)
                    return code == 0 and result["data"]["matched"] == labels
                result, code = world.run("find", *labels, "--exact")
                return (
                    code == 0
                    and result["data"]["counts"] == [1] * len(labels)
                    and all(m["confidence"] >= 0.5 for m in result["data"]["matches"])
                )

            success, elapsed = timed(exercise)
            values[name].append(elapsed)
            counts[name].append(reads)
            failures[name] += int(not success or bool(world.sent))

        # The next two scenarios only count work. Their OS and event sink are simulated.
        for task in ("app", "pages"):
            simulated_world: Any = World(folder).armed()
            events: Any = Events(simulated_world)
            simulated_world.platform._services.open_search = lambda: events
            simulated_world.platform._services.hit_at = lambda x, y: (
                simulated_world.window.window_id
            )
            if task == "app":
                simulated_world.screen = page()
                frames = iter([spotlight(), app_results()])
                events.on_keys = lambda w: setattr(w, "screen", next(frames))
                simulated_world.on_tap = lambda w: setattr(w, "screen", [tok("Opened", 120, 400)])
                report, code = simulated_world.run(
                    "search", "--app", "Example", "--expect-any", "Opened"
                )
                valid = simulated_world.kinds == [1, 2] and len(events.keys) == 6
            else:
                simulated_world.screen = empty()
                events.on_keys = lambda w: setattr(w, "screen", _scrolling_results(0))
                events.on_wheel = lambda w: setattr(
                    w, "screen", _scrolling_results(len(events.wheels) // 2)
                )
                report, code = simulated_world.run("search", "--text", "회의", "--pages", "3")
                valid = len(events.wheels) == 6 and report["data"].get("pages_scrolled") == 3
            failures[task] += int(code != 0 or not valid or report["effect"] != "verified")
            counts[task].append(report["data"].get("readings", 0))
    return {
        "file_to_cli": {key: stats(v) for key, v in values.items()},
        "reading_range": {key: [min(v), max(v)] for key, v in counts.items()},
        "failures": failures,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--host", action="store_true", help="Time macOS facts instead of simulated commands"
    )
    parser.add_argument("--samples", type=int, default=30, choices=range(1, 101), metavar="N")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="quietphone-bench-") as folder:
        data = host(args.samples) if args.host else simulated(args.samples, Path(folder))
    print(json.dumps({"quietphone": __version__, "warm_samples": args.samples, **data}, indent=2))
    if any(data.get("failures", {}).values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
