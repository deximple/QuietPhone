"""Compare two agent-desktop argument lists on our own offscreen AppKit fixture.

Requires Accessibility for the caller. No live phone, UI input or saved snapshot.
Run explicitly with the project's Python on macOS.
"""

import json
import os
import shutil
import statistics
import subprocess
import tempfile
from pathlib import Path
from time import perf_counter

from quietphone.backends.agent_desktop import sanitized_env, session_end, session_start, snapshot
from quietphone.backends.snapshot_runner import SnapshotRunner


def measure(program: Path, helper: str, *, control: bool) -> list[list[float]]:
    env = sanitized_env(os.environ)
    runner = SnapshotRunner()

    def invoke(argv):
        start = perf_counter()
        code, raw = runner(argv, env)
        envelope = json.loads(raw)
        elapsed = round(1000 * (perf_counter() - start), 3)
        if code or envelope.get("ok") is not True:
            raise RuntimeError("Window fixture check failed")
        return elapsed, envelope["data"]

    cases = ["base", "app", "app", "base"] * 2 if not control else ["base", "app"]
    rows = []
    args = [str(program)] + (["--control"] if control else [])
    with subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as child:
        assert child.stdout and child.stdin
        try:
            window_id = int(child.stdout.readline())
            _, started = invoke(session_start(helper))
            sid = started["session_id"]
            try:
                base = snapshot(helper, sid, window_id)
                for case in ["warmup", *cases]:
                    if child.poll() is not None:
                        raise RuntimeError("Fixture ended before the check")
                    # A synthetic name is never accepted by the production mirror filter.
                    duration, result = invoke(
                        base + (["--app", program.name] if case == "app" else [])
                    )
                    if (
                        result["app"] != program.name
                        or result["window"]["id"] != f"w-{window_id}"
                        or (result["ref_count"] > 0) != control
                    ):
                        raise RuntimeError("Window or control mismatch")
                    if case != "warmup":
                        rows.append([int(case == "app"), duration])
            finally:
                invoke(session_end(helper, sid))
        finally:
            child.stdin.close()
    return rows


def main() -> None:
    helper = shutil.which("agent-desktop")
    if not helper:
        raise SystemExit("Install agent-desktop before running this opt-in comparison.")
    with tempfile.TemporaryDirectory(prefix="qp-window-") as folder:
        program = Path(folder) / "QuietPhoneFixture"
        subprocess.run(
            ["/usr/bin/swiftc", Path(__file__).with_name("WindowFixture.swift"), "-o", program],
            check=True,
        )
        measure(program, helper, control=True)
        data = measure(program, helper, control=False) + measure(program, helper, control=False)
        out = {"interactive_detected": True}
        for flag, title in enumerate(["id_only", "app_and_id"]):
            values = [ms for kind, ms in data if kind == flag]
            out[title] = {"samples_ms": values, "median_ms": round(statistics.median(values), 3)}
        print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
