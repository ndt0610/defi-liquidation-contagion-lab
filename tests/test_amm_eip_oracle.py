from __future__ import annotations

from math import isclose

import pytest

from defi_contagion.amm import arbitrage, quote_sell_collateral, sell_collateral, spot
from defi_contagion.eip1559 import effective_tip, next_base_fee, ordered_ids
from defi_contagion.oracle import health_factor, update_oracles
from defi_contagion.types import Action, Pool


def test_bonus_counterexample_uses_exact_cpmm() -> None:
    pool = Pool("ETH", 10_000, 10_000, 0)
    profit_5 = quote_sell_collateral(pool, 52.5) - 50 - 1
    profit_2 = quote_sell_collateral(pool, 51) - 50 - 1
    assert profit_5 == pytest.approx(1.2258144740114432)
    assert profit_2 == pytest.approx(-0.2587802208735468)
    assert profit_5 > 0 > profit_2


@pytest.mark.parametrize("gamma", [0.0, 0.5, 1.0])
def test_cpmm_arbitrage_keeps_token_and_pool_invariants(gamma: float) -> None:
    pool = Pool("ETH", 100, 90, .01)
    outside = {"ETH": 0.0, "STABLE": 0.0}
    before_x, before_y, before_k = pool.x, pool.y, pool.x * pool.y
    collateral_in, stable_in = arbitrage(pool, 1.0, gamma, outside)
    assert collateral_in == 0
    assert stable_in >= 0
    assert pool.x * pool.y >= before_k - 1e-10
    assert isclose(pool.x + outside["ETH"], before_x, abs_tol=1e-12)
    assert isclose(pool.y + outside["STABLE"], before_y, abs_tol=1e-12)
    if gamma == 1:
        assert .99 <= spot(pool) <= 1 / .99
        assert spot(pool) == pytest.approx(.9904653741, abs=1e-10)
        assert outside["ETH"] - stable_in > 0  # external price is one stablecoin per ETH
    if gamma == 0:
        assert spot(pool) == .9


def test_no_arbitrage_inside_band_and_large_swap_stays_positive() -> None:
    pool = Pool("ETH", 100, 100, .01)
    assert arbitrage(pool, 1.0, 1.0, {"ETH": 0.0, "STABLE": 0.0}) == (0.0, 0.0)
    old_k = pool.x * pool.y
    sell_collateral(pool, 1_000_000)
    assert pool.x > 0 and pool.y > 0 and pool.x * pool.y >= old_k


def test_eip1559_exact_integer_recurrence_including_one_wei() -> None:
    assert next_base_fee(1, 30_000_000, 30_000_000) == 2
    assert next_base_fee(1, 15_000_000, 30_000_000) == 1
    assert next_base_fee(1, 0, 30_000_000) == 1
    assert next_base_fee(1_000_000_000, 30_000_000, 30_000_000) == 1_125_000_000
    assert next_base_fee(1_000_000_000, 0, 30_000_000) == 875_000_000
    assert next_base_fee(1_000_000_000, 15_000_000, 30_000_000) == 1_000_000_000


def test_order_uses_effective_tip_not_raw_bid() -> None:
    base = 10
    actions = {"high_raw": Action("A1", "ETH", 100, 11), "high_effective": Action("A1", "ETH", 2, 20)}
    assert effective_tip(actions["high_raw"], base) == 1
    assert ordered_ids(actions, base, "tip_desc", 42) == ["high_effective", "high_raw"]


def test_oracle_lag_and_no_feedback(basic_state) -> None:
    state = basic_state
    prices = {"ETH": 100.0, "WBTC_PROXY": 200.0}
    update_oracles(state, prices, {})
    assert health_factor(state, "B1") == pytest.approx(75 / 70)
    state.post_liq_spot = {"ETH": 90.0, "WBTC_PROXY": 200.0}
    state.block_index = 1
    update_oracles(state, prices, {})
    assert health_factor(state, "B1") == pytest.approx(75 / 70)
    update_oracles(state, prices, {("B", "ETH"): 1.0})
    assert health_factor(state, "B1") == pytest.approx(67.5 / 70)
    assert health_factor(state, "B1") < 1


def test_oracle_deviation_and_heartbeat(basic_state) -> None:
    state = basic_state
    prices = {"ETH": 100.0, "WBTC_PROXY": 200.0}
    update_oracles(state, prices, {}, theta_dev=.10, heartbeat=3)
    state.block_index = 1
    update_oracles(state, {**prices, "ETH": 105.0}, {}, theta_dev=.10, heartbeat=3)
    assert state.oracle[("A", "ETH")] == 100.0
    state.block_index = 3
    update_oracles(state, {**prices, "ETH": 105.0}, {}, theta_dev=.10, heartbeat=3)
    assert state.oracle[("A", "ETH")] == 105.0
