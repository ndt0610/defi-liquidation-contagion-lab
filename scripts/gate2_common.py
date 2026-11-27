"""Gate 2B scenario construction, accounting and causal execution harness."""

from __future__ import annotations

import bisect
import csv
import hashlib
import json
import math
import time
import zipfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from defi_contagion.amm import spot
from defi_contagion.mechanisms import Mechanism
from defi_contagion.simulator import RollingHorizonSPEPolicy, run_block, terminal_metrics
from defi_contagion.types import BlockConfig, Liquidator, Pool, Position, ProtocolConfig, SimulationState

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "artifacts" / "gate2"
MATH_HASH = "D5EFED9516BA48953459BD52D0E267D57330F37F290F705369918D0A240B91B2"
DATA_HASH = "FAB0A30DBED176AB8617891321D70BDDAB88D4F98C3489313F0384D9943FE7F3"
PROTOCOL_HASH = "DFCBAEC5C458F97B96F0C2EB3E12D84E8CF98A25AB93F25961FF86C7B1E2C0AE"
LAMBDA_KEYS = (("A", "ETH"), ("A", "WBTC_PROXY"), ("B", "ETH"), ("B", "WBTC_PROXY"))
PRIMARY = ("net_bad_debt_ratio", "causal_b_spillover_count", "peak_endogenous_drawdown",
           "proposer_tip_plus_burned_usd")


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def seed_for(split: str, family: str, index: int) -> int:
    return int.from_bytes(hashlib.sha256(f"gate2-v1|{split}|{family}|{index}".encode()).digest()[:8], "big")


def verify_locked() -> None:
    for path, expected in ((ROOT / "docs/MATH_SPEC.md", MATH_HASH),
                           (ROOT / "data/manifest.json", DATA_HASH),
                           (ROOT / "docs/EXPERIMENT_PROTOCOL.md", PROTOCOL_HASH)):
        if sha(path) != expected:
            raise RuntimeError(f"locked SHA-256 mismatch: {path}")


@dataclass
class Scenario:
    split: str
    family: str
    index: int
    seed: int
    state: SimulationState
    prices: list[dict[str, float]]
    configs: list[BlockConfig]
    metadata: list[dict]

    @property
    def scenario_id(self) -> str:
        return f"{self.family}_{self.index:02d}" if self.split != "historical" else self.family


def initial_state(seed: int, *, liquidity: float = 1.0, base_fee: int = 20_000_000_000) -> SimulationState:
    rng = np.random.Generator(np.random.PCG64(seed))
    hfs = {"A": rng.permutation((.93, .97, 1.01, 1.03, 1.06, 1.10)),
           "B": rng.permutation((.98, 1.005, 1.015, 1.03, 1.06, 1.10))}
    positions = {}
    for protocol, threshold in (("A", .825), ("B", .75)):
        for i, hf in enumerate(hfs[protocol]):
            asset = "ETH" if i % 2 == 0 else "WBTC_PROXY"
            q = 1.0 if asset == "ETH" else .5
            price = 100.0 if asset == "ETH" else 200.0
            identifier = f"{protocol}{i}"
            positions[identifier] = Position(identifier, protocol, q * price * threshold / float(hf), {asset: q})
    return SimulationState(
        positions=positions,
        pools={"ETH": Pool("ETH", 100.0 * liquidity, 10_000.0 * liquidity, .003),
               "WBTC_PROXY": Pool("WBTC_PROXY", 50.0 * liquidity, 10_000.0 * liquidity, .003)},
        liquidators={"L1": Liquidator("L1", 100_000.0, 10**19, .01),
                     "L2": Liquidator("L2", 100_000.0, 10**19, .02)},
        protocols={"A": ProtocolConfig({"ETH": .825, "WBTC_PROXY": .825}, .05, .5),
                   "B": ProtocolConfig({"ETH": .75, "WBTC_PROXY": .75}, .08, .5)},
        base_fee_wei=base_fee,
    )


def scenario_synthetic(split: str, family: str, index: int, *, blocks: int = 20) -> Scenario:
    if split == "dev" and family != "Dev":
        raise ValueError("Dev family required")
    if split == "heldout" and family not in ("H1", "H2", "H3"):
        raise ValueError("unknown Held-out family")
    seed = seed_for(split, family, index)
    liquidity = (.25 if index % 2 == 0 else .40) if family == "H2" else 1.0
    state = initial_state(seed, liquidity=liquidity)
    rng = np.random.Generator(np.random.PCG64(seed))
    rng.permutation((.93, .97, 1.01, 1.03, 1.06, 1.10))
    rng.permutation((.98, 1.005, 1.015, 1.03, 1.06, 1.10))
    prices = []
    if family == "H1":
        scale = .8 + .4 * (index + .5) / 8
        knots_x = (0, 6, 9, 19)
        knots_y = (0, .14 * scale, .08 * scale, .26 * scale)
        noise = {}
        for asset in ("ETH", "WBTC_PROXY"):
            eta = rng.standard_t(3, 19)
            noise[asset] = np.concatenate(([0.0], np.cumsum(np.clip(.002 * eta, -.02, .02))))
        for t in range(blocks):
            drop = float(np.interp(t, knots_x, knots_y))
            prices.append({"ETH": 100 * (1 - drop) * math.exp(float(noise["ETH"][t])),
                           "WBTC_PROXY": 200 * (1 - .8 * drop) * math.exp(float(noise["WBTC_PROXY"][t]))})
    else:
        for t in range(blocks):
            if family == "Dev":
                drop = (.08, .12, .16)[index % 3] * t / 19
                prices.append({"ETH": 100 * (1 - drop), "WBTC_PROXY": 200 * (1 - .7 * drop)})
            elif family == "H2":
                prices.append({"ETH": 100 * (1 - .12 * t / 19),
                               "WBTC_PROXY": 200 * (1 - .09 * t / 19)})
            else:
                btc_start = 5 if index % 2 == 0 else 3
                eth_drop = .15 * max(0, t - 3) / 16
                btc_drop = .18 * max(0, t - btc_start) / (19 - btc_start)
                prices.append({"ETH": 100 * (1 - eth_drop), "WBTC_PROXY": 200 * (1 - btc_drop)})
    background = (14_000_000 + 500_000 * (index % 3) if family == "Dev" else
                  27_000_000 + 500_000 * (index % 3) if family == "H2" else
                  15_000_000 + 250_000 * (index % 4))
    configs = [BlockConfig(background_gas=background, slots=2, gamma_arb=.5, seed=seed)
               for _ in prices]
    return Scenario(split, family, index, seed, state, prices, configs, [{} for _ in prices])


def _candles(period: str, symbol: str) -> tuple[list[int], list[float]]:
    path = ROOT / "data/raw" / f"{symbol}-5m-{period}.zip"
    with zipfile.ZipFile(path) as archive:
        with archive.open(archive.namelist()[0]) as source:
            rows = csv.reader(line.decode("utf-8") for line in source)
            pairs = [(int(row[6]), float(row[4])) for row in rows]
    return [x[0] for x in pairs], [x[1] for x in pairs]


def scenario_historical(period: str) -> Scenario:
    manifest = json.loads((ROOT / "data/manifest.json").read_text(encoding="utf-8"))
    entry = next(x for x in manifest["entries"] if x["kind"] == "ethereum_block_window" and x["period"] == period)
    records = [json.loads(line) for line in (ROOT / entry["file"]).read_text(encoding="utf-8").splitlines()]
    first = entry["center_block"] - 60
    records = [x for x in records if first <= x["block_number"] < first + 120]
    if [x["block_number"] for x in records] != list(range(first, first + 120)):
        raise RuntimeError(f"incomplete historical slice {period}")
    candles = {asset: _candles(period, symbol) for asset, symbol in
               (("ETH", "ETHUSDT"), ("WBTC_PROXY", "BTCUSDT"))}
    raw_prices = []
    metadata = []
    for block in records:
        selected = {}
        ages = {}
        for asset, (closes, values) in candles.items():
            index = bisect.bisect_right(closes, block["timestamp_utc"] * 1000) - 1
            if index < 0:
                raise RuntimeError(f"missing closed candle: {period} {block['block_number']} {asset}")
            age = (block["timestamp_utc"] * 1000 - closes[index]) / 1000
            if age > 300:
                raise RuntimeError(f"stale candle: {period} {block['block_number']} {asset} {age}s")
            selected[asset] = values[index]
            ages[asset] = age
        raw_prices.append(selected)
        metadata.append({**block, "candle_age_eth_seconds": ages["ETH"],
                         "candle_age_btc_seconds": ages["WBTC_PROXY"]})
    prices = [{"ETH": 100 * x["ETH"] / raw_prices[0]["ETH"],
               "WBTC_PROXY": 200 * x["WBTC_PROXY"] / raw_prices[0]["WBTC_PROXY"]}
              for x in raw_prices]
    seed = seed_for("historical", period, 0)
    state = initial_state(seed, base_fee=records[0]["base_fee_per_gas_wei"])
    configs = [BlockConfig(gas_limit=x["gas_limit"], background_gas=min(x["gas_used"], x["gas_limit"]),
                           slots=2, gamma_arb=.5, seed=seed) for x in records]
    return Scenario("historical", period, 0, seed, state, prices, configs, metadata)


def candidates() -> list[tuple[str, Mechanism]]:
    return [("M0", Mechanism("M0"))] + [
        (f"M1_{i}", Mechanism("M1", cap_fraction=v)) for i, v in enumerate((.0025, .005, .01), 1)
    ] + [
        (f"M2_{i}", Mechanism("M2", b_min=x, b_slope=y, b_max=z))
        for i, (x, y, z) in enumerate(((.02, .10, .08), (.02, .20, .10),
                                       (.03, .10, .08), (.03, .20, .10)), 1)
    ] + [(f"M3_{i}", Mechanism("M3", alpha=v)) for i, v in enumerate((.10, .25, .40), 1)]


def lambdas(value: float) -> dict[tuple[str, str], float]:
    return {key: value for key in LAMBDA_KEYS}


def run_path(scenario: Scenario, mechanism: Mechanism, lam: float, *, horizon: int = 2,
             order_flow: str = "tip_desc", gamma_arb: float = .5,
             theta_dev: float = 0.0, heartbeat: int = 1, deadline: float | None = None) -> dict:
    state = scenario.state
    initial_debt = sum(p.debt for p in state.positions.values())
    policy = RollingHorizonSPEPolicy(horizon=horizon, candidate_limit=1,
                                      bid_tiers_wei=(10_000_000_000, 40_000_000_000), max_nodes=10_000)
    traces = []
    certificates = 0
    degenerate = 0
    attempted = 0
    unsolved = 0
    failures = 0
    included = 0
    submissions = 0
    burned_usd = 0.0
    tip_usd = 0.0
    peak_drawdown = 0.0
    started = time.perf_counter()
    for t, price in enumerate(scenario.prices):
        if deadline is not None and time.perf_counter() > deadline:
            raise TimeoutError("Gate 2B 15-minute total wall-time budget exceeded")
        source = scenario.configs[t]
        config = BlockConfig(gas_limit=source.gas_limit, background_gas=source.background_gas,
                             slots=source.slots, gas_success=source.gas_success, gas_revert=source.gas_revert,
                             order_flow=order_flow, seed=source.seed, gamma_arb=gamma_arb)
        # Only the latest observed price/gas reaches the current decision; the
        # short-horizon game holds those public inputs constant in its forecast.
        forecast = [price] * min(horizon, len(scenario.prices) - t)
        pre_spot = {asset: spot(pool) for asset, pool in state.pools.items()}
        old_burn, old_tip = state.burned_eth_wei, state.block_producer_eth_wei
        observed_base = scenario.metadata[t].get("base_fee_per_gas_wei")
        simulated_base = state.base_fee_wei
        attempted += 1
        try:
            actions, solution = policy.plan(state, forecast, mechanism, config, lambdas(lam),
                                            theta_dev=theta_dev, heartbeat=heartbeat)
            block = run_block(state, price, actions, mechanism, config, lambdas(lam), theta_dev, heartbeat)
        except RuntimeError as exc:
            if "unsolved" not in str(exc):
                raise
            unsolved += 1
            return {"error": str(exc), "unsolved_rate": unsolved / attempted,
                    "degenerate_rate": degenerate / certificates if certificates else "N/A",
                    "traces": traces, "elapsed_seconds": time.perf_counter() - started}
        certificates += len(solution.certificates)
        degenerate += sum(c.degenerate for c in solution.certificates)
        submissions += sum(not a.is_wait for a in actions.values())
        failures += sum(r.status == "reverted" for r in block.receipts)
        included += sum(r.status in ("succeeded", "reverted") for r in block.receipts)
        delta_burn = (block.state.burned_eth_wei - old_burn) * price["ETH"] / 1e18
        delta_tip = (block.state.block_producer_eth_wei - old_tip) * price["ETH"] / 1e18
        burned_usd += delta_burn
        tip_usd += delta_tip
        drawdown = max(max(0.0, 1 - block.state.post_liq_spot[asset] / pre_spot[asset]) for asset in pre_spot)
        peak_drawdown = max(peak_drawdown, drawdown)
        traces.append({"block_index": t, "scenario_id": scenario.scenario_id,
                       "block_number": scenario.metadata[t].get("block_number", "N/A"),
                       "timestamp_utc": scenario.metadata[t].get("timestamp_utc", "N/A"),
                       "candle_age_eth_seconds": scenario.metadata[t].get("candle_age_eth_seconds", "N/A"),
                       "candle_age_btc_seconds": scenario.metadata[t].get("candle_age_btc_seconds", "N/A"),
                       "external_eth": price["ETH"], "external_btc_proxy": price["WBTC_PROXY"],
                       "pre_liq_spot_eth": pre_spot["ETH"], "pre_liq_spot_btc_proxy": pre_spot["WBTC_PROXY"],
                       "post_liq_spot_eth": block.state.post_liq_spot["ETH"],
                       "post_liq_spot_btc_proxy": block.state.post_liq_spot["WBTC_PROXY"],
                       "end_spot_eth": spot(block.state.pools["ETH"]),
                       "end_spot_btc_proxy": spot(block.state.pools["WBTC_PROXY"]),
                       "eligible_B_ids": "|".join(block.eligible_before["B"]),
                       "eligible_B_count": len(block.eligible_before["B"]),
                       "submitted_count": sum(not a.is_wait for a in actions.values()),
                       "included_count": sum(r.status in ("succeeded", "reverted") for r in block.receipts),
                       "revert_count": sum(r.status == "reverted" for r in block.receipts),
                       "gas_used": block.gas_used, "background_gas": config.background_gas,
                       "gas_limit": config.gas_limit, "base_fee_simulated_wei": simulated_base,
                       "base_fee_observed_wei": observed_base if observed_base is not None else "N/A",
                       "base_fee_burned_usd_block": delta_burn, "priority_tip_usd_block": delta_tip,
                       "cumulative_written_off_A": block.state.cumulative_written_off_debt["A"],
                       "cumulative_written_off_B": block.state.cumulative_written_off_debt["B"],
                       "protocol_rebate_A": block.state.protocol_rebate_reserve["A"],
                       "protocol_rebate_B": block.state.protocol_rebate_reserve["B"]})
        state = block.state
    metrics = terminal_metrics(state)
    equity = sum(max(0.0, sum(q * state.oracle[(p.protocol, a)] for a, q in p.collateral.items()) - p.debt)
                 for p in state.positions.values()) / 1200.0
    return {"net_bad_debt_ratio": metrics["realizable_bad_debt_net_total"] / initial_debt,
            "gross_bad_debt_ratio": sum(metrics["realizable_bad_debt_gross"].values()) / initial_debt,
            "oracle_shortfall_ratio": sum(metrics["total_oracle_shortfall"].values()) / initial_debt,
            "borrower_residual_equity_ratio": equity,
            "cascade_amplification": metrics["cascade_amplification"] if metrics["cascade_amplification"] is not None else "N/A",
            "peak_endogenous_drawdown": peak_drawdown,
            "proposer_tip_plus_burned_usd": tip_usd + burned_usd,
            "base_fee_burned_usd": burned_usd, "priority_tip_usd": tip_usd,
            "protocol_rebate_A": state.protocol_rebate_reserve["A"],
            "protocol_rebate_B": state.protocol_rebate_reserve["B"],
            "revert_rate": failures / included if included else "N/A",
            "participation_rate": submissions / (2 * len(scenario.prices)),
            "inclusion_rate": included / (2 * len(scenario.prices)),
            "unsolved_rate": unsolved / attempted,
            "degenerate_rate": degenerate / certificates if certificates else "N/A",
            "degenerate_count": degenerate, "certificate_count": certificates,
            "unsolved_count": unsolved, "attempted_calls": attempted,
            "total_initial_debt": initial_debt, "elapsed_seconds": time.perf_counter() - started,
            "traces": traces}


def run_pair(scenario: Scenario, mechanism: Mechanism, *, horizon: int = 2,
             lam: float = .5, order_flow: str = "tip_desc", gamma_arb: float = .5,
             theta_dev: float = 0.0, heartbeat: int = 1, deadline: float | None = None) -> tuple[dict, list[dict]]:
    kwargs = dict(horizon=horizon, order_flow=order_flow, gamma_arb=gamma_arb,
                  theta_dev=theta_dev, heartbeat=heartbeat, deadline=deadline)
    control = run_path(scenario, mechanism, 0.0, **kwargs)
    if "error" in control:
        return {"error": control["error"], "unsolved_rate": control["unsolved_rate"],
                "degenerate_rate": control["degenerate_rate"]}, []
    treatment = run_path(scenario, mechanism, lam, **kwargs)
    if "error" in treatment:
        return {"error": treatment["error"], "unsolved_rate": treatment["unsolved_rate"],
                "degenerate_rate": treatment["degenerate_rate"]}, []
    new_at_same_block = [set(t["eligible_B_ids"].split("|")) - set(c["eligible_B_ids"].split("|"))
                         for c, t in zip(control["traces"], treatment["traces"], strict=True)]
    spillover = len(set().union(*new_at_same_block) - {""})
    b_t = set().union(*(set(x["eligible_B_ids"].split("|")) for x in treatment["traces"])) - {""}
    b_c = set().union(*(set(x["eligible_B_ids"].split("|")) for x in control["traces"])) - {""}
    traces = []
    for label, path in (("control", control), ("treatment", treatment)):
        for block in path["traces"]:
            traces.append({**block, "path": label, "lambda": 0.0 if label == "control" else lam})
    row = {k: v for k, v in treatment.items() if k != "traces"}
    row.update({"causal_b_spillover_count": spillover,
                "strict_excess_b_breach_count": len(b_t - b_c),
                "control_unsolved_rate": control["unsolved_rate"],
                "control_degenerate_rate": control["degenerate_rate"],
                "control_net_bad_debt_ratio": control["net_bad_debt_ratio"],
                "control_peak_endogenous_drawdown": control["peak_endogenous_drawdown"],
                "control_proposer_tip_plus_burned_usd": control["proposer_tip_plus_burned_usd"],
                "control_participation_rate": control["participation_rate"],
                "control_revert_rate": control["revert_rate"],
                "pair_elapsed_seconds": treatment["elapsed_seconds"] + control["elapsed_seconds"],
                "pair_unsolved_count": control["unsolved_count"] + treatment["unsolved_count"],
                "pair_degenerate_count": control["degenerate_count"] + treatment["degenerate_count"],
                "pair_certificate_count": control["certificate_count"] + treatment["certificate_count"]})
    return row, traces


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        raise ValueError(f"empty CSV {path}")
    fields = list(dict.fromkeys(k for row in rows for k in row))
    with path.open("w", encoding="utf-8", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source))
