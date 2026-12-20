"""Time permission loss and a pointer takeover with a synthetic helper and window.

This program never invokes the system window helper or looks at a real window.
Each child loads one package and times the guarded operation through cleanup.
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
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
CASES = ("expired", "takeover", "ready")
SCRIPT = """
import os, sys, time
from pathlib import Path
root = Path(__file__).parent
if sys.argv[1:3] == ['session', 'start']:
    assert '--no-trace' in sys.argv
    (root/'started').touch()
    print('{"ok":true,"data":{"session_id":"fixture"}}')
elif sys.argv[1:3] == ['session', 'end']:
    (root/'closed').touch()
    print('{}')
else:
    assert sys.argv[3] == 'snapshot' and '--interactive-only' in sys.argv
    (root/'snapshot').write_text(str(os.getpid()))
    time.sleep(float((root/'delay').read_text()))
    print('{"ok":true,"data":{"window":{"id":"w-271"},"app":"iPhone Mirroring","ref_count":0}}')
"""


def exercise(folder: Path, case: str, delay: int) -> dict[str, Any]:
    from tests.unit.test_operating_path import World

    from quietphone import __version__
    from quietphone.backends import live_mac
    from quietphone.models import IconBox, OcrToken

    helper = folder / "fixture"
    helper.write_text(f"#!{sys.executable}\n" + SCRIPT)
    helper.chmod(0o700)
    (folder / "delay").write_text(str(delay / 1000))
    world = World(folder).armed()
    world.real_time = True
    world.screen = [
        OcrToken(str(i) + " App", 1, x, 200, icon_grid=True, icon=IconBox(x, 154, 57, 57))
        for i, x in enumerate((58, 152, 242, 334))
    ]
    if case == "expired":
        world.now += 901
    hooks = world.platform._services
    hooks.process_epoch = lambda: world.epoch
    marker = folder / "snapshot"
    conflict = []

    def sample(w: Any) -> None:
        if case == "takeover" and not conflict and marker.exists():
            w.hit = w.window.window_id
            conflict.append(time.perf_counter_ns())

    world.hooks["focus"] = sample
    with patch.object(live_mac.shutil, "which", return_value=str(helper)):
        native = live_mac._live_services()
        hooks.confirm_window = native.confirm_window
        hooks.end_observation = native.end_observation
        if hasattr(native, "interrupt_confirmation"):
            hooks.interrupt_confirmation = native.interrupt_confirmation
        start = time.perf_counter_ns()
        result, _ = world.run("benchmark", "--home", "--samples", "1")
        finish = time.perf_counter_ns()
    expected = {"expired": "DEVICE_IDENTITY_UNVERIFIED", "takeover": "HUMAN_ACTIVE", "ready": None}[
        case
    ]
    if (
        result["code"] != expected
        or result["ok"] != (case == "ready")
        or world.sent
        or world.reads.count("ocr_start") != int(case == "ready")
        or (folder / "closed").exists() != (folder / "started").exists()
        or bool(conflict) != (case == "takeover")
    ):
        raise RuntimeError("Unexpected fixture outcome")
    return {
        "version": __version__,
        "case": case,
        "delay_ms": delay,
        "snapshot": marker.exists(),
        "total_ms": round((finish - start) / 1e6, 3),
        "yield_ms": round((finish - conflict[0]) / 1e6, 3) if conflict else None,
    }


def stats(values: list[float]) -> dict[str, float]:
    return {
        "p50": round(statistics.median(values), 3),
        "p95": sorted(values)[math.ceil(0.95 * len(values)) - 1],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--candidate", type=Path, default=ROOT / "src")
    parser.add_argument("--samples", type=int, default=12, choices=range(1, 61), metavar="N")
    parser.add_argument("--delay-ms", type=int, default=750, choices=range(100, 5001), metavar="MS")
    parser.add_argument("--child", choices=CASES, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.child:
        with tempfile.TemporaryDirectory(prefix="qp-handoff-") as tmp:
            print(json.dumps(exercise(Path(tmp), args.child, args.delay_ms)))
        return
    if not args.baseline or any(
        not (folder / "quietphone" / "__init__.py").is_file()
        for folder in (args.baseline, args.candidate)
    ):
        parser.error("Provide package directories containing quietphone/")
    runs: dict[str, list[dict[str, Any]]] = {"baseline": [], "candidate": []}
    for pair in range(args.samples):
        for i, case in enumerate(CASES):
            for name in list(runs)[:: 1 if (pair + i) % 2 == 0 else -1]:
                folder = args.baseline if name == "baseline" else args.candidate
                env = {
                    **os.environ,
                    "PYTHONPATH": os.pathsep.join([str(folder.resolve()), str(ROOT)]),
                }
                proc = subprocess.check_output(
                    [
                        sys.executable,
                        str(Path(__file__).resolve()),
                        "--child",
                        case,
                        "--delay-ms",
                        str(args.delay_ms),
                    ],
                    env=env,
                    timeout=20,
                )
                runs[name].append({"pair": pair, **json.loads(proc)})
    summary = {}
    for name, rows in runs.items():
        current = {}
        for case in CASES:
            subset = [r for r in rows if r["case"] == case]
            current[case] = {
                "total_ms": stats([r["total_ms"] for r in subset]),
                "snapshots": sum(r["snapshot"] for r in subset),
            }
            if case == "takeover":
                current[case]["yield_ms"] = stats([r["yield_ms"] for r in subset])
        summary[name] = current
    print(json.dumps({"summary": summary, "rows": runs}, indent=2))


if __name__ == "__main__":
    main()
