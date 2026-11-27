"""Offline, read-only consistency checks for the Gate 4 evidence package."""

from __future__ import annotations

import csv
import hashlib
import json
import re
import subprocess
from pathlib import Path
from urllib.parse import unquote

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
A2 = ROOT / "artifacts/gate2"
A3 = ROOT / "artifacts/gate3"
REPORT = (ROOT / "REPORT.md").read_text(encoding="utf-8")
CLAIMS = (ROOT / "docs/CLAIMS_EVIDENCE_LIMITS.md").read_text(encoding="utf-8")
TRUST = (ROOT / "docs/TRUST_MODEL.md").read_text(encoding="utf-8")


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def fmt(value: str | float, decimals: int = 6) -> str:
    return f"{float(value):.{decimals}f}"


def signed(value: str | float) -> str:
    return f"{float(value):+.6f}"


def markdown_table(header_prefix: str) -> list[list[str]]:
    lines = REPORT.splitlines()
    idx = next(i for i, line in enumerate(lines) if line.startswith(header_prefix))
    assert lines[idx + 1].startswith("| ---")
    result = []
    for line in lines[idx + 2 :]:
        if not line.startswith("|"):
            break
        result.append([cell.strip() for cell in line.strip("|").split("|")])
    return result


def test_locked_hashes_and_protected_tree() -> None:
    gate2 = json.loads((A2 / "gate2_manifest.json").read_text(encoding="utf-8"))
    gate3 = json.loads((A3 / "gate3_manifest.json").read_text(encoding="utf-8"))
    frozen = json.loads((A2 / "frozen_config.json").read_text(encoding="utf-8"))
    fixed = {
        "docs/MATH_SPEC.md": "D5EFED9516BA48953459BD52D0E267D57330F37F290F705369918D0A240B91B2",
        "data/manifest.json": "FAB0A30DBED176AB8617891321D70BDDAB88D4F98C3489313F0384D9943FE7F3",
        "docs/EXPERIMENT_PROTOCOL.md": "DFCBAEC5C458F97B96F0C2EB3E12D84E8CF98A25AB93F25961FF86C7B1E2C0AE",
        "artifacts/gate2/frozen_config.json": "4D07DEA4A85108549C461BBED3CCA5E9DB36FAD256DD190B30FF2424A8459A72",
        "artifacts/gate2/gate2_manifest.json": "7980C12BDFE616312BE05D01B776C0F24B2F9A34E9088F6B62170EFABAE669B1",
    }
    assert gate3["locked_gate1_gate2_sha256"] == fixed
    assert gate2["math_spec_sha256"] == fixed["docs/MATH_SPEC.md"]
    assert gate2["data_manifest_sha256"] == fixed["data/manifest.json"]
    assert gate2["experiment_protocol_sha256"] == fixed["docs/EXPERIMENT_PROTOCOL.md"]
    for path, expected in fixed.items():
        assert sha(ROOT / path) == expected, path
    for name, expected in gate2["artifact_files"].items():
        assert sha(A2 / name) == expected, name
    for path, expected in frozen["code_files_sha256"].items():
        assert sha(ROOT / path) == expected, path
    for name, expected in gate3["artifacts"].items():
        assert sha(A3 / name) == expected, name
    assert sha(A2 / "frozen_config.json") == gate2["frozen_config_sha256"]
    sidecar = (A2 / "frozen_config.json.sha256").read_text(encoding="utf-8")
    assert gate2["frozen_config_sha256"].lower() in sidecar.lower()

    raw = json.loads((ROOT / "data/manifest.json").read_text(encoding="utf-8"))
    assert len(raw["entries"]) == 6
    for entry in raw["entries"]:
        path = ROOT / entry["file"]
        if path.exists():
            assert sha(path) == entry["sha256"].upper(), path
            assert path.stat().st_size == entry["bytes"]
        if entry.get("publisher_sha256"):
            assert entry["publisher_sha256"] == entry["sha256"]

    protected = subprocess.check_output(
        ["git", "ls-tree", "-r", "--name-only", "2bb33fc", "--", "src/defi_contagion", "evm/contracts"], cwd=ROOT, text=True
    ).splitlines()
    for path in protected:
        old = subprocess.check_output(["git", "show", f"2bb33fc:{path}"], cwd=ROOT)
        assert hashlib.sha256(old).hexdigest().upper() == sha(ROOT / path), path


def test_dev_table_matches_all_candidates() -> None:
    actual = markdown_table("| Ứng viên |")
    source = read_csv(A2 / "dev_summary_pareto.csv")
    assert len(actual) == len(source) == 11
    for got, row in zip(actual, source, strict=True):
        assert got == [row["candidate_id"], fmt(row["mean_d"]), fmt(row["mean_s"]), fmt(row["J"]),
                       "Có" if row["is_pareto"] == "True" else "Không",
                       "Có" if row["selected_for_mechanism"] == "True" else "Không"]
    assert {r[0] for r in actual if r[4] == "Có"} == {"M1_1"}


def test_heldout_holm_table_and_signs() -> None:
    actual = markdown_table("| So sánh |")
    source = read_csv(A2 / "heldout_holm_stats.csv")
    assert len(actual) == len(source) == 12
    for got, row in zip(actual, source, strict=True):
        assert got == [row["comparison"], row["endpoint"], signed(row["mean_diff"]),
                       f"[{fmt(row['bootstrap_ci_low'])}, {fmt(row['bootstrap_ci_high'])}]",
                       signed(row["median_diff"]),
                       f"{row['win_count']}/{row['loss_count']}/{row['tie_count']}",
                       fmt(row["raw_p"], 9), fmt(row["holm_adjusted_p"], 9)]
        assert row["n"] == "24" and row["holm_reject_0_05"] == "True"
        if row["endpoint"] == "net_bad_debt_ratio":
            assert float(row["mean_diff"]) > 0
        else:
            assert float(row["mean_diff"]) < 0
    assert fmt(max(float(r["holm_adjusted_p"]) for r in source), 9) in REPORT


def test_family_table_and_claims() -> None:
    actual = markdown_table("| Họ | M | Gross |")
    source = read_csv(A2 / "heldout_by_family_summary.csv")
    assert len(actual) == len(source) == 12
    for got, row in zip(actual, source, strict=True):
        assert got == [row["family"], row["mechanism"], fmt(row["mean_gross_bad_debt_ratio"]),
                       fmt(row["mean_net_bad_debt_ratio"]), fmt(row["mean_causal_b_spillover_count"], 3),
                       fmt(row["mean_strict_excess_b_breach_count"], 3), fmt(row["mean_participation_rate"]),
                       "N/A" if row["mean_revert_rate"] == "N/A" else fmt(row["mean_revert_rate"]),
                       fmt(row["mean_base_fee_burned_usd"], 5), fmt(row["mean_priority_tip_usd"], 5),
                       fmt(row["mean_protocol_rebate_A"], 5), fmt(row["mean_protocol_rebate_B"], 5)]
        assert float(row["mean_strict_excess_b_breach_count"]) == 0
    h2m1 = next(r for r in source if r["family"] == "H2" and r["mechanism"] == "M1")
    assert "mean_net_bad_debt_ratio=" + fmt(h2m1["mean_net_bad_debt_ratio"]).replace(".", ",") in CLAIMS
    assert "`" + fmt(h2m1["mean_net_bad_debt_ratio"]).replace(".", ",") + "`" in REPORT
    assert h2m1["mean_revert_rate"] == "N/A"


def test_sensitivity_historical_runtime_and_gas() -> None:
    sensitivity = markdown_table("| Trục (net / spill) |")
    source = read_csv(A2 / "sensitivity_runs.csv")
    axes = [("λ=0", "lambda", "0.0"), ("λ=0,25", "lambda", "0.25"), ("λ=0,5", "baseline", "frozen"),
            ("λ=1", "lambda", "1.0"), ("Order random", "order_flow", "random"),
            ("Order adversarial", "order_flow", "adversarial"), ("γ=0", "gamma_arb", "0.0"),
            ("γ=1", "gamma_arb", "1.0"), ("Oracle gated", "oracle_gate", "theta=.02,heartbeat=5"),
            ("H=2 (8 block)", "horizon", "2"), ("H=3 (8 block)", "horizon", "3")]
    assert len(sensitivity) == len(axes)
    for got, (label, axis, value) in zip(sensitivity, axes, strict=True):
        assert got[0] == label
        for j, mech in enumerate(("M0", "M1", "M2", "M3"), 1):
            subset = [r for r in source if r["axis"] == axis and r["axis_value"] == value and r["mechanism"] == mech]
            assert len(subset) == (3 if axis == "horizon" else 6)
            net = sum(float(r["net_bad_debt_ratio"]) for r in subset) / len(subset)
            spill = sum(float(r["causal_b_spillover_count"]) for r in subset) / len(subset)
            assert got[j] == f"{fmt(net, 5)} / {fmt(spill, 3)}"
    historical = markdown_table("| Cửa sổ | M | Base quan sát")
    source_h = read_csv(A2 / "historical_stress_runs.csv")
    assert len(historical) == len(source_h) == 8
    for got, row in zip(historical, source_h, strict=True):
        assert got == [row["family"], row["mechanism"], fmt(row["mean_base_fee_observed_gwei"]),
                       fmt(row["mean_base_fee_simulated_gwei"]), fmt(row["mean_abs_base_fee_gap_gwei"]),
                       fmt(row["participation_rate"]),
                       "N/A" if row["revert_rate"] == "N/A" else fmt(row["revert_rate"]),
                       row["causal_b_spillover_count"]]
    runtime = json.loads((A2 / "runtime_log.json").read_text(encoding="utf-8"))
    assert fmt(runtime["total_seconds"], 3) in REPORT
    assert runtime["unsolved_count"] == 0
    gas = json.loads((A3 / "gas_benchmark_summary.json").read_text(encoding="utf-8"))
    gas_rows = markdown_table("| M | Hành động | receipt.gasUsed")
    assert len(gas_rows) == len(gas["comparable_receipts"]) == 17
    for got, row in zip(gas_rows, gas["comparable_receipts"], strict=True):
        pct = row["overhead_percent_vs_m0"]
        assert got == [row["mode"], row["action"], str(row["gas_used"]), str(row["delta_gas_vs_m0"]),
                       pct if pct == "N/A" else fmt(pct, 2)]
    lifecycle = markdown_table("| M | Fixture | Admin gas |")
    totals = gas["lifecycle_gas_by_mode_phase_payer"]
    assert len(lifecycle) == len(totals) // 2 == 9
    for mode, fixture, admin, liquidator in lifecycle:
        assert int(admin) == totals[f"{mode}|{fixture}|protocol_admin"]
        assert int(liquidator) == totals[f"{mode}|{fixture}|liquidator"]
    assert str(gas["total_receipts"]) in REPORT and gas["total_receipts"] == 188
    assert str(gas["gate2_assumptions"]["success_gas"]) in REPORT
    assert str(gas["gate2_assumptions"]["revert_gas"]) in REPORT


def test_claims_have_unique_ids_and_correct_key_figures() -> None:
    ids = re.findall(r"^\| (C\d\d) \|", CLAIMS, flags=re.MULTILINE)
    assert ids == [f"C{i:02d}" for i in range(1, 17)]
    source = read_csv(A2 / "heldout_holm_stats.csv")
    for mechanism in ("M1", "M2", "M3"):
        row = next(r for r in source if r["mechanism"] == mechanism and r["endpoint"] == "net_bad_debt_ratio")
        assert "mean_diff=" + signed(row["mean_diff"]).replace(".", ",") in CLAIMS
        assert "holm_adjusted_p=" + fmt(row["holm_adjusted_p"], 9).replace(".", ",") in CLAIMS
    gas_rows = [r for r in source if r["endpoint"] == "proposer_tip_plus_burned_usd"]
    for row in gas_rows:
        assert signed(row["mean_diff"]).replace(".", ",") in CLAIMS
    for name, deg, cert in (("dev_runs.csv", 5, 46046), ("heldout_runs.csv", 0, 42358),
                            ("sensitivity_runs.csv", 47, 114300), ("historical_stress_runs.csv", 0, 22864)):
        data = read_csv(A2 / name)
        assert sum(int(r["pair_degenerate_count"]) for r in data) == deg
        assert sum(int(r["pair_certificate_count"]) for r in data) == cert
        assert all(int(r["pair_unsolved_count"]) == 0 for r in data)
        assert f"{deg}/{cert}" in REPORT
        assert all("unsolved_rate" in r and "degenerate_rate" in r for r in data)
    assert "5/46046" in CLAIMS and "0/42358" in CLAIMS
    source_h = read_csv(A2 / "historical_stress_runs.csv")
    assert all(float(r["participation_rate"]) == 0 and int(r["causal_b_spillover_count"]) == 1
               for r in source_h if r["family"] == "2024-08")
    gas = json.loads((A3 / "gas_benchmark_summary.json").read_text(encoding="utf-8"))
    assert f"`total_receipts={gas['total_receipts']}`" in CLAIMS
    assert str(next(r["gas_used"] for r in gas["comparable_receipts"] if r["mode"] == "M1" and r["action"] == "success_cold")) in CLAIMS


def test_markdown_links_figures_and_guardrails() -> None:
    md_files = [ROOT / "README.md", ROOT / "REPORT.md", ROOT / "DATA_CARD.md", ROOT / "evm/README.md", *sorted((ROOT / "docs").glob("*.md"))]
    checked = 0
    for source in md_files:
        body = source.read_text(encoding="utf-8")
        for target in re.findall(r"!?\[[^\]]*\]\(([^)]+)\)", body):
            if re.match(r"^[a-z]+://", target) or target.startswith("#"):
                continue
            path = (source.parent / unquote(target.split("#", 1)[0])).resolve()
            assert path.exists(), (source, target)
            checked += 1
    assert checked >= 40
    images = sorted((A2 / "figures").glob("*.png"))
    assert len(images) == 5
    for path in images:
        assert path.stat().st_size > 0
        with Image.open(path) as im:
            im.verify()
        with Image.open(path) as im:
            assert all(abs(v - 300) < 1 for v in im.info["dpi"]), path
        assert path.name in REPORT
    for phrase in ("strict_excess_b_breach_count=0", "08/2024", "Compound III `absorb`", "KHÔNG sẵn sàng", "EIP-2929", "nonzero-to-nonzero"):
        assert phrase in REPORT, phrase
    for phrase in ("strict_excess_b_breach_count = 0", "08/2024", "Compound III `absorb`", "KHÔNG sẵn sàng", "EIP-2929", "nonzero-to-nonzero"):
        assert phrase in TRUST, phrase
    for phrase in ("strict_excess_b_breach_count = 0", "08/2024", "Compound III `absorb`", "KHÔNG sẵn sàng", "EIP-2929", "nonzero-to-nonzero"):
        assert phrase in CLAIMS, phrase
    tracked = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).split(b"\0")
    assert all((ROOT / p.decode()).stat().st_size > 0 for p in tracked if p)
