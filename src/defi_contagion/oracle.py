"""Stylized lagged price feed with optional deviation and heartbeat gating."""

from __future__ import annotations

from .types import SimulationState


def update_oracles(
    state: SimulationState,
    external_prices: dict[str, float],
    lambdas: dict[tuple[str, str], float],
    theta_dev: float = 0.0,
    heartbeat: int = 1,
) -> None:
    if theta_dev < 0 or heartbeat < 1:
        raise ValueError("invalid oracle gating")
    for protocol in sorted(state.protocols):
        for asset in sorted(state.pools):
            key = (protocol, asset)
            lam = lambdas.get(key, 0.0)
            ext = external_prices[asset]
            if not 0 <= lam <= 1 or ext <= 0:
                raise ValueError("invalid oracle input")
            lag_spot = state.post_liq_spot.get(asset, ext)
            candidate = (1 - lam) * ext + lam * lag_spot
            previous = state.oracle.get(key)
            last = state.oracle_last_update.get(key, -heartbeat)
            if previous is None or abs(candidate - previous) / previous >= theta_dev or state.block_index - last >= heartbeat:
                state.oracle[key] = candidate
                state.oracle_last_update[key] = state.block_index


def health_factor(state: SimulationState, position_id: str) -> float:
    position = state.positions[position_id]
    if position.debt <= 0:
        return float("inf")
    thresholds = state.protocols[position.protocol].liquidation_threshold
    return sum(q * state.oracle[(position.protocol, asset)] * thresholds[asset]
               for asset, q in position.collateral.items()) / position.debt
