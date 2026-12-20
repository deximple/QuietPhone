"""Compare sequential preview replies to the same eight final phrases.

Use one Python executable, rotate the three runs, include startup and exit in
the batch timer and wait for every reply before sending the next phrase.
No microphone, speech recognition, phone, or live application.
"""

import argparse
import json
import math
import os
import select
import statistics
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CASES = (
    ("설정이랑 시계 찾아 줘", "find", ["설정", "시계"]),
    ("Find Maps and Weather", "find", ["Maps", "Weather"]),
    ("시계 실행해 줘", "open", ["시계"]),
    ("Show Camera", "find", ["Camera"]),
    ("날씨하고 지도 찾아 주세요", "find", ["날씨", "지도"]),
    ("Open Settings", "open", ["Settings"]),
    ("달력 찾아 줘", "find", ["캘린더"]),
    ("Cancel", "cancel", []),
)


def stats(values: list[float]) -> dict[str, float]:
    return {
        "p50": round(statistics.median(values), 3),
        "p95": sorted(values)[math.ceil(0.95 * len(values)) - 1],
    }


def version(root: Path) -> str:
    if not (root / "quietphone/__init__.py").is_file():
        raise ValueError("Expected a package directory containing quietphone/")
    return json.loads(
        subprocess.check_output(
            [sys.executable, "-P", "-s", "-m", "quietphone", "--version", "--json"],
            env={**os.environ, "PYTHONPATH": str(root.resolve())},
            timeout=8,
        )
    )["data"]["version"]


def batch(root: Path, stream: bool) -> dict[str, Any]:
    env = {**os.environ, "PYTHONPATH": str(root.resolve()), "PYTHONUTF8": "1"}
    argv = [sys.executable, "-P", "-s", "-m", "quietphone", "voice"]
    argv += ["--stream" if stream else "--stdin", "--json"]
    times: list[float] = []
    proc = None
    start = time.perf_counter_ns()
    try:
        for phrase, action, labels in CASES:
            since = time.perf_counter_ns()
            if proc is None:
                proc = subprocess.Popen(
                    argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, env=env
                )
            assert proc.stdin and proc.stdout
            proc.stdin.write((phrase + "\n").encode())
            proc.stdin.flush()
            if not stream:
                proc.stdin.close()
            if not select.select([proc.stdout], [], [], 8)[0]:
                raise TimeoutError("No preview reply")
            response = json.loads(proc.stdout.readline())
            times.append(round((time.perf_counter_ns() - since) / 1e6, 3))
            data = response["data"]
            if (
                not response["ok"]
                or response["delivery"] != "not_attempted"
                or not data["preview"]
                or data["intent"] != action
                or data["labels"] != labels
            ):
                raise RuntimeError("Unexpected preview")
            if not stream or action == "cancel":
                proc.stdin.close()
                if proc.wait(timeout=5) or proc.stdout.read():
                    raise RuntimeError("Unexpected exit or extra reply")
                proc.stdout.close()
                proc = None
        elapsed = round((time.perf_counter_ns() - start) / 1e6, 3)
        return {"batch_ms": elapsed, "reply_ms": times}
    finally:
        if proc is not None:
            proc.kill()
            proc.wait()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, default=ROOT / "src")
    parser.add_argument("--samples", type=int, default=12, choices=range(1, 61), metavar="N")
    args = parser.parse_args()
    versions = {"baseline": version(args.baseline), "candidate": version(args.candidate)}
    variants = ["baseline", "candidate", "stream"]
    runs: dict[str, list[dict[str, Any]]] = {key: [] for key in variants}
    for pair in range(args.samples):
        i = pair % 3
        order = variants[i:] + variants[:i]
        for key in order if pair % 2 == 0 else reversed(order):
            root = args.baseline if key == "baseline" else args.candidate
            runs[key].append({"pair": pair, **batch(root, key == "stream")})
    summary = {
        key: {
            "batch_ms": stats([r["batch_ms"] for r in values]),
            "first_ms": stats([r["reply_ms"][0] for r in values]),
            "remaining_ms": stats([t for r in values for t in r["reply_ms"][1:]]),
            "correct": sum(len(r["reply_ms"]) for r in values),
        }
        for key, values in runs.items()
    }
    print(json.dumps({"versions": versions, "summary": summary, "rows": runs}, indent=2))


if __name__ == "__main__":
    main()
