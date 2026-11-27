"""Deterministic dispatch of independent scenario instances."""

from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
from typing import Callable, TypeVar

T = TypeVar("T")
R = TypeVar("R")


def run_independent_scenarios(tasks: list[T], worker: Callable[[T], R], max_workers: int) -> list[R]:
    """Preserve input order; each task must carry its own seed and inputs.

    The worker must be a top-level picklable function on Windows. No random
    state is shared between processes or inferred from worker assignment.
    """
    if max_workers < 1:
        raise ValueError("max_workers must be positive")
    with ProcessPoolExecutor(max_workers=max_workers) as executor:
        return list(executor.map(worker, tasks))
