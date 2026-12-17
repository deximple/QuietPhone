"""In-memory capture helper. Temporary files do not survive the call."""

import os
import stat
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import TypeVar

T = TypeVar("T")


def process_private_capture(writer: Callable[[Path], None], reader: Callable[[Path], T]) -> T:
    """Write one capture into a private directory and delete it before returning."""
    with tempfile.TemporaryDirectory(prefix="quietphone-") as directory:
        folder = Path(directory)
        os.chmod(folder, stat.S_IRWXU)
        path = folder / "frame.png"
        writer(path)
        value = reader(path)
        if path.exists():
            path.unlink()
    if path.exists():
        raise RuntimeError("capture file was retained")
    return value
