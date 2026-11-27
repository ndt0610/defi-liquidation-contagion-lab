"""Read frozen artifacts without mutating them or calling a network API."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
A2 = ROOT / "artifacts" / "gate2"
A3 = ROOT / "artifacts" / "gate3"


@lru_cache(maxsize=32)
def csv_table(name: str) -> pd.DataFrame:
    allowed = {
        "dev_summary_pareto.csv", "heldout_holm_stats.csv", "heldout_by_family_summary.csv",
        "heldout_block_traces.csv", "sensitivity_runs.csv", "historical_stress_runs.csv",
        "historical_block_traces.csv", "gas_benchmark.csv",
    }
    if name not in allowed:
        raise ValueError("Tệp dữ liệu ngoài danh sách khóa")
    root = A3 if name == "gas_benchmark.csv" else A2
    return pd.read_csv(root / name)


@lru_cache(maxsize=8)
def json_data(name: str) -> dict:
    path = A3 / name if name == "gas_benchmark_summary.json" else A2 / name
    if name not in {"gas_benchmark_summary.json", "frozen_config.json", "runtime_log.json"}:
        raise ValueError("Tệp dữ liệu ngoài danh sách khóa")
    return json.loads(path.read_text(encoding="utf-8"))


@lru_cache(maxsize=8)
def document(name: str) -> str:
    allowed = {"REPORT.md", "DATA_CARD.md", "docs/CLAIMS_EVIDENCE_LIMITS.md", "docs/TRUST_MODEL.md"}
    if name not in allowed:
        raise ValueError("Tài liệu ngoài danh sách khóa")
    return (ROOT / name).read_text(encoding="utf-8")


def claims_table() -> pd.DataFrame:
    rows = []
    for line in document("docs/CLAIMS_EVIDENCE_LIMITS.md").splitlines():
        if line.startswith("| C"):
            cells = [x.strip() for x in line.strip("|").split("|")]
            if len(cells) == 4:
                rows.append(dict(zip(("Mã", "Nhận định", "Bằng chứng", "Giới hạn"), cells, strict=True)))
    return pd.DataFrame(rows)


def reference_health(scenario_id: str, protocol: str, mode: str = "M0") -> pd.DataFrame:
    """Initial-balance HF under observed external prices, not executed-path HF."""
    from scripts.gate2_common import initial_state, seed_for

    family, index = scenario_id.split("_")
    trace = csv_table("heldout_block_traces.csv")
    trace = trace[(trace["scenario_id"] == scenario_id) & (trace["mechanism"] == mode) & (trace["path"] == "treatment")]
    state = initial_state(seed_for("heldout", family, int(index)))
    records = []
    for row in trace.itertuples():
        prices = {"ETH": row.external_eth, "WBTC_PROXY": row.external_btc_proxy}
        for position in state.positions.values():
            if position.protocol != protocol:
                continue
            hf = sum(q * prices[asset] * state.protocols[protocol].liquidation_threshold[asset]
                     for asset, q in position.collateral.items()) / position.debt
            records.append({"Block": int(row.block_index), "Vị thế": position.id,
                            "HF tham chiếu": hf})
    return pd.DataFrame(records)
