"""Time the entire Home tile index on generated private buffers, with a 0.9 oracle."""

import argparse
import hashlib
import json
import math
import random
import statistics
import time

from quietphone.backends.home_poll import COLUMNS, STRIPS, tiles


def reference(raw: memoryview, width: int, height: int, row: int) -> tuple[bytes, ...]:
    """The 0.9 algorithm. Each tile visits every scanline independently."""
    layout = f"{width}x{height}/{row}/".encode()
    boundaries = [
        (width * i // COLUMNS * 4, width * (i + 1) // COLUMNS * 4) for i in range(COLUMNS)
    ]
    strips = []
    for i in range(STRIPS):
        start, end = row * (i * height // STRIPS), row * ((i + 1) * height // STRIPS)
        parts = []
        for left, right in boundaries:
            digest = hashlib.sha256(layout)
            for pos in range(start, end, row):
                digest.update(raw[pos + left : pos + right])
            parts.append(digest.digest())
        strips.append(b"".join(parts))
    return tuple(strips)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--samples", type=int, default=60, choices=range(1, 201), metavar="N")
    args = parser.parse_args()
    data = []
    for width, height, padding in [
        (800, 1732, 0),
        (780, 1688, 16),
        (414, 896, 0),
        (1283, 2556, 20),
    ]:
        row = width * 4 + padding
        pixels = bytearray(random.Random(103).randbytes(height * row))
        view = memoryview(pixels).toreadonly()
        times: dict[str, list[float]] = {"baseline": [], "candidate": []}
        steps = [("baseline", reference), ("candidate", tiles)]
        for i in range(args.samples):
            pixels[(i * 7919) % len(pixels)] ^= 1
            output = []
            for name, run in steps if i % 2 == 0 else reversed(steps):
                start = time.perf_counter_ns()
                result = run(view, width, height, row)
                times[name].append(round((time.perf_counter_ns() - start) / 1e6, 3))
                output.append(result)
            if (
                output[0] != output[1]
                or len(output[0]) != 64
                or any(len(b) != 512 for b in output[0])
            ):
                raise RuntimeError("Tile index mismatch")
        data.append(
            {
                "width": width,
                "height": height,
                "padding": padding,
                "matches": args.samples,
                "rows_ms": times,
                "summary": {
                    name: {
                        "p50": round(statistics.median(rows), 3),
                        "p95": sorted(rows)[math.ceil(0.95 * len(rows)) - 1],
                    }
                    for name, rows in times.items()
                },
            }
        )
    print(json.dumps(data, indent=2))


if __name__ == "__main__":
    main()
