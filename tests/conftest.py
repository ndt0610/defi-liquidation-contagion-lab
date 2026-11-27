from __future__ import annotations

import pytest

from defi_contagion.types import Liquidator, Pool, Position, ProtocolConfig, SimulationState


@pytest.fixture
def basic_state() -> SimulationState:
    return SimulationState(
        positions={
            "A1": Position("A1", "A", 80.0, {"ETH": 1.0, "WBTC_PROXY": 0.0}),
            "B1": Position("B1", "B", 70.0, {"ETH": 1.0, "WBTC_PROXY": 0.0}),
        },
        pools={
            "ETH": Pool("ETH", 100.0, 10_000.0, 0.003),
            "WBTC_PROXY": Pool("WBTC_PROXY", 100.0, 20_000.0, 0.003),
        },
        liquidators={
            "L1": Liquidator("L1", 1_000.0, 10**18),
            "L2": Liquidator("L2", 1_000.0, 10**18),
        },
        protocols={
            "A": ProtocolConfig({"ETH": .825, "WBTC_PROXY": .825}, .05, .5),
            "B": ProtocolConfig({"ETH": .75, "WBTC_PROXY": .75}, .08, .5),
        },
        base_fee_wei=1_000_000_000,
    )
