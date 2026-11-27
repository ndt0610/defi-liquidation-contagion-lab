"""Block-level liquidation simulator and explicitly scoped accounting checks."""

from __future__ import annotations

from dataclasses import dataclass
from math import isclose
import pickle

import numpy as np

from .amm import arbitrage, quote_sell_collateral, sell_collateral, spot
from .eip1559 import effective_tip, gas_fee_wei, next_base_fee, ordered_ids
from .mechanisms import Mechanism
from .oracle import health_factor, update_oracles
from .spe_solver import FiniteGame, FiniteSPESolver, Outcome, SolveResult
from .types import Action, BlockConfig, BlockResult, Receipt, SimulationState


def token_totals(state: SimulationState) -> dict[str, float]:
    """Closed modeled boundary; background network gas is explicitly outside it."""
    result = {"ETH": 0.0, "WBTC_PROXY": 0.0, "STABLE": 0.0}
    for position in state.positions.values():
        for asset, amount in position.collateral.items():
            result[asset] += amount
    for pool in state.pools.values():
        result[pool.asset] += pool.x
        result["STABLE"] += pool.y
    for liquidator in state.liquidators.values():
        result["STABLE"] += liquidator.stable
        result["ETH"] += liquidator.eth_wei / 1e18
    result["STABLE"] += sum(state.protocol_cash.values()) + sum(state.protocol_rebate_reserve.values())
    result["ETH"] += (state.burned_eth_wei + state.block_producer_eth_wei) / 1e18
    for asset, signed_flow in state.external_arb.items():
        result[asset] += signed_flow
    return result


def clone_state(state: SimulationState) -> SimulationState:
    """Copy the known state schema without recursive Python object graph traversal."""
    return SimulationState(
        positions={key: type(position)(position.id, position.protocol, position.debt, position.collateral.copy())
                   for key, position in state.positions.items()},
        pools={key: type(pool)(pool.asset, pool.x, pool.y, pool.phi) for key, pool in state.pools.items()},
        liquidators={key: type(liq)(liq.id, liq.stable, liq.eth_wei, liq.operating_cost_usd)
                     for key, liq in state.liquidators.items()},
        protocols={key: type(proto)(proto.liquidation_threshold.copy(), proto.bonus, proto.close_factor)
                   for key, proto in state.protocols.items()},
        protocol_cash=state.protocol_cash.copy(),
        protocol_rebate_reserve=state.protocol_rebate_reserve.copy(),
        external_arb=state.external_arb.copy(),
        burned_eth_wei=state.burned_eth_wei,
        block_producer_eth_wei=state.block_producer_eth_wei,
        cumulative_written_off_debt=state.cumulative_written_off_debt.copy(),
        oracle=state.oracle.copy(),
        oracle_last_update=state.oracle_last_update.copy(),
        post_liq_spot=state.post_liq_spot.copy(),
        base_fee_wei=state.base_fee_wei,
        block_index=state.block_index,
        total_repaid=state.total_repaid,
        initial_eligible_debt=state.initial_eligible_debt,
    )


def _charge_gas(state: SimulationState, liquidator_id: str, gas_used: int, tip: int) -> None:
    liquidator = state.liquidators[liquidator_id]
    cost = gas_fee_wei(gas_used, state.base_fee_wei, tip)
    if liquidator.eth_wei < cost:
        raise ValueError("liquidator lacks ETH for included transaction")
    liquidator.eth_wei -= cost
    state.burned_eth_wei += gas_used * state.base_fee_wei
    state.block_producer_eth_wei += gas_used * tip


def _execute(
    state: SimulationState,
    liquidator_id: str,
    action: Action,
    mechanism: Mechanism,
    cap_left: dict[str, float],
    config: BlockConfig,
) -> Receipt:
    """Compute all possible failure conditions before the atomic token mutation."""
    if action.position_id not in state.positions or action.asset not in state.pools or not 0 < action.cover_fraction <= 1:
        return Receipt(liquidator_id, "reverted", config.gas_revert, reason="invalid target or cover fraction")
    position = state.positions[action.position_id]
    asset = action.asset
    if position.debt <= 0 or position.collateral.get(asset, 0.0) <= 0 or health_factor(state, position.id) >= 1:
        return Receipt(liquidator_id, "reverted", config.gas_revert, reason="position no longer liquidatable")
    hf = health_factor(state, position.id)
    protocol = position.protocol
    oracle_price = state.oracle[(protocol, asset)]
    bonus = mechanism.bonus(state, protocol, hf)
    request = action.cover_fraction * state.protocols[protocol].close_factor * position.debt
    q = min(position.collateral[asset], request * (1 + bonus) / oracle_price)
    if mechanism.name == "M1":
        q = min(q, cap_left[asset])
    if q <= 1e-14:
        return Receipt(liquidator_id, "reverted", config.gas_revert, reason="zero liquidation capacity")
    repay = min(request, q * oracle_price / (1 + bonus))
    pool = state.pools[asset]
    quote_out = quote_sell_collateral(pool, q)
    rebate = mechanism.rebate(quote_out, repay)
    liquidator = state.liquidators[liquidator_id]
    if quote_out + 1e-12 < action.min_quote_out or liquidator.stable + 1e-12 < repay:
        return Receipt(liquidator_id, "reverted", config.gas_revert, reason="slippage or insufficient stablecoin")
    if liquidator.eth_wei < gas_fee_wei(max(config.gas_success, config.gas_revert), state.base_fee_wei,
                                        effective_tip(action, state.base_fee_wei)):
        return Receipt(liquidator_id, "reverted", config.gas_revert, reason="insufficient gas balance")

    # Successful atomic transfer among the existing inventories.
    position.collateral[asset] -= q
    if abs(position.collateral[asset]) < 1e-12:
        position.collateral[asset] = 0.0
    position.debt -= repay
    if abs(position.debt) < 1e-12:
        position.debt = 0.0
    actual_out = sell_collateral(pool, q)
    assert isclose(actual_out, quote_out, rel_tol=1e-13, abs_tol=1e-12)
    liquidator.stable += actual_out - repay - rebate
    state.protocol_cash[protocol] += repay
    state.protocol_rebate_reserve[protocol] += rebate
    state.total_repaid += repay
    if mechanism.name == "M1":
        cap_left[asset] -= q
    if position.debt > 0 and all(amount <= 1e-12 for amount in position.collateral.values()):
        state.cumulative_written_off_debt[protocol] += position.debt
        position.debt = 0.0
    return Receipt(liquidator_id, "succeeded", config.gas_success, repay, q, actual_out, rebate)


def run_block(
    initial: SimulationState,
    external_prices: dict[str, float],
    actions: dict[str, Action],
    mechanism: Mechanism = Mechanism(),
    config: BlockConfig = BlockConfig(),
    lambdas: dict[tuple[str, str], float] | None = None,
    theta_dev: float = 0.0,
    heartbeat: int = 1,
    order_override: list[str] | None = None,
    audit: bool = True,
) -> BlockResult:
    """Run one block without mutating the input state."""
    state = clone_state(initial)
    before_tokens = token_totals(state) if audit else {}
    before_debt = ({p: sum(position.debt for position in state.positions.values() if position.protocol == p)
                    for p in state.protocols} if audit else {})
    before_writeoff = state.cumulative_written_off_debt.copy()
    before_repaid = state.total_repaid
    if config.background_gas < 0 or config.background_gas > config.gas_limit or config.slots < 0:
        raise ValueError("invalid block capacity")
    update_oracles(state, external_prices, lambdas or {}, theta_dev, heartbeat)
    eligible_before = {p: tuple(sorted(position.id for position in state.positions.values()
                                       if position.protocol == p and position.debt > 0 and
                                       health_factor(state, position.id) < 1)) for p in state.protocols}
    if state.initial_eligible_debt is None:
        state.initial_eligible_debt = sum(state.positions[position_id].debt for ids in eligible_before.values() for position_id in ids)
    if not 0 <= config.gamma_arb <= 1:
        raise ValueError("invalid arbitrage recovery")
    normalized_actions = {identifier: actions.get(identifier, Action()) for identifier in state.liquidators}
    order = ordered_ids(normalized_actions, state.base_fee_wei, config.order_flow, config.seed + state.block_index)
    if order_override is not None:
        if sorted(order_override) != sorted(order):
            raise ValueError("order override must permute all eligible submitted transactions")
        order = order_override
    cap_left = {asset: mechanism.cap_fraction * pool.x for asset, pool in state.pools.items()}
    gas_used = config.background_gas
    receipts: dict[str, Receipt] = {}
    included = 0
    for identifier in order:
        action = normalized_actions[identifier]
        if included >= config.slots or gas_used + max(config.gas_success, config.gas_revert) > config.gas_limit:
            receipts[identifier] = Receipt(identifier, "unincluded_expired", reason="block capacity or TTL")
            continue
        tip = effective_tip(action, state.base_fee_wei)
        if state.liquidators[identifier].eth_wei < gas_fee_wei(max(config.gas_success, config.gas_revert), state.base_fee_wei, tip):
            receipts[identifier] = Receipt(identifier, "unincluded_expired", reason="insufficient gas funding")
            continue
        included += 1
        receipt = _execute(state, identifier, action, mechanism, cap_left, config)
        _charge_gas(state, identifier, receipt.gas_used, tip)
        gas_used += receipt.gas_used
        receipts[identifier] = receipt
    for identifier, action in normalized_actions.items():
        if identifier not in receipts:
            receipts[identifier] = Receipt(identifier, "not_sent" if action.is_wait else "unincluded_expired",
                                           reason="wait" if action.is_wait else "fee cap below base fee")

    state.post_liq_spot = {asset: spot(pool) for asset, pool in state.pools.items()}
    for asset, pool in state.pools.items():
        arbitrage(pool, external_prices[asset], config.gamma_arb, state.external_arb)
    state.base_fee_wei = next_base_fee(state.base_fee_wei, gas_used, config.gas_limit)
    state.block_index += 1
    token_delta = {}
    if audit:
        after_tokens = token_totals(state)
        token_delta = {asset: after_tokens[asset] - before_tokens[asset] for asset in before_tokens}
        for asset, error in token_delta.items():
            if not isclose(error, 0.0, rel_tol=0.0, abs_tol=1e-8 * max(1.0, abs(before_tokens[asset]))):
                raise AssertionError(f"{asset} inventory drift: {error}")
    repaid = {p: sum(r.repaid for r in receipts.values() if r.status == "succeeded" and
                     state.positions[normalized_actions[r.liquidator_id].position_id].protocol == p) for p in state.protocols}
    written_off = {p: state.cumulative_written_off_debt[p] - before_writeoff[p] for p in state.protocols}
    if audit:
        for p in state.protocols:
            after_debt = sum(position.debt for position in state.positions.values() if position.protocol == p)
            if not isclose(before_debt[p] - repaid[p] - written_off[p], after_debt, rel_tol=1e-10, abs_tol=1e-8):
                raise AssertionError(f"{p} debt ledger drift")
        if not isclose(state.total_repaid - before_repaid, sum(repaid.values()), rel_tol=1e-10, abs_tol=1e-8):
            raise AssertionError("total repaid drift")
    return BlockResult(state, [receipts[i] for i in sorted(receipts)], gas_used, repaid, written_off, token_delta,
                       eligible_before)


def terminal_metrics(state: SimulationState) -> dict[str, object]:
    """Stress-only terminal liquidation on copied pools, ordered globally by HF."""
    pools = {asset: type(pool)(pool.asset, pool.x, pool.y, pool.phi) for asset, pool in state.pools.items()}
    active = [position for position in state.positions.values() if position.debt > 0]
    oracle_deficit = {p: 0.0 for p in state.protocols}
    forced_shortfall = {p: 0.0 for p in state.protocols}
    for position in active:
        collateral_mark = sum(q * state.oracle[(position.protocol, asset)] for asset, q in position.collateral.items())
        oracle_deficit[position.protocol] += max(0.0, position.debt - collateral_mark)
    for position in sorted((position for position in active if health_factor(state, position.id) < 1),
                           key=lambda pos: (health_factor(state, pos.id), pos.protocol, pos.id)):
        recovered = sum(sell_collateral(pools[asset], amount) for asset, amount in sorted(position.collateral.items()) if amount > 0)
        forced_shortfall[position.protocol] += max(0.0, position.debt - recovered)
    gross = {p: state.cumulative_written_off_debt[p] + forced_shortfall[p] for p in state.protocols}
    net = {p: max(0.0, gross[p] - state.protocol_rebate_reserve[p]) for p in state.protocols}
    oracle_total = {p: state.cumulative_written_off_debt[p] + oracle_deficit[p] for p in state.protocols}
    return {
        "cumulative_written_off_debt": state.cumulative_written_off_debt.copy(),
        "terminal_oracle_deficit_active": oracle_deficit,
        "total_oracle_shortfall": oracle_total,
        "terminal_forced_liquidation_shortfall": forced_shortfall,
        "realizable_bad_debt_gross": gross,
        "realizable_bad_debt_net": net,
        "realizable_bad_debt_net_total": sum(net.values()),
        "cascade_amplification": None if not state.initial_eligible_debt else state.total_repaid / state.initial_eligible_debt,
    }


@dataclass
class RollingHorizonSPEPolicy:
    """Re-solve a reduced finite game and execute only its first-block strategy."""

    horizon: int = 2
    candidate_limit: int = 1
    bid_tiers_wei: tuple[int, ...] = (1_000_000_000, 2_000_000_000)
    payoff_scale: float = 1.0
    max_nodes: int = 10_000

    def plan(
        self,
        state: SimulationState,
        external_price_path: list[dict[str, float]],
        mechanism: Mechanism,
        config: BlockConfig,
        lambdas: dict[tuple[str, str], float] | None = None,
        *,
        theta_dev: float = 0.0,
        heartbeat: int = 1,
    ) -> tuple[dict[str, Action], SolveResult]:
        if len(state.liquidators) != 2:
            raise ValueError("rolling finite-game policy requires exactly two liquidators")
        if self.horizon not in (2, 3) or not external_price_path:
            raise ValueError("rolling policy requires a 2- or 3-block maximum horizon and at least one price block")
        effective_horizon = min(self.horizon, len(external_price_path))
        identifiers = tuple(sorted(state.liquidators))
        action_cache: dict[tuple[int, int], tuple[Action, ...]] = {}

        def choices(current: SimulationState, player: int, t: int) -> tuple[Action, ...]:
            observed = clone_state(current)
            update_oracles(observed, external_price_path[t], lambdas or {}, theta_dev, heartbeat)
            unsafe = sorted(
                (position for position in observed.positions.values() if position.debt > 0 and
                 health_factor(observed, position.id) < 1),
                key=lambda position: (health_factor(observed, position.id), position.protocol, position.id),
            )[: self.candidate_limit]
            options = [Action()]
            for position in unsafe:
                available_assets = [asset for asset, amount in position.collateral.items() if amount > 0]
                if not available_assets:
                    continue
                asset = max(available_assets, key=lambda a: position.collateral[a] * observed.oracle[(position.protocol, a)])
                for tip in self.bid_tiers_wei:
                    options.append(Action(position.id, asset, tip, observed.base_fee_wei + tip, 1.0, 0.0))
            value = tuple(options)
            if t == 0:
                action_cache[(player, t)] = value
            return value

        def transitions(current: SimulationState, action_0: Action, action_1: Action, t: int) -> tuple[Outcome[SimulationState], ...]:
            selected = {identifiers[0]: action_0, identifiers[1]: action_1}
            valid = [identifier for identifier in identifiers if not selected[identifier].is_wait and
                     selected[identifier].max_fee_wei >= current.base_fee_wei]
            possible_orders: list[tuple[float, list[str] | None]] = [(1.0, None)]
            if len(valid) == 2 and (config.order_flow == "random" or
                                    (config.order_flow == "tip_desc" and
                                     effective_tip(action_0, current.base_fee_wei) == effective_tip(action_1, current.base_fee_wei))):
                possible_orders = [(0.5, list(identifiers)), (0.5, list(reversed(identifiers)))]
            outcomes = []
            for probability, order in possible_orders:
                result = run_block(current, external_price_path[t], selected, mechanism, config, lambdas,
                                   theta_dev, heartbeat, order_override=order, audit=False)
                rewards = []
                for identifier in identifiers:
                    before = current.liquidators[identifier]
                    after = result.state.liquidators[identifier]
                    reward = after.stable - before.stable + (after.eth_wei - before.eth_wei) / 1e18 * external_price_path[t]["ETH"]
                    if not selected[identifier].is_wait:
                        reward -= before.operating_cost_usd
                    rewards.append(reward)
                outcomes.append(Outcome(probability, result.state, (rewards[0], rewards[1])))
            return tuple(outcomes)

        # Full serialized state avoids collisions; only truly identical public
        # states at the same remaining horizon reuse their certified subtree.
        game = FiniteGame(choices, transitions, state_key=lambda current: pickle.dumps(current, protocol=5))
        solver = FiniteSPESolver(game, payoff_scale=self.payoff_scale, max_nodes=self.max_nodes)
        solution = solver.solve(state, effective_horizon)
        if solution.status != "solved" or solution.root is None:
            raise RuntimeError(f"rolling finite game unsolved: {solution.reason}")
        rng = np.random.default_rng(config.seed + state.block_index)
        chosen_0 = int(rng.choice(len(solution.root.strategy_0), p=solution.root.strategy_0))
        chosen_1 = int(rng.choice(len(solution.root.strategy_1), p=solution.root.strategy_1))
        return {
            identifiers[0]: action_cache[(0, 0)][chosen_0],
            identifiers[1]: action_cache[(1, 0)][chosen_1],
        }, solution


@dataclass
class SimulationRun:
    final_state: SimulationState
    blocks: list[BlockResult]
    equilibria: list[SolveResult]
    metrics: dict[str, object]


@dataclass
class SpilloverComparison:
    control: SimulationRun
    treatment: SimulationRun
    newly_eligible_B_by_block: list[tuple[str, ...]]


def simulate_path(
    initial: SimulationState,
    external_price_path: list[dict[str, float]],
    policy: RollingHorizonSPEPolicy,
    mechanism: Mechanism = Mechanism(),
    config: BlockConfig = BlockConfig(),
    lambdas: dict[tuple[str, str], float] | None = None,
    *,
    theta_dev: float = 0.0,
    heartbeat: int = 1,
) -> SimulationRun:
    """Simulate a long path by repeatedly solving a short public-history game.

    At the tail, the lookahead is truncated to the remaining observed scenario path;
    future prices beyond that path are never fabricated.
    """
    state = clone_state(initial)
    blocks: list[BlockResult] = []
    equilibria: list[SolveResult] = []
    for t in range(len(external_price_path)):
        available_path = external_price_path[t:t + policy.horizon]
        actions, solution = policy.plan(state, available_path, mechanism, config, lambdas,
                                        theta_dev=theta_dev, heartbeat=heartbeat)
        result = run_block(state, external_price_path[t], actions, mechanism, config, lambdas,
                           theta_dev, heartbeat)
        equilibria.append(solution)
        blocks.append(result)
        state = result.state
    if not blocks:
        raise ValueError("empty price path")
    return SimulationRun(state, blocks, equilibria, terminal_metrics(state))


def paired_spillover(
    initial: SimulationState,
    external_price_path: list[dict[str, float]],
    policy: RollingHorizonSPEPolicy,
    mechanism: Mechanism,
    config: BlockConfig,
    treatment_lambdas: dict[tuple[str, str], float],
) -> SpilloverComparison:
    """Same inputs and seed, differing only in oracle transmission from cached DEX spot."""
    control = simulate_path(initial, external_price_path, policy, mechanism, config, lambdas={})
    treatment = simulate_path(initial, external_price_path, policy, mechanism, config, lambdas=treatment_lambdas)
    by_block = [tuple(sorted(set(t.eligible_before["B"]) - set(c.eligible_before["B"])))
                for c, t in zip(control.blocks, treatment.blocks, strict=True)]
    return SpilloverComparison(control, treatment, by_block)
