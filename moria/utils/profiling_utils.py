"""Switch and timing helper for the optional pipeline profiling output.

Profiling is enabled by setting the environment variable LCI_MODEL_PROFILE=1; timings are
printed to stdout by the pipeline stages.
"""

from contextlib import contextmanager
import os
import time
from typing import Iterator


def profile_enabled() -> bool:
    """Return True when pipeline profiling output is enabled via LCI_MODEL_PROFILE=1."""
    return os.getenv("LCI_MODEL_PROFILE", "0") == "1"


@contextmanager
def timed(label: str, enabled: bool) -> Iterator[None]:
    """Print the elapsed time of the wrapped block when profiling is enabled.

    Args:
        label: Name shown in the timing line.
        enabled: Whether to print anything.

    Yields:
        None: Control to the wrapped block.
    """
    started = time.perf_counter()
    yield
    if enabled:
        print(f"Pipeline timing: {label}: {time.perf_counter() - started:.3f}s")
