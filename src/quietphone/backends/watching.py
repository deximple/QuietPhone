"""Keep sampling while one blocking call runs. Samples stay on the calling thread."""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, wait
from typing import TypeVar

from quietphone.config import FOCUS_GUARD_INTERVAL_SECONDS

T = TypeVar("T")


def run_watched(work: Callable[[], T], tick: Callable[[], None]) -> T:
    """Run work on another thread and call tick until it finishes. Its error is raised here."""
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(work)
        while not wait([future], timeout=FOCUS_GUARD_INTERVAL_SECONDS).done:
            tick()
        return future.result()
