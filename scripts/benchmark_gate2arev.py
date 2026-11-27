"""Gate 2A-rev benchmark: synthetic toy only, never Dev or Held-out."""

from __future__ import annotations

import hashlib
import json
import os
import statistics
import time
from dataclasses import dataclass
from pathlib import Path

from defi_contagion.mechanisms import Mechanism
from defi_contagion.parallel import run_independent_scenarios
from defi_contagion.simulator import RollingHorizonSPEPolicy, run_block
from defi_contagion.spe_solver import FiniteSPESolver
from defi_contagion.types import BlockConfig, Liquidator, Pool, Position, ProtocolConfig, SimulationState

RESULT = Path(__file__).with_name("benchmark_gate2arev_result.json")


@dataclass(frozen=True)
class ToyTask:
    scenario_id: int
    seed: int
    horizon: int
    blocks: int


def toy(task: ToyTask) -> SimulationState:
    hf_a = (.93, .97, 1.01, 1.03, 1.06, 1.10)
    hf_b = (.98, 1.005, 1.015, 1.03, 1.06, 1.10)
    positions = {}
    for protocol, hfs, threshold in (("A", hf_a, .825), ("B", hf_b, .75)):
        for i, hf in enumerate(hfs):
            asset = "ETH" if i % 2 == 0 else "WBTC_PROXY"
            amount = 1.0 if asset == "ETH" else .5
            price = 100.0 if asset == "ETH" else 200.0
            identifier = f"{protocol}{i}"
            positions[identifier] = Position(identifier, protocol, amount * price * threshold / hf,
                                             {asset: amount})
    return SimulationState(
        positions=positions,
        pools={"ETH": Pool("ETH", 100.0, 10_000.0, .003),
               "WBTC_PROXY": Pool("WBTC_PROXY", 50.0, 10_000.0, .003)},
        liquidators={"L1": Liquidator("L1", 100_000.0, 10**19, .01),
                     "L2": Liquidator("L2", 100_000.0, 10**19, .02)},
        protocols={"A": ProtocolConfig({"ETH": .825, "WBTC_PROXY": .825}, .05, .5),
                   "B": ProtocolConfig({"ETH": .75, "WBTC_PROXY": .75}, .08, .5)},
        base_fee_wei=20_000_000_000,
    )


def toy_prices(task: ToyTask) -> list[dict[str, float]]:
    # Deterministic toy curve; scenario ID changes only the preset slope.
    shock = .08 + .01 * (task.scenario_id % 4)
    return [{"ETH": 100 * (1 - shock * min(t, 19) / 19),
             "WBTC_PROXY": 200 * (1 - .7 * shock * min(t, 19) / 19)}
            for t in range(task.blocks)]


def run_toy(task: ToyTask) -> dict:
    state = toy(task)
    prices = toy_prices(task)
    config = BlockConfig(background_gas=14_000_000, slots=2, gamma_arb=.5, seed=task.seed)
    policy = RollingHorizonSPEPolicy(horizon=task.horizon, candidate_limit=1,
                                      bid_tiers_wei=(10_000_000_000, 40_000_000_000), max_nodes=10_000)
    mechanism = Mechanism("M0")
    lambdas = {("A", "ETH"): .5, ("A", "WBTC_PROXY"): .5,
               ("B", "ETH"): .5, ("B", "WBTC_PROXY"): .5}
    original_solve = FiniteSPESolver.solve
    nodes: list[int] = []

    def counted_solve(self, *args, **kwargs):
        result = original_solve(self, *args, **kwargs)
        nodes.append(self.visited_nodes)
        return result

    FiniteSPESolver.solve = counted_solve
    certificates = 0
    degenerate = 0
    unsolved = 0
    signatures = []
    start = time.perf_counter()
    try:
        for t in range(task.blocks):
            try:
                actions, solution = policy.plan(state, prices[t:t + task.horizon], mechanism, config, lambdas)
                block = run_block(state, prices[t], actions, mechanism, config, lambdas)
            except Exception:
                unsolved += 1
                raise
            certificates += len(solution.certificates)
            degenerate += sum(item.degenerate for item in solution.certificates)
            signatures.append({"actions": {k: vars(v) for k, v in actions.items()},
                               "receipts": [vars(v) for v in block.receipts],
                               "payoff": solution.value,
                               "debt": {k: p.debt for k, p in block.state.positions.items()},
                               "gas": block.gas_used,
                               "base_fee": block.state.base_fee_wei})
            state = block.state
    finally:
        FiniteSPESolver.solve = original_solve
    elapsed = time.perf_counter() - start
    digest = hashlib.sha256(json.dumps(signatures, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()
    return {"scenario_id": task.scenario_id, "seed": task.seed, "horizon": task.horizon,
            "blocks": task.blocks, "elapsed_seconds": elapsed,
            "seconds_per_block": elapsed / task.blocks,
            "mean_nodes_per_call": statistics.mean(nodes),
            "degenerate_rate": degenerate / certificates if certificates else None,
            "unsolved_rate": unsolved / task.blocks,
            "result_sha256": digest}


def main() -> None:
    single_cases = [run_toy(ToyTask(0, 2026, horizon, blocks))
                    for horizon, blocks in ((2, 20), (2, 120), (3, 8))]
    tasks = [ToyTask(i, 1000 + i, 2, 20) for i in range(8)]
    start = time.perf_counter()
    one = run_independent_scenarios(tasks, run_toy, 1)
    one_seconds = time.perf_counter() - start
    workers = min(4, os.cpu_count() or 1)
    start = time.perf_counter()
    many = run_independent_scenarios(tasks, run_toy, workers)
    many_seconds = time.perf_counter() - start
    deterministic_fields = ("scenario_id", "seed", "horizon", "blocks", "mean_nodes_per_call",
                            "degenerate_rate", "unsolved_rate", "result_sha256")
    bitwise_equal = all(all(a[key] == b[key] for key in deterministic_fields)
                        for a, b in zip(one, many, strict=True))
    if not bitwise_equal:
        raise AssertionError("one-worker and multi-worker toy results differ")
    payload = {"kind": "synthetic_toy_only", "position_count": 12, "slots": 2,
               "base_fee_wei": 20_000_000_000, "bid_tiers_wei": [10_000_000_000, 40_000_000_000],
               "logical_cores": os.cpu_count(), "cases": single_cases,
               "parallel": {"scenarios": 8, "blocks_per_scenario": 20,
                            "one_worker_seconds": one_seconds, "workers": workers,
                            "many_worker_seconds": many_seconds,
                            "speedup": one_seconds / many_seconds,
                            "bitwise_equal": bitwise_equal,
                            "scenario_sha256": [item["result_sha256"] for item in one]}}
    RESULT.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
