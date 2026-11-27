"""Small, isolated local counterfactuals using the frozen Gate 1 model code."""

from __future__ import annotations

import hashlib
import json
import math
import time
from decimal import Decimal, ROUND_HALF_EVEN

import pandas as pd

from defi_contagion.amm import Pool, quote_sell_collateral, sell_collateral, spot
from defi_contagion.mechanisms import Mechanism
from defi_contagion.types import BlockConfig, Position
from scripts.gate2_common import Scenario, initial_state, run_pair

from .data_loader import json_data

PRESETS = {
    "Sốc thanh khoản và nghẽn mạng": dict(mode="M1", lam=.5, gamma=.5, liquidity=.25,
                                       base_fee=20, drop_eth=.12, drop_btc=.09, blocks=8, congestion=27_000_000),
    "Truyền dẫn qua oracle": dict(mode="M0", lam=1.0, gamma=.5, liquidity=1.0,
                                  base_fee=20, drop_eth=.14, drop_btc=.11, blocks=8, congestion=15_000_000),
    "Phí gas cao 80 gwei": dict(mode="M0", lam=.5, gamma=.5, liquidity=1.0,
                                 base_fee=80, drop_eth=.12, drop_btc=.09, blocks=8, congestion=15_000_000),
}


def default_positions() -> pd.DataFrame:
    state = initial_state(42)
    out = []
    for identifier in ("A0", "A1", "A2", "B0", "B1", "B2"):
        p = state.positions[identifier]
        asset, amount = next(iter(p.collateral.items()))
        out.append({"Mã vị thế": p.id, "Giao thức": p.protocol, "Tài sản": "ETH" if asset == "ETH" else "WBTC",
                    "Thế chấp (đơn vị)": float(amount), "Nợ (USD nghiên cứu)": float(p.debt)})
    return pd.DataFrame(out)


def positions_with_initial_hf(table: pd.DataFrame) -> pd.DataFrame:
    """Display-only HF at the initial study prices, recalculated from editable balances."""
    shown = table.copy()
    prices = {"ETH": 100.0, "WBTC": 200.0}
    thresholds = {"A": .825, "B": .75}
    values = []
    for row in shown.to_dict(orient="records"):
        try:
            value = thresholds[str(row["Giao thức"])] * prices[str(row["Tài sản"])] * float(row["Thế chấp (đơn vị)"]) / float(row["Nợ (USD nghiên cứu)"])
            values.append(round(value, 3) if math.isfinite(value) else None)
        except (KeyError, TypeError, ValueError, ZeroDivisionError):
            values.append(None)
    shown["HF ban đầu"] = values
    return shown


def _canonical(value):
    if isinstance(value, pd.DataFrame):
        records = value.to_dict(orient="records")
        return [_canonical(r) for r in sorted(records, key=lambda r: str(r.get("Mã vị thế", "")))]
    if isinstance(value, dict):
        return {str(k): _canonical(v) for k, v in sorted(value.items(), key=lambda kv: str(kv[0]))}
    if isinstance(value, (list, tuple)):
        return [_canonical(v) for v in value]
    if isinstance(value, (float, int, Decimal)) and not isinstance(value, bool):
        number = float(value)
        if not math.isfinite(number):
            raise ValueError("Số nhập phải hữu hạn")
        return str(Decimal(str(number)).quantize(Decimal("0.00000001"), rounding=ROUND_HALF_EVEN))
    return value


def canonical_signature(positions: pd.DataFrame, parameters: dict) -> str:
    payload = {"positions": _canonical(positions), "parameters": _canonical(parameters)}
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def is_stale(current_signature: str, last_computed_signature: str | None) -> bool:
    return last_computed_signature != current_signature


def _validate_positions(table: pd.DataFrame) -> None:
    required = set(default_positions().columns)
    if set(table.columns) != required or not 1 <= len(table) <= 8:
        raise ValueError("Bảng cần 1–8 vị thế và đủ năm cột chuẩn")
    if table["Mã vị thế"].isna().any() or table["Mã vị thế"].duplicated().any():
        raise ValueError("Mã vị thế phải duy nhất")
    for row in table.to_dict(orient="records"):
        if row["Giao thức"] not in ("A", "B") or row["Tài sản"] not in ("ETH", "WBTC"):
            raise ValueError("Giao thức/tài sản không hợp lệ")
        if not (0 < float(row["Thế chấp (đơn vị)"]) <= 100 and 0 < float(row["Nợ (USD nghiên cứu)"]) <= 100_000):
            raise ValueError("Thế chấp và nợ phải dương trong miền trình diễn")


def build_scenario(table: pd.DataFrame, params: dict) -> Scenario:
    _validate_positions(table)
    state = initial_state(42, liquidity=float(params["liquidity"]), base_fee=int(params["base_fee"] * 1e9))
    state.positions = {}
    for row in table.to_dict(orient="records"):
        asset = "WBTC_PROXY" if row["Tài sản"] == "WBTC" else "ETH"
        identifier = str(row["Mã vị thế"])
        state.positions[identifier] = Position(identifier, row["Giao thức"], float(row["Nợ (USD nghiên cứu)"]),
                                               {asset: float(row["Thế chấp (đơn vị)"])})
    blocks = int(params["blocks"])
    if not 4 <= blocks <= 12:
        raise ValueError("Số block phải trong khoảng 4–12")
    prices = [{"ETH": 100 * (1 - float(params["drop_eth"]) * t / (blocks - 1)),
               "WBTC_PROXY": 200 * (1 - float(params["drop_btc"]) * t / (blocks - 1))}
              for t in range(blocks)]
    configs = [BlockConfig(background_gas=int(params["congestion"]), slots=2, gamma_arb=float(params["gamma"]), seed=42)
               for _ in range(blocks)]
    return Scenario("demo", "Phiên", 0, 42, state, prices, configs, [{} for _ in prices])


def run_demo(table: pd.DataFrame, params: dict) -> dict:
    started = time.perf_counter()
    scenario = build_scenario(table, params)
    frozen = json_data("frozen_config.json")["parameters"].get(params["mode"])
    mechanism = Mechanism(**frozen) if frozen else Mechanism("M0")
    result, traces = run_pair(scenario, mechanism, horizon=2, lam=float(params["lam"]), gamma_arb=float(params["gamma"]))
    if "error" in result:
        raise RuntimeError("Bộ giải không tìm được chứng nhận trong phiên demo")
    result = {k: v for k, v in result.items() if k != "traces"}
    return {"metrics": result, "traces": traces, "elapsed_seconds": time.perf_counter() - started,
            "mode": params["mode"], "scenario": "Phản thực cục bộ"}


def mini_transaction(bonus: float, lam: float, base_fee: float) -> dict[str, float]:
    """One-transaction arithmetic witness, not a strategic SPE simulation."""
    pool = Pool("ETH", 100.0, 10_000.0, .003)
    debt = 100 * .825 / .93
    repay = .5 * debt
    seized = repay * (1 + bonus) / 100
    quote = quote_sell_collateral(pool, seized)
    post = Pool(pool.asset, pool.x, pool.y, pool.phi)
    sell_collateral(post, seized)
    gas = 210_000 * (base_fee + 10) * 1e-7  # wei·USD/ETH with 100 USD ETH study price
    profit = quote - repay - gas - .01
    break_even = (quote - repay - .01) / (210_000 * 1e-7) - 10
    # Reference B position under a one-step lagged spot; no claim about executed-path HF.
    b_hf_before = .75 * 100 / 74.8
    b_hf = .75 * ((1 - lam) * 100 + lam * spot(post)) / 74.8
    return {"seized": seized, "quote": quote, "gas": gas, "profit": profit,
            "break_even_base_fee": break_even,
            "post_spot": spot(post), "b_hf_before": b_hf_before, "b_hf_reference": b_hf,
            "repay": repay}
