"""Compare four fresh reader processes with four requests over one local pipe.

Run with PYTHONPATH=. uv run --locked python scripts/benchmark_observe.py.
Only generated files, real Vision, a fake host and an event sink. Each child
uses the same source tree and Python environment.
"""

import argparse
import json
import math
import os
import select
import subprocess
import sys
import tempfile
from pathlib import Path
from statistics import median
from time import monotonic, perf_counter_ns
from typing import Any

STEPS = [
    (["find", "설정", "--exact"], {"find": ["설정"]}),
    (["wait", "--all", "Clock", "About"], {"all": ["Clock", "About"]}),
    (["verify", "--text", "설정", "--exact"], {"verify": "설정"}),
    (["wait", "--any", "About", "Bluetooth"], {"any": ["About", "Bluetooth"]}),
]


def child(folder: Path, index: int) -> int:
    import objc
    from tests.unit.test_operating_path import World

    from quietphone import cli
    from quietphone.backends.live_mac import _read_capture
    from quietphone.backends.vision_process import VisionProcess
    from quietphone.models import Window

    world = World(folder, window=Window(123, 456, "", 0, 0, 400, 866))
    frame = max(index, 0)
    worker = VisionProcess()
    services = world.platform._services
    services.monotonic = monotonic
    services.prepare_reader = lambda: worker.start(warm=False)
    services.end_observation = worker.close

    def read(win, command, poll):
        nonlocal frame
        path = folder / f"{frame}.png"
        frame += 1
        with objc.autorelease_pool():
            return _read_capture(path.read_bytes(), win, command, poll, reader=worker)

    world.platform._services.recognize_frame = read
    argv = ["observe"] if index < 0 else STEPS[index][0]
    code = cli.main([*argv, "--json"], platform=world.platform)
    count = len(STEPS) if index < 0 else 1
    if world.sent or frame != max(index, 0) + count or world.reads.count("confirm") != count:
        return 1
    return code


def elapsed(start: int) -> float:
    return round((perf_counter_ns() - start) / 1e6, 4)


def check(i: int, raw: bytes) -> None:
    result = json.loads(raw)
    if not result["ok"] or result["delivery"] != "not_attempted":
        raise RuntimeError(f"Step {i} refused")
    data = result["data"]
    if i == 0:
        valid = data["counts"] == [1] and data["matches"][0]["target"] == "home-icon"
    elif i == 2:
        valid = result["effect"] == "verified" and data["matches"][0]["text"] == "설정"
    else:
        valid = data["matched"] == (["Clock", "About"] if i == 1 else ["About"])
    if not valid:
        raise RuntimeError(f"Wrong answer at step {i}")


def trial(folder: Path, stream: bool, env: dict[str, str]) -> dict[str, Any]:
    prefix = [sys.executable, str(Path(__file__).resolve()), "--child", str(folder)]
    times = []
    start = tick = perf_counter_ns()
    if stream:
        with subprocess.Popen(
            [*prefix, "-1"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, env=env
        ) as p:
            assert p.stdin is not None and p.stdout is not None
            try:
                for i, (_, request) in enumerate(STEPS):
                    p.stdin.write(json.dumps(request).encode("ascii") + b"\n")
                    p.stdin.flush()
                    if not select.select([p.stdout], [], [], 45)[0]:
                        raise TimeoutError("Reader timed out")
                    check(i, p.stdout.readline())
                    times.append(elapsed(tick))
                    tick = perf_counter_ns()
                p.stdin.close()
                if p.wait(timeout=10) or p.stdout.read():
                    raise RuntimeError("Unexpected reader output or failed close")
            finally:
                if p.poll() is None:
                    p.kill()
    else:
        for i in range(len(STEPS)):
            raw = subprocess.check_output([*prefix, str(i)], env=env, timeout=45)
            check(i, raw)
            times.append(elapsed(tick))
            tick = perf_counter_ns()
    return {"total_ms": elapsed(start), "step_ms": times}


def stats(values: list[float]) -> dict[str, float]:
    return {
        "p50": round(median(values), 4),
        "p95": sorted(values)[math.ceil(0.95 * len(values)) - 1],
        "max": max(values),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--samples", type=int, default=30, choices=range(1, 101), metavar="N")
    parser.add_argument("--child", nargs=2, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.child:
        raise SystemExit(child(Path(args.child[0]), int(args.child[1])))

    from tests.unit.test_native_vision import synthetic_page

    from quietphone import __version__

    root = Path(__file__).resolve().parents[1]
    env = {**os.environ, "PYTHONPATH": os.pathsep.join([str(root / "src"), str(root)])}
    rows: dict[str, list[dict[str, Any]]] = {"single": [], "observe": []}
    with tempfile.TemporaryDirectory(prefix="qp-stream-") as tmp:
        folder = Path(tmp)
        for i in range(len(STEPS)):
            synthetic_page(folder / f"{i}.png", grid=i == 0, dark=i < 2, restored=i % 2 == 1)
        for pair in range(args.samples):
            for name in ("single", "observe") if pair % 2 == 0 else ("observe", "single"):
                rows[name].append(trial(folder, name == "observe", env))
    summary = {
        name: {
            "task": stats([r["total_ms"] for r in data]),
            "first": stats([r["step_ms"][0] for r in data]),
            "following": stats([t for r in data for t in r["step_ms"][1:]]),
        }
        for name, data in rows.items()
    }
    print(
        json.dumps(
            {"baseline": __version__, "version": __version__, "summary": summary, "rows": rows},
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
