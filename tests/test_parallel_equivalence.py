"""Scenario dispatch must not change results with worker count."""

from defi_contagion.parallel import run_independent_scenarios
from scripts.benchmark_gate2arev import ToyTask, run_toy


def test_one_worker_and_two_workers_have_identical_toy_results() -> None:
    tasks = [ToyTask(i, 700 + i, 2, 3) for i in range(4)]
    one = run_independent_scenarios(tasks, run_toy, 1)
    many = run_independent_scenarios(tasks, run_toy, 2)
    for a, b in zip(one, many, strict=True):
        a.pop("elapsed_seconds")
        b.pop("elapsed_seconds")
        a.pop("seconds_per_block")
        b.pop("seconds_per_block")
        assert a == b
