"""Shared model data. Token inventories are explicit; debt is a separate claim ledger."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

Asset = Literal["ETH", "WBTC_PROXY"]
Protocol = Literal["A", "B"]
Status = Literal["not_sent", "unincluded_expired", "succeeded", "reverted"]


@dataclass
class Position:
    id: str
    protocol: Protocol
    debt: float
    collateral: dict[str, float]


@dataclass
class Pool:
    asset: str
    x: float
    y: float
    phi: float = 0.003


@dataclass
class Liquidator:
    id: str
    stable: float
    eth_wei: int
    operating_cost_usd: float = 0.0


@dataclass(frozen=True)
class ProtocolConfig:
    liquidation_threshold: dict[str, float]
    bonus: float
    close_factor: float


@dataclass(frozen=True)
class Action:
    """All execution choices are committed before the current block is ordered."""

    position_id: str | None = None
    asset: str | None = None
    bid_tip_wei: int = 0
    max_fee_wei: int = 0
    cover_fraction: float = 1.0
    min_quote_out: float = 0.0

    @property
    def is_wait(self) -> bool:
        return self.position_id is None


@dataclass(frozen=True)
class BlockConfig:
    gas_limit: int = 30_000_000
    background_gas: int = 15_000_000
    slots: int = 1
    gas_success: int = 210_000
    gas_revert: int = 90_000
    order_flow: Literal["tip_desc", "random", "adversarial"] = "tip_desc"
    seed: int = 0
    gamma_arb: float = 0.0


@dataclass
class Receipt:
    liquidator_id: str
    status: Status
    gas_used: int = 0
    repaid: float = 0.0
    seized: float = 0.0
    quote_out: float = 0.0
    rebate: float = 0.0
    reason: str = ""


@dataclass
class SimulationState:
    positions: dict[str, Position]
    pools: dict[str, Pool]
    liquidators: dict[str, Liquidator]
    protocols: dict[str, ProtocolConfig]
    protocol_cash: dict[str, float] = field(default_factory=lambda: {"A": 0.0, "B": 0.0})
    protocol_rebate_reserve: dict[str, float] = field(default_factory=lambda: {"A": 0.0, "B": 0.0})
    external_arb: dict[str, float] = field(default_factory=lambda: {"ETH": 0.0, "WBTC_PROXY": 0.0, "STABLE": 0.0})
    burned_eth_wei: int = 0
    block_producer_eth_wei: int = 0
    cumulative_written_off_debt: dict[str, float] = field(default_factory=lambda: {"A": 0.0, "B": 0.0})
    oracle: dict[tuple[str, str], float] = field(default_factory=dict)
    oracle_last_update: dict[tuple[str, str], int] = field(default_factory=dict)
    post_liq_spot: dict[str, float] = field(default_factory=dict)
    base_fee_wei: int = 1_000_000_000
    block_index: int = 0
    total_repaid: float = 0.0
    initial_eligible_debt: float | None = None


@dataclass
class BlockResult:
    state: SimulationState
    receipts: list[Receipt]
    gas_used: int
    repaid_by_protocol: dict[str, float]
    written_off_by_protocol: dict[str, float]
    token_delta: dict[str, float]
    eligible_before: dict[str, tuple[str, ...]]
