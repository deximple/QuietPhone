"""One short-lived Antigravity CLI conversation for an explicitly selected agy session."""

import json
import math
import os
import select
import signal
import subprocess
import tempfile
from contextlib import suppress
from threading import Event
from time import monotonic

from quietphone.models_cli import AGY_MODELS
from quietphone.planners import TIMEOUT, PlannerError, executable

MAX_TURN_BYTES = 128 * 1024


def _rate(step: dict) -> float | None:
    # Only this response step. The final envelope can include checkpoints or previous turns.
    usage = step.get("usage")
    seconds = step.get("duration_seconds")
    tokens = usage.get("output_tokens") if isinstance(usage, dict) else None
    if (
        type(tokens) is int
        and 0 < tokens < 10**8
        and type(seconds) in (float, int)
        and 0.0001 <= seconds < 3600
        and math.isfinite(seconds)
    ):
        return round(tokens / seconds, 2)
    return None


class AgyStream:
    def __init__(self, model: str | None, stop: Event) -> None:
        self.model = model
        self.stop = stop
        self.process: subprocess.Popen[bytes] | None = None
        self.directory: tempfile.TemporaryDirectory[str] | None = None
        self.pending = bytearray()
        self.identity: str | None = None
        self.turn = 0
        self.tokens_per_second: float | None = None

    def start(self) -> None:
        if self.process:
            return
        binary = executable("agy")
        if (
            not binary
            or (self.model is not None and self.model not in AGY_MODELS)
            or self.stop.is_set()
        ):
            raise PlannerError
        argv = [
            str(binary),
            "--mode",
            "plan",
            "--sandbox",
            "--disable-slash-commands",
            "--input-format",
            "stream-json",
            "--output-format",
            "stream-json",
        ]
        if self.model:
            argv.extend(["--model", self.model])
        try:
            self.directory = tempfile.TemporaryDirectory(prefix="quietphone-agy-")
            self.process = subprocess.Popen(
                argv,
                cwd=self.directory.name,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
                bufsize=0,
            )
        except OSError as exc:
            raise PlannerError from exc

    def close(self) -> None:
        if p := self.process:
            assert p.stdin and p.stdout
            with suppress(OSError):
                p.stdin.close()
            try:
                p.wait(timeout=0.2)
            except subprocess.TimeoutExpired:
                with suppress(ProcessLookupError):
                    os.killpg(p.pid, signal.SIGKILL)
                p.wait()
            p.stdout.close()
        if self.directory:
            self.directory.cleanup()

    def ask(self, prompt: str) -> str:
        self.start()
        p = self.process
        assert p and p.stdin and p.stdout
        packet = {"event": "user", "message": {"content": prompt}}
        line = json.dumps(packet, ensure_ascii=False).encode("utf-8") + b"\n"
        self.tokens_per_second = None
        self.turn += 1
        try:
            if self.stop.is_set() or p.stdin.write(line) != len(line):
                raise PlannerError
            return self._read(p.stdout.fileno())
        except (OSError, ValueError, RecursionError) as exc:
            raise PlannerError from exc

    def _read(self, fd: int) -> str:
        deadline = monotonic() + TIMEOUT
        budget = MAX_TURN_BYTES
        while not self.stop.is_set() and (left := deadline - monotonic()) > 0:
            if b"\n" not in self.pending:
                if not select.select([fd], [], [], min(0.04, left))[0]:
                    continue
                chunk = os.read(fd, 8192)
                budget -= len(chunk)
                if not chunk or budget < 0:
                    raise PlannerError
                self.pending.extend(chunk)
                continue
            line, _, self.pending = self.pending.partition(b"\n")
            try:
                packet = json.loads(line)
            except (ValueError, RecursionError):
                raise PlannerError from None
            if not isinstance(packet, dict):
                raise PlannerError
            kind = packet.get("event")
            if kind not in ("init", "step_update", "result") or not isinstance(
                packet.get(kind), dict
            ):
                raise PlannerError
            item = packet[kind]
            if kind == "init":
                identity = packet.get("conversation_id")
                if (
                    self.identity
                    or not isinstance(identity, str)
                    or not identity
                    or (self.model and item.get("model") != self.model)
                ):
                    raise PlannerError
                self.identity = identity
                continue
            if not self.identity or item.get("conversation_id") != self.identity:
                raise PlannerError
            if kind == "step_update":
                if item.get("step_type") not in ("user_input", "agent_response", "checkpoint"):
                    raise PlannerError
                if item["step_type"] == "agent_response" and item.get("state") == "DONE":
                    self.tokens_per_second = _rate(item)
                continue
            answer = item.get("response")
            if (
                item.get("status") != "SUCCESS"
                or item.get("num_turns") != self.turn
                or not isinstance(answer, str)
                or len(answer) > 256
                or self.pending
            ):
                raise PlannerError
            return answer.strip()
        raise PlannerError
