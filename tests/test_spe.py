from __future__ import annotations

import numpy as np
import pytest

from defi_contagion.mechanisms import Mechanism
from defi_contagion.simulator import RollingHorizonSPEPolicy, paired_spillover, simulate_path
from defi_contagion.spe_solver import FiniteGame, FiniteSPESolver, Outcome, bimatrix_equilibria
from defi_contagion.types import BlockConfig


def matrix_game(a: np.ndarray, b: np.ndarray) -> FiniteGame[int, int]:
    def actions(_state: int, player: int, _t: int) -> tuple[int, ...]:
        return tuple(range(a.shape[player]))

    def transition(_state: int, x: int, y: int, _t: int) -> tuple[Outcome[int], ...]:
        return (Outcome(1.0, 0, (float(a[x, y]), float(b[x, y]))),)

    return FiniteGame(actions, transition)


def test_unique_pure_equilibrium_is_certified() -> None:
    a = np.array([[3, 0], [5, 1]], float)
    b = np.array([[3, 5], [0, 1]], float)
    solved = FiniteSPESolver(matrix_game(a, b)).solve(0, 1)
    assert solved.status == "solved"
    assert solved.root.strategy_0 == (0.0, 1.0)
    assert solved.root.strategy_1 == (0.0, 1.0)
    assert solved.root.enumerated_equilibria_count == 1
    assert not solved.root.degenerate


def test_unique_mixed_equilibrium_is_certified() -> None:
    a = np.array([[1, -1], [-1, 1]], float)
    b = -a
    solved = FiniteSPESolver(matrix_game(a, b)).solve(0, 1)
    assert solved.status == "solved"
    assert solved.root.strategy_0 == pytest.approx((.5, .5))
    assert solved.root.strategy_1 == pytest.approx((.5, .5))
    assert solved.root.enumerated_equilibria_count == 1
    assert not solved.root.degenerate
    assert max(solved.root.regret_0, solved.root.regret_1) <= 1e-10


def test_degenerate_game_is_flagged_without_claiming_complete_selection() -> None:
    a = np.zeros((2, 2))
    candidates, degenerate = bimatrix_equilibria(a, a)
    assert degenerate and len(candidates) >= 4
    solved = FiniteSPESolver(matrix_game(a, a)).solve(0, 1)
    assert solved.status == "solved" and solved.root.degenerate
    assert solved.root.enumerated_equilibria_count >= 4


def test_finite_random_bimatrix_games_have_certified_equilibria() -> None:
    rng = np.random.default_rng(7)
    for _ in range(25):
        a = rng.integers(-4, 5, (2, 2)).astype(float)
        b = rng.integers(-4, 5, (2, 2)).astype(float)
        candidates, _degenerate = bimatrix_equilibria(a, b)
        assert candidates  # finite two-player game existence check across varied payoffs
        for p, q in candidates:
            assert np.max(a @ q) - p @ a @ q <= 1e-10
            assert np.max(p @ b) - p @ b @ q <= 1e-10


def test_every_off_path_public_history_has_certificate() -> None:
    a = np.array([[1, -1], [-1, 1]], float)
    solved = FiniteSPESolver(matrix_game(a, -a)).solve(0, 2)
    assert solved.status == "solved"
    assert len(solved.certificates) == 1 + 4
    assert len({certificate.history for certificate in solved.certificates}) == 5
    assert all(max(c.regret_0, c.regret_1) <= 1e-10 for c in solved.certificates)


def test_rolling_two_block_decision_differs_from_three_block_spe() -> None:
    def actions(_state: bool, player: int, _t: int) -> tuple[str, ...]:
        return ("now", "wait") if player == 0 else ("dummy",)

    def transition(done: bool, action: str, _dummy: str, t: int) -> tuple[Outcome[bool], ...]:
        reward = (1 if t == 0 else 0 if t == 1 else 10) if action == "now" and not done else 0
        return (Outcome(1.0, done or action == "now", (reward, 0.0)),)

    game = FiniteGame(actions, transition)
    short = FiniteSPESolver(game).solve(False, 2)
    full = FiniteSPESolver(game).solve(False, 3)
    assert short.root.strategy_0 == (1.0, 0.0)
    assert full.root.strategy_0 == (0.0, 1.0)


def test_rolling_policy_calls_certified_two_player_game(basic_state) -> None:
    basic_state.positions["A1"].debt = 90
    policy = RollingHorizonSPEPolicy(horizon=2, bid_tiers_wei=(1_000_000_000,), max_nodes=100)
    actions, solution = policy.plan(
        basic_state,
        [{"ETH": 100.0, "WBTC_PROXY": 200.0}] * 2,
        Mechanism("M0"), BlockConfig(background_gas=14_000_000, slots=1, seed=7),
    )
    assert solution.status == "solved"
    assert set(actions) == {"L1", "L2"}
    assert all(max(c.regret_0, c.regret_1) <= 1e-10 for c in solution.certificates)


def test_multi_block_engine_keeps_separate_protocol_metrics(basic_state) -> None:
    basic_state.positions["A1"].debt = 90
    policy = RollingHorizonSPEPolicy(horizon=2, bid_tiers_wei=(1_000_000_000,), max_nodes=100)
    prices = [{"ETH": 100.0, "WBTC_PROXY": 200.0}] * 3
    run = simulate_path(basic_state, prices, policy, Mechanism("M0"),
                        BlockConfig(background_gas=14_000_000, slots=1, seed=7))
    assert len(run.blocks) == len(run.equilibria) == 3
    assert run.final_state.block_index == 3
    assert set(run.metrics["realizable_bad_debt_net"]) == {"A", "B"}
    assert all(result.status == "solved" for result in run.equilibria)


def test_paired_spillover_counts_new_B_eligibility(basic_state) -> None:
    basic_state.positions["A1"].debt = 90
    basic_state.protocols["A"] = type(basic_state.protocols["A"])(
        {"ETH": .825, "WBTC_PROXY": .825}, .10, .5
    )
    basic_state.pools["ETH"].x = 10
    basic_state.pools["ETH"].y = 1_000
    policy = RollingHorizonSPEPolicy(horizon=2, bid_tiers_wei=(1_000_000_000,), max_nodes=100)
    prices = [{"ETH": 100.0, "WBTC_PROXY": 200.0}] * 2
    comparison = paired_spillover(
        basic_state, prices, policy, Mechanism("M0"),
        BlockConfig(background_gas=14_000_000, slots=1, seed=7, gamma_arb=0),
        {("B", "ETH"): 1.0},
    )
    assert comparison.newly_eligible_B_by_block[0] == ()
    assert comparison.newly_eligible_B_by_block[1] == ("B1",)
