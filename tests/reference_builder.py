"""Recreate the cases captured from untouched c237f5a for equivalence tests."""
from __future__ import annotations

import dataclasses

import numpy as np

from defi_contagion.mechanisms import Mechanism
from defi_contagion.simulator import RollingHorizonSPEPolicy, run_block, terminal_metrics, token_totals
from defi_contagion.spe_solver import FiniteGame, FiniteSPESolver, Outcome
from defi_contagion.types import Action, BlockConfig, Liquidator, Pool, Position, ProtocolConfig, SimulationState


def canonical(value):
    if dataclasses.is_dataclass(value):
        return {field.name: canonical(getattr(value, field.name)) for field in dataclasses.fields(value)}
    if isinstance(value, dict):
        return {str(key): canonical(value[key]) for key in sorted(value, key=str)}
    if isinstance(value, (tuple, list)):
        return [canonical(item) for item in value]
    if isinstance(value, np.ndarray):
        return value.tolist()
    return value


def base() -> SimulationState:
    positions = {}
    for i in range(6):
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
        base_fee_wei=20_000_000_000,
    )


def build_cases() -> dict:
    config = BlockConfig(background_gas=14_000_000, slots=2, gamma_arb=.5, seed=17)
    prices = {"ETH": 100.0, "WBTC_PROXY": 200.0}
    actions = {
        "L1": Action("A0", "ETH", 10_000_000_000, 30_000_000_000),
        "L2": Action("B0", "WBTC_PROXY", 40_000_000_000, 60_000_000_000),
    }
    cases = {}
    for mechanism in (Mechanism("M0"), Mechanism("M1", cap_fraction=.0002),
                      Mechanism("M2"), Mechanism("M3", alpha=.4)):
        result = run_block(base(), prices, actions, mechanism, config)
        cases[mechanism.name] = {
            "block": canonical(result), "token_totals": canonical(token_totals(result.state)),
            "terminal": canonical(terminal_metrics(result.state)),
        }
    revert_actions = {
        "L1": Action("A0", "ETH", 40_000_000_000, 60_000_000_000, min_quote_out=1e9),
        "L2": Action("A0", "ETH", 10_000_000_000, 30_000_000_000),
    }
    revert = run_block(base(), prices, revert_actions, Mechanism("M0"), config)
    cases["revert"] = {"block": canonical(revert), "terminal": canonical(terminal_metrics(revert.state))}

    policy = RollingHorizonSPEPolicy(horizon=2, candidate_limit=1,
                                     bid_tiers_wei=(10_000_000_000, 40_000_000_000), max_nodes=10000)
    chosen, solution = policy.plan(base(), [prices, prices], Mechanism("M0"), config)
    cases["policy"] = {"actions": canonical(chosen), "solution": canonical(solution)}

    def game_actions(_state, player, _t):
        return (0, 1)

    def game_transition(_state, i, j, _t):
        a = ((1.0, -1.0), (-1.0, 1.0))
        return (Outcome(1.0, 0, (a[i][j], -a[i][j])),)

    mixed = FiniteSPESolver(FiniteGame(game_actions, game_transition)).solve(0, 2)
    cases["mixed"] = canonical(mixed)

    def zero_transition(_state, i, j, _t):
        return (Outcome(1.0, 0, (0.0, 0.0)),)

    degenerate = FiniteSPESolver(FiniteGame(game_actions, zero_transition)).solve(0, 1)
    cases["degenerate"] = canonical(degenerate)
    return cases
