"""ONE Gate 2A synthetic toy benchmark; no Dev, held-out or historical inputs."""

from __future__ import annotations

import json
import statistics
import time
from copy import deepcopy
from pathlib import Path

from defi_contagion.mechanisms import Mechanism
from defi_contagion.simulator import RollingHorizonSPEPolicy, run_block
from defi_contagion.spe_solver import FiniteSPESolver
from defi_contagion.types import BlockConfig, Liquidator, Pool, Position, ProtocolConfig, SimulationState

RESULT = Path(__file__).with_name("benchmark_gate2a_result.json")
MAX_SECONDS_PER_CASE = 18.0


def toy() -> SimulationState:
    positions = {}
    for i in range(4):
        positions[f"A{i}"] = Position(f"A{i}", "A", 90.0 + 2 * i, {"ETH": 1.0, "WBTC_PROXY": 0.0})
        positions[f"B{i}"] = Position(f"B{i}", "B", 155.0 + 2 * i, {"ETH": 0.0, "WBTC_PROXY": 1.0})
    return SimulationState(
        positions=positions,
        pools={"ETH": Pool("ETH", 1000.0, 100_000.0, .003),
               "WBTC_PROXY": Pool("WBTC_PROXY", 1000.0, 200_000.0, .003)},
        liquidators={"L1": Liquidator("L1", 100_000.0, 10**19, .01),
                     "L2": Liquidator("L2", 100_000.0, 10**19, .02)},
        protocols={"A": ProtocolConfig({"ETH": .825, "WBTC_PROXY": .825}, .05, .5),
                   "B": ProtocolConfig({"ETH": .75, "WBTC_PROXY": .75}, .08, .5)},
    )


def path(length: int) -> list[dict[str, float]]:
    return [{"ETH": 100.0 * (1 - .02 * min(t, 20) / 20),
             "WBTC_PROXY": 200.0 * (1 - .015 * min(t, 20) / 20)} for t in range(length)]


def main() -> None:
    base_state = toy()
    config = BlockConfig(background_gas=14_000_000, slots=1, gamma_arb=.5, seed=2026)
    mechanism = Mechanism("M0")
    # Record the solver's own node counter without changing any Gate 1 source file.
    original_solve = FiniteSPESolver.solve
    observed_nodes: list[int] = []

    def instrumented_solve(self: FiniteSPESolver, *args, **kwargs):
        answer = original_solve(self, *args, **kwargs)
        observed_nodes.append(self.visited_nodes)
        return answer

    FiniteSPESolver.solve = instrumented_solve
    results = []
    for horizon, length in ((2, 20), (3, 20), (2, 300), (3, 300)):
        state = deepcopy(base_state)
        prices = path(length)
        policy = RollingHorizonSPEPolicy(horizon=horizon, candidate_limit=1,
                                          bid_tiers_wei=(1_000_000_000, 2_000_000_000),
                                          max_nodes=10_000)
        observed_nodes.clear()
        completed = 0
        unsolved = 0
        degenerate_nodes = 0
        certified_nodes = 0
        start = time.perf_counter()
        failure = None
        for t in range(length):
            if t and time.perf_counter() - start >= MAX_SECONDS_PER_CASE:
                failure = "time-capped after completed blocks"
                break
            try:
                actions, solution = policy.plan(state, prices[t:t + horizon], mechanism, config,
                                                 {("A", "ETH"): .25, ("B", "WBTC_PROXY"): .25})
                result = run_block(state, prices[t], actions, mechanism, config,
                                   {("A", "ETH"): .25, ("B", "WBTC_PROXY"): .25})
            except Exception as exc:
                unsolved += 1
                failure = f"solver/transition failure: {type(exc).__name__}: {exc}"
                break
            degenerate_nodes += sum(c.degenerate for c in solution.certificates)
            certified_nodes += len(solution.certificates)
            state = result.state
            completed += 1
        elapsed = time.perf_counter() - start
        result = {
            "horizon": horizon, "requested_blocks": length, "completed_blocks": completed,
            "elapsed_seconds": elapsed, "seconds_per_completed_block": elapsed / completed if completed else None,
            "projected_full_seconds_from_observed_mean": elapsed / completed * length if completed else None,
            "mean_subgame_nodes_per_policy_call": statistics.mean(observed_nodes) if observed_nodes else None,
            "degenerate_rate_per_certified_subgame": degenerate_nodes / certified_nodes if certified_nodes else None,
            "unsolved_rate_per_attempted_policy_call": unsolved / (completed + unsolved) if completed + unsolved else None,
            "failure_or_censoring": failure,
        }
        results.append(result)
        print(json.dumps(result, ensure_ascii=False), flush=True)
    RESULT.write_text(json.dumps({"kind": "synthetic_toy_only", "max_seconds_per_case": MAX_SECONDS_PER_CASE,
                                  "cases": results}, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
