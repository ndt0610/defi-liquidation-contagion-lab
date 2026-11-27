from __future__ import annotations

from copy import deepcopy

import pytest

from defi_contagion.mechanisms import Mechanism
from defi_contagion.oracle import update_oracles
from defi_contagion.simulator import run_block, terminal_metrics, token_totals
from defi_contagion.types import Action, BlockConfig


PRICES = {"ETH": 100.0, "WBTC_PROXY": 200.0}
BASE_CONFIG = BlockConfig(background_gas=14_000_000, slots=1, gamma_arb=.5, seed=7)


def submitted(position: str = "A1", *, tip: int = 2_000_000_000, guard: float = 0.0) -> Action:
    return Action(position, "ETH", tip, 5_000_000_000, 1.0, guard)


def test_success_token_debt_and_gas_accounting(basic_state) -> None:
    basic_state.positions["A1"].debt = 90.0
    before = token_totals(basic_state)
    result = run_block(basic_state, PRICES, {"L1": submitted()}, Mechanism("M0"), BASE_CONFIG)
    assert result.receipts[0].status == "succeeded"
    assert result.receipts[1].status == "not_sent"
    assert result.repaid_by_protocol["A"] > 0
    assert result.state.positions["A1"].debt < 90
    assert result.state.protocol_cash["A"] == pytest.approx(result.repaid_by_protocol["A"])
    assert result.state.burned_eth_wei == 210_000 * 1_000_000_000
    assert result.state.block_producer_eth_wei == 210_000 * 2_000_000_000
    for asset, value in before.items():
        assert token_totals(result.state)[asset] == pytest.approx(value, rel=1e-12, abs=1e-9)
    assert basic_state.positions["A1"].debt == 90.0  # no mutation of input


def test_reverted_transaction_only_spends_gas(basic_state) -> None:
    basic_state.positions["A1"].debt = 90.0
    before = deepcopy(basic_state)
    result = run_block(basic_state, PRICES, {"L1": submitted(guard=1_000_000)}, Mechanism(), BASE_CONFIG)
    receipt = result.receipts[0]
    assert receipt.status == "reverted" and receipt.gas_used == BASE_CONFIG.gas_revert
    assert result.state.positions["A1"] == before.positions["A1"]
    assert result.state.pools["ETH"] == before.pools["ETH"]  # no arbitrage at the initial parity price
    assert result.state.protocol_cash == before.protocol_cash
    assert result.state.liquidators["L1"].stable == before.liquidators["L1"].stable
    assert result.state.liquidators["L1"].eth_wei < before.liquidators["L1"].eth_wei


def test_unincluded_transaction_expires_without_gas(basic_state) -> None:
    basic_state.positions["A1"].debt = 90.0
    actions = {"L1": submitted(tip=2_000_000_000), "L2": submitted(tip=1_000_000_000)}
    result = run_block(basic_state, PRICES, actions, Mechanism(), BASE_CONFIG)
    assert [receipt.status for receipt in result.receipts] == ["succeeded", "unincluded_expired"]
    assert result.state.liquidators["L2"].eth_wei == basic_state.liquidators["L2"].eth_wei
    later = run_block(result.state, PRICES, {}, Mechanism(), BASE_CONFIG)
    assert [receipt.status for receipt in later.receipts] == ["not_sent", "not_sent"]


def test_writeoff_and_M3_reserve_are_separate_by_protocol(basic_state) -> None:
    basic_state.positions["A1"].debt = 100.0
    basic_state.positions["A1"].collateral["ETH"] = 0.1
    result = run_block(basic_state, PRICES, {"L1": submitted()}, Mechanism("M3", alpha=.5), BASE_CONFIG)
    assert result.receipts[0].status == "succeeded"
    assert result.state.positions["A1"].debt == 0
    assert result.state.cumulative_written_off_debt["A"] > 90
    assert result.state.cumulative_written_off_debt["B"] == 0
    assert result.state.protocol_rebate_reserve["B"] == 0
    assert result.repaid_by_protocol["A"] + result.written_off_by_protocol["A"] == pytest.approx(100)


def test_M3_credits_only_owner_protocol(basic_state) -> None:
    basic_state.positions["A1"].debt = 90
    result = run_block(basic_state, PRICES, {"L1": submitted()}, Mechanism("M3", alpha=.5), BASE_CONFIG)
    assert result.receipts[0].rebate > 0
    assert result.state.protocol_rebate_reserve["A"] == pytest.approx(result.receipts[0].rebate)
    assert result.state.protocol_rebate_reserve["B"] == 0


def test_terminal_shortfall_includes_past_writeoffs_without_cross_subsidy(basic_state) -> None:
    update_oracles(basic_state, PRICES, {})
    basic_state.positions["A1"].debt = 90
    basic_state.positions["A1"].collateral["ETH"] = .5
    basic_state.positions["B1"].debt = 0
    basic_state.cumulative_written_off_debt["A"] = 20
    basic_state.protocol_rebate_reserve["B"] = 1_000
    metrics = terminal_metrics(basic_state)
    assert metrics["realizable_bad_debt_gross"]["A"] > 20
    assert metrics["realizable_bad_debt_net"]["A"] == metrics["realizable_bad_debt_gross"]["A"]
    assert metrics["realizable_bad_debt_net"]["B"] == 0
    assert metrics["realizable_bad_debt_net_total"] == metrics["realizable_bad_debt_gross"]["A"]


def test_M1_cap_and_M2_bonus_change_liquidation_size(basic_state) -> None:
    basic_state.positions["A1"].debt = 90
    baseline = run_block(basic_state, PRICES, {"L1": submitted()}, Mechanism("M0"), BASE_CONFIG)
    capped = run_block(basic_state, PRICES, {"L1": submitted()}, Mechanism("M1", cap_fraction=.001), BASE_CONFIG)
    dynamic = run_block(basic_state, PRICES, {"L1": submitted()}, Mechanism("M2", b_min=.01, b_slope=.2, b_max=.12), BASE_CONFIG)
    assert capped.receipts[0].seized == pytest.approx(.1)
    assert capped.receipts[0].repaid < baseline.receipts[0].repaid
    assert dynamic.receipts[0].seized != pytest.approx(baseline.receipts[0].seized)


def test_zero_debt_and_zero_amplification_denominator(basic_state) -> None:
    basic_state.positions["A1"].debt = 0
    basic_state.positions["B1"].debt = 0
    result = run_block(basic_state, PRICES, {"L1": submitted()}, Mechanism(), BASE_CONFIG)
    assert result.receipts[0].status == "reverted"
    assert terminal_metrics(result.state)["cascade_amplification"] is None


def test_same_seed_is_reproducible(basic_state) -> None:
    basic_state.positions["A1"].debt = 90
    config = BlockConfig(background_gas=14_000_000, slots=1, order_flow="random", seed=42)
    actions = {"L1": submitted(tip=1_000_000_000), "L2": submitted(tip=1_000_000_000)}
    first = run_block(basic_state, PRICES, actions, Mechanism(), config)
    second = run_block(basic_state, PRICES, actions, Mechanism(), config)
    assert first == second


def test_next_price_cannot_change_current_block(basic_state) -> None:
    basic_state.positions["A1"].debt = 90
    first = run_block(basic_state, PRICES, {"L1": submitted()}, Mechanism(), BASE_CONFIG)
    copied = deepcopy(basic_state)
    second = run_block(copied, PRICES, {"L1": submitted()}, Mechanism(), BASE_CONFIG)
    assert first == second
    future_a = run_block(first.state, {**PRICES, "ETH": 70.0}, {}, Mechanism(), BASE_CONFIG)
    future_b = run_block(second.state, {**PRICES, "ETH": 120.0}, {}, Mechanism(), BASE_CONFIG)
    assert future_a.state.oracle[("A", "ETH")] != future_b.state.oracle[("A", "ETH")]
