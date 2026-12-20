"""Time local generated examples or an approved test page. Never post or log text."""

import math
import sys
from collections.abc import Iterator
from functools import partial
from statistics import median
from time import perf_counter
from typing import Any

from quietphone import errors
from quietphone.backends.macos import MacPlatform
from quietphone.checked_read import HomeGrid, checked_sample
from quietphone.config import DEFAULT_MODE, MAX_BENCHMARK_SAMPLES, MIN_CONFIDENCE, MODES
from quietphone.conflict import ConflictWatch
from quietphone.matching import (
    is_fixture_run_id,
    screen_blocks_input,
    whole_labels,
)
from quietphone.models import Window
from quietphone.results import make_result, refusal
from quietphone.session import Platform, _run_read


def _stats(rows: list[dict[str, Any]], samples: int, mode: str) -> dict[str, Any]:
    warm = sorted(row["total"] for row in rows[1:])
    return {
        "mode": mode,
        "completed": len(rows),
        "requested": samples,
        "samples_ms": rows,
        "first_ms": rows[0]["total"] if rows else None,
        "warm_ms": {"p50": median(warm), "p95": warm[math.ceil(len(warm) * 0.95) - 1]}
        if warm
        else None,
    }


def _interrupted(
    rows: list[dict[str, Any]], samples: int, mode: str, watch: ConflictWatch | None = None
) -> dict[str, Any]:
    return refusal(
        "benchmark",
        errors.HOST_FAILURE,
        "Interrupted during the benchmark.",
        "Only completed readings are included.",
        retry_safe=False,
        focus=watch.report(target_verified=False) if watch is not None and watch.samples else None,
        data={**_stats(rows, samples, mode), "reason": "interrupted"},
    )


def benchmark(
    platform: Platform, run_id: str | HomeGrid, samples: int, mode: str = DEFAULT_MODE
) -> dict[str, Any]:
    if (
        (not isinstance(run_id, HomeGrid) and not is_fixture_run_id(run_id))
        or type(samples) is not int
        or not 1 <= samples <= MAX_BENCHMARK_SAMPLES
        or mode not in MODES
    ):
        return refusal(
            "benchmark",
            errors.USAGE,
            "Invalid fixture, sample count or mode.",
            "Use the run ID on the prepared synthetic page and a supported sample count.",
            retry_safe=False,
        )
    if not isinstance(platform, MacPlatform):
        return refusal(
            "benchmark",
            errors.UNSUPPORTED_OS,
            "A macOS reader is required.",
            "Use QuietPhone on a Mac.",
            retry_safe=False,
        )

    source = "home" if isinstance(run_id, HomeGrid) else "fixture"
    rows: list[dict[str, Any]] = []
    watch = ConflictWatch() if mode == "parallel" else None
    try:
        with platform.observation_scope() as reader:
            for _ in range(samples):
                start = perf_counter()
                sample = partial(checked_sample, reader, run_id, mode, watch, start)
                result = _run_read(reader, "benchmark", mode, sample, watch)
                if not result["ok"]:
                    partial_data = {**_stats(rows, samples, mode), "source": source}
                    if result["data"].get("error") == "VisionTimeout":
                        partial_data["error"] = "VisionTimeout"
                        if "stage" in result["data"]:
                            partial_data["stage"] = result["data"]["stage"]
                    return refusal(
                        "benchmark",
                        result["code"],
                        "Stopped at the first unverified reading.",
                        "Check the current approval, active window and requested screen before any further work.",
                        retry_safe=False,
                        focus=result["focus"],
                        data=partial_data,
                    )
                rows.append(
                    {"total": round(1000 * (perf_counter() - start)), **result["data"]["timing"]}
                )
    except KeyboardInterrupt:
        stopped = _interrupted(rows, samples, mode, watch)
        stopped["data"]["source"] = source
        return stopped
    return make_result(
        "benchmark",
        ok=True,
        message="Verified every reading of the approved screen.",
        focus=watch.report(target_verified=False) if watch is not None else None,
        data={**_stats(rows, samples, mode), "source": source},
    )


def _synthetic_reads(samples: int) -> Iterator[dict[str, Any]]:
    """Time each full reading, including first worker startup but excluding drawing."""
    from quietphone.backends.benchmark_image import page
    from quietphone.backends.live_mac import _read_capture
    from quietphone.backends.vision_process import VisionProcess
    from quietphone.targets import resolve_target

    objc: Any = __import__("objc")
    window = Window(1, 1, "", 0, 0, 400, 866)
    worker = VisionProcess()
    try:
        for index in range(samples):
            grid = index % 2 == 0
            with objc.autorelease_pool():
                frame = page(grid=grid, dark=grid, restored=not grid)
                start = perf_counter()
                words = _read_capture(frame, window, "find", reader=worker)
                expected, absent = ("설정", "About") if grid else ("About", "설정")
                matches = whole_labels(words, expected)
                clock = whole_labels(words, "Clock")
                if (
                    screen_blocks_input(words)
                    or len(matches) != 1
                    or matches[0].confidence < MIN_CONFIDENCE
                    or whole_labels(words, absent)
                    or len(clock) != 1
                    or clock[0].confidence < MIN_CONFIDENCE
                ):
                    raise ValueError
                target = resolve_target(matches[0], window)
                if not target or target.kind != ("home-icon" if grid else "label"):
                    raise ValueError
                if grid and (abs(target.point[0] - 153) > 2 or abs(target.point[1] - 234) > 2):
                    raise ValueError
                elapsed = round(1000 * (perf_counter() - start))
            yield {"layout": "grid" if grid else "list", "total": elapsed}
    finally:
        worker.close()


def synthetic(samples: int) -> dict[str, Any]:
    if type(samples) is not int or not 1 <= samples <= MAX_BENCHMARK_SAMPLES:
        return refusal(
            "benchmark",
            errors.USAGE,
            "Invalid sample count.",
            "Use a supported sample count.",
            retry_safe=False,
        )
    if sys.platform != "darwin":
        return refusal(
            "benchmark",
            errors.UNSUPPORTED_OS,
            "Apple Vision is required.",
            "Run this diagnostic on macOS.",
            retry_safe=False,
        )
    rows: list[dict[str, Any]] = []
    try:
        rows.extend(_synthetic_reads(samples))
        if len(rows) != samples:
            raise ValueError
    except KeyboardInterrupt:
        return _interrupted(rows, samples, "synthetic")
    except Exception:
        return refusal(
            "benchmark",
            errors.HOST_FAILURE,
            "A generated image did not pass the reader checks.",
            "Check the local reader with quietphone doctor --ocr.",
            retry_safe=False,
            data=_stats(rows, samples, "synthetic"),
        )
    return make_result(
        "benchmark",
        ok=True,
        message="Checked generated pictures without a phone connection.",
        data=_stats(rows, samples, "synthetic"),
    )
