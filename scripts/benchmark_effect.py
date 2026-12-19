"""Simulate tap verification with a deterministic clock, two real CLI versions and no OS input.

Run with PYTHONPATH=. uv run python scripts/benchmark_effect.py --baseline /path/to/0.7/src
A page becomes ready N ms after the first verification capture starts. Each
read returns the content present at its start. Times are model times, not
measurements of Apple Vision, a real phone or a real app.
"""

import argparse
import json
import math
import os
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

COSTS = (50, 100, 180, 250, 400)
READY = tuple(range(0, 1001, 50))


def simulate(root: Path) -> dict[str, Any]:
    from tests.unit.test_operating_path import World, tok

    from quietphone import __version__

    rows = []
    for cost in COSTS:
        for ready in READY:
            world = World(root).armed()
            starts: list[int] = []

            def capture(window: Any, command: str, poll: Any) -> Any:
                if poll is None:
                    return world.screen
                assert command == "tap"
                t = round(world.now * 1000)
                starts.append(t)
                world.now += cost / 1000
                # The word must be absent at the time of the original tap.
                return [tok("Done" if t - starts[0] >= ready else "Loading")]

            world.platform._services.recognize_frame = capture
            receipt, code = world.run("tap", "--text", "Settings", "--expect", "Done")
            if (
                code
                or receipt["effect"] != "verified"
                or receipt["delivery"] != "submitted"
                or receipt["retry_safe"]
                or world.kinds != [1, 2]
                or len(starts) < 2
                or starts[-2] - starts[0] < ready
                or starts[-1] - starts[-2] < 200
            ):
                raise RuntimeError("Verification or post invariant failed")
            rows.append(
                dict(
                    cost_ms=cost,
                    ready_ms=ready,
                    total_ms=round(world.now * 1000) - starts[0],
                    reads=len(starts),
                )
            )
    totals = sorted(row["total_ms"] for row in rows)
    return dict(
        version=__version__,
        rows=rows,
        p50=statistics.median(totals),
        p95=totals[math.ceil(0.95 * len(totals)) - 1],
        reads=sum(r["reads"] for r in rows),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--child", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.child:
        with tempfile.TemporaryDirectory() as folder:
            print(json.dumps(simulate(Path(folder))))
        return
    if not args.baseline or not (args.baseline / "quietphone" / "__init__.py").is_file():
        parser.error("Provide the directory containing the v0.7.0 package")
    root = Path(__file__).resolve().parents[1]
    report = {}
    for arm, source in (("baseline", args.baseline.resolve()), ("candidate", root / "src")):
        output = subprocess.check_output(
            [sys.executable, str(Path(__file__).resolve()), "--child"],
            timeout=60,
            env={**os.environ, "PYTHONPATH": os.pathsep.join((str(source), str(root)))},
        )
        report[arm] = json.loads(output)
    if report["baseline"]["version"] != "0.7.0" or report["candidate"]["version"] == "0.7.0":
        raise RuntimeError("Check the test versions")
    print(json.dumps({"simulated": True, **report}, indent=2))


if __name__ == "__main__":
    main()
