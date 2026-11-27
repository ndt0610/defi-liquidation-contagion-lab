"""Exact constant-product swap equations with fees retained by the pool."""

from __future__ import annotations

from math import sqrt

from .types import Pool


def validate(pool: Pool) -> None:
    if pool.x <= 0 or pool.y <= 0 or not 0 <= pool.phi < 1:
        raise ValueError("pool requires positive reserves and 0 <= phi < 1")


def spot(pool: Pool) -> float:
    validate(pool)
    return pool.y / pool.x


def quote_sell_collateral(pool: Pool, amount: float) -> float:
    validate(pool)
    if amount < 0:
        raise ValueError("negative swap input")
    effective = (1 - pool.phi) * amount
    return pool.y * effective / (pool.x + effective)


def sell_collateral(pool: Pool, amount: float) -> float:
    out = quote_sell_collateral(pool, amount)
    pool.x += amount
    pool.y -= out
    return out


def quote_buy_collateral(pool: Pool, stable_in: float) -> float:
    validate(pool)
    if stable_in < 0:
        raise ValueError("negative swap input")
    effective = (1 - pool.phi) * stable_in
    return pool.x * effective / (pool.y + effective)


def buy_collateral(pool: Pool, stable_in: float) -> float:
    out = quote_buy_collateral(pool, stable_in)
    pool.x -= out
    pool.y += stable_in
    return out


def arbitrage(pool: Pool, external_price: float, gamma: float, external_account: dict[str, float]) -> tuple[float, float]:
    """Return (collateral input, stable input); external inventory is signed."""
    validate(pool)
    if external_price <= 0 or not 0 <= gamma <= 1:
        raise ValueError("invalid external price or recovery fraction")
    a = 1 - pool.phi
    current = spot(pool)
    if current < a * external_price:
        stable_in = gamma * (sqrt(pool.x * pool.y * a * external_price) - pool.y) / a
        if stable_in <= 0:
            return 0.0, 0.0
        collateral_out = buy_collateral(pool, stable_in)
        external_account["STABLE"] -= stable_in
        external_account[pool.asset] += collateral_out
        return 0.0, stable_in
    if current > external_price / a:
        collateral_in = gamma * (sqrt(pool.x * pool.y * a / external_price) - pool.x) / a
        if collateral_in <= 0:
            return 0.0, 0.0
        stable_out = sell_collateral(pool, collateral_in)
        external_account[pool.asset] -= collateral_in
        external_account["STABLE"] += stable_out
        return collateral_in, 0.0
    return 0.0, 0.0
