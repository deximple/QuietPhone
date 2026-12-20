"""Interrupt only this observation's interactive window check on a handoff."""

import subprocess
from collections.abc import Mapping, Sequence
from contextlib import suppress
from threading import Lock


class SnapshotRunner:
    """One observer lifetime. Session start/end must finish to allow cleanup."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._cancelled = False
        self._child: subprocess.Popen[bytes] | None = None

    def cancel(self) -> None:
        with self._lock:
            if self._cancelled:
                return
            self._cancelled = True
            if self._child is not None:
                with suppress(OSError):
                    self._child.kill()

    def __call__(self, args: Sequence[str], env: Mapping[str, str]) -> tuple[int, str]:
        if args[1] == "session":
            with self._lock:
                if self._cancelled and args[2] != "end":
                    return 1, ""
            completed = subprocess.run(
                list(args),
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=8,
                env=dict(env),
                check=False,
            )
            return completed.returncode, completed.stdout

        with self._lock:
            if self._cancelled or self._child is not None or args[3] != "snapshot":
                return 1, ""
            child = self._child = subprocess.Popen(
                list(args),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                env=dict(env),
            )
        try:
            out, _ = child.communicate(timeout=8)
        except BaseException:
            with suppress(OSError):
                child.kill()
            child.wait()
            raise
        finally:
            with self._lock:
                self._child = None
            if child.stdout is not None:
                child.stdout.close()
        # Termination can split a multibyte character. Discard bytes from a
        # cancelled check before attempting to interpret text.
        with self._lock:
            if self._cancelled or child.returncode:
                return 1, ""
        try:
            return 0, out.decode("utf-8")
        except UnicodeDecodeError:
            return 1, ""
