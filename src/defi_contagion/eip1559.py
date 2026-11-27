"""Integer EIP-1559 base fee and explicitly assumed ordering rules."""

from __future__ import annotations

import random

from .types import Action


def next_base_fee(base_fee_wei: int, gas_used: int, gas_limit: int) -> int:
    if base_fee_wei < 0 or gas_limit <= 0 or gas_used < 0 or gas_used > gas_limit:
        raise ValueError("invalid fee or gas quantities")
    target = gas_limit // 2
    if target == 0:
        raise ValueError("gas target is zero")
    if gas_used == target:
        return base_fee_wei
    if gas_used > target:
        delta = max(base_fee_wei * (gas_used - target) // target // 8, 1)
        return base_fee_wei + delta
    delta = base_fee_wei * (target - gas_used) // target // 8
    return max(0, base_fee_wei - delta)


def effective_tip(action: Action, base_fee_wei: int) -> int:
    if action.bid_tip_wei < 0 or action.max_fee_wei < 0:
        raise ValueError("negative fee cap")
    if action.max_fee_wei < base_fee_wei:
        raise ValueError("fee cap below base fee")
    return min(action.bid_tip_wei, action.max_fee_wei - base_fee_wei)


def ordered_ids(actions: dict[str, Action], base_fee_wei: int, mode: str, seed: int) -> list[str]:
    """Sort valid submitted transactions; inclusion limit is applied by caller."""
    valid = [i for i, action in actions.items() if not action.is_wait and action.max_fee_wei >= base_fee_wei]
    if mode not in ("tip_desc", "random", "adversarial"):
        raise ValueError("unknown order-flow mode")
    rng = random.Random(seed)
    rng.shuffle(valid)  # seeded uniform tie break, before stable sort
    if mode == "tip_desc":
        valid.sort(key=lambda i: effective_tip(actions[i], base_fee_wei), reverse=True)
    elif mode == "adversarial":
        valid.sort(key=lambda i: effective_tip(actions[i], base_fee_wei))
    return valid


def gas_fee_wei(gas_used: int, base_fee_wei: int, tip_wei: int) -> int:
    if min(gas_used, base_fee_wei, tip_wei) < 0:
        raise ValueError("negative gas cost")
    return gas_used * (base_fee_wei + tip_wei)
