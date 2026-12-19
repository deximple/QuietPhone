"""Compare three separate QuietPhone window checks with a command of three steps.

This is opt-in. Requires a valid user-approved mirror session. No OCR, input,
stored window ids, helper snapshots, or screen content in its output.
"""

import argparse
import json
from statistics import median
from time import perf_counter

from quietphone.backends.live_mac import live_platform
from quietphone.conflict import ConflictWatch
from quietphone.results import make_result
from quietphone.session import _preface, _run_action, session_status


def measure(pairs: int, steps: int) -> dict:
    platform = live_platform()
    if not session_status(platform)["data"]["valid"]:
        raise SystemExit("Confirm the intended window first.")
    timings: dict[str, list[int]] = {"separate": [], "shared": []}
    shared = False
    watch = ConflictWatch()

    def preflights():
        anchor = None
        for _ in range(steps):
            window, _, blocked = _preface(
                platform, "status", needs_input=True, mode="parallel", anchor=anchor, watch=watch
            )
            if blocked:
                return blocked
            anchor = window
            if not shared:
                platform.end_observation()
        return make_result("status", ok=True, message="All window checks passed.")

    for n in range(pairs):
        for shared in (False, True) if n % 2 == 0 else (True, False):
            watch = ConflictWatch()
            start = perf_counter()
            result = _run_action(platform, "status", preflights, watch)
            if not result["ok"]:
                raise SystemExit(result["code"])
            timings["shared" if shared else "separate"].append(
                round((perf_counter() - start) * 1000)
            )
    base = median(timings["separate"])
    optimized = median(timings["shared"])
    return {
        "window_checks": steps,
        "timings_ms": timings,
        "separate_median_ms": base,
        "shared_median_ms": optimized,
        "reduction_percent": round(100 * (base - optimized) / base, 1),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pairs", default=3, type=int, choices=range(1, 11))
    parser.add_argument("--steps", default=3, type=int, choices=range(2, 7))
    args = parser.parse_args()
    print(json.dumps(measure(args.pairs, args.steps)))
