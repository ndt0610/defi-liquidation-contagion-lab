"""Four comparable liquidation mechanism rules."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from .types import SimulationState


@dataclass(frozen=True)
class Mechanism:
    name: Literal["M0", "M1", "M2", "M3"] = "M0"
    cap_fraction: float = 0.05
    b_min: float = 0.01
    b_slope: float = 0.2
    b_max: float = 0.12
    alpha: float = 0.25

    def __post_init__(self) -> None:
        if self.name not in ("M0", "M1", "M2", "M3"):
            raise ValueError("unknown mechanism")
        if not 0 <= self.cap_fraction <= 1 or not 0 <= self.b_min <= self.b_max or self.b_slope < 0 or not 0 <= self.alpha <= 1:
            raise ValueError("invalid mechanism parameters")

    def bonus(self, state: SimulationState, protocol: str, hf: float) -> float:
        if self.name == "M2":
            return min(self.b_max, max(self.b_min, self.b_min + self.b_slope * max(0.0, 1 - hf)))
        return state.protocols[protocol].bonus

    def rebate(self, quote_out: float, repaid: float) -> float:
        return self.alpha * max(0.0, quote_out - repaid) if self.name == "M3" else 0.0
