"""Read frozen artifacts without mutating them or calling a network API."""

from __future__ import annotations

import json
import hashlib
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
                            "Tài sản": "WBTC" if "WBTC_PROXY" in position.collateral else "ETH",
                            "HF tham chiếu": hf})
    return pd.DataFrame(records)


@lru_cache(maxsize=1)
def verify_snapshot() -> tuple[int, int, list[str]]:
    """Offline SHA check for frozen inputs/artifacts and Gate 4 documents."""
    gate2 = json.loads((A2 / "gate2_manifest.json").read_text(encoding="utf-8"))
    gate3 = json.loads((A3 / "gate3_manifest.json").read_text(encoding="utf-8"))
    expected = {
        "docs/MATH_SPEC.md": gate2["math_spec_sha256"],
        "docs/EXPERIMENT_PROTOCOL.md": gate2["experiment_protocol_sha256"],
        "data/manifest.json": gate2["data_manifest_sha256"],
        "artifacts/gate2/gate2_manifest.json": gate3["locked_gate1_gate2_sha256"]["artifacts/gate2/gate2_manifest.json"],
        "REPORT.md": "CFBBA1541B4ECB6F32297DC65BC219F0C67C5537E92C9C1B24BA6D6D4E091B8C",
        "docs/CLAIMS_EVIDENCE_LIMITS.md": "A03E300D4E87932F6A87C00975DD1874338F5D3E50362B47652516ED04C9A2EC",
        "docs/TRUST_MODEL.md": "7C3E606205BCC5D309CEAF4EBD50D7BFFC7CB10A0F28AFE028105FE0E598485A",
        "DATA_CARD.md": "1C58C93DE1D51177EEDD8E2B2F99C0551BE7B73AC26DA69BE13A0024C0BBCF8D",
    }
    expected.update({f"artifacts/gate2/{name}": digest for name, digest in gate2["artifact_files"].items()})
    expected.update({f"artifacts/gate3/{name}": digest for name, digest in gate3["artifacts"].items()})
    raw = json.loads((ROOT / "data/manifest.json").read_text(encoding="utf-8"))
    for entry in raw["entries"]:
        if (ROOT / entry["file"]).exists():
            expected[entry["file"]] = entry["sha256"]
    errors = []
    for name, digest in expected.items():
        content = (ROOT / name).read_bytes()
        if name in {"REPORT.md", "docs/CLAIMS_EVIDENCE_LIMITS.md", "docs/TRUST_MODEL.md", "DATA_CARD.md"}:
            content = content.replace(b"\r\n", b"\n")
        if hashlib.sha256(content).hexdigest().upper() != digest.upper():
            errors.append(name)
    return len(expected) - len(errors), len(expected), errors
