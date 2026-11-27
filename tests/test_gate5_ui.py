"""Gate 5 UI contract: frozen evidence, Vietnamese labels and live state behavior."""

from __future__ import annotations

import re
import subprocess
import tomllib
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from defi_contagion_ui import charts
from defi_contagion_ui.data_loader import claims_table, csv_table, document, json_data, reference_health, verify_snapshot
from defi_contagion_ui.markdown_sanitizer import sanitize_markdown
from defi_contagion_ui.whatif import PRESETS, canonical_signature, default_positions, is_stale, positions_with_initial_hf, run_demo

ROOT = Path(__file__).resolve().parents[1]
BANNED = (
    "net_bad_debt_ratio", "causal_b_spillover_count", "peak_endogenous_drawdown",
    "proposer_tip_plus_burned_usd", "tip_desc", "gamma_arb", "cap_fraction",
    "strict_excess_b_breach_count", "realizable_bad_debt_net_total",
)


def test_dark_theme_text_contrast() -> None:
    theme = tomllib.loads((ROOT / ".streamlit/config.toml").read_text(encoding="utf-8"))["theme"]
    assert theme["base"] == "dark"
    assert theme["backgroundColor"] == "#090C12"
    assert theme["secondaryBackgroundColor"] == "#111622"
    assert theme["primaryColor"] == "#22D3EE"
    css = (ROOT / "src/defi_contagion_ui/terminal.css").read_text(encoding="utf-8")
    assert "font-family:Inter" in css and "JetBrains Mono" in css
    for family in ("inter", "jetbrains-mono"):
        for subset in ("latin", "vietnamese"):
            assert (ROOT / "src/defi_contagion_ui/fonts" / f"{family}-{subset}-wght-normal.woff2").stat().st_size > 5000

    def lightness(color: str) -> float:
        values = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        linear = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in values]
        return sum(a * b for a, b in zip((.2126, .7152, .0722), linear, strict=True))

    a, b = sorted((lightness(theme["textColor"]), lightness(theme["backgroundColor"])), reverse=True)
    assert (a + .05) / (b + .05) >= 4.5


def test_gate1_to_gate4_bytes_are_unchanged() -> None:
    protected = ["docs/MATH_SPEC.md", "docs/EXPERIMENT_PROTOCOL.md", "docs/CLAIMS_EVIDENCE_LIMITS.md",
                 "docs/TRUST_MODEL.md", "REPORT.md", "DATA_CARD.md", "data/manifest.json",
                 "src/defi_contagion", "evm/contracts", "artifacts/gate2", "artifacts/gate3"]
    paths = subprocess.check_output(["git", "ls-tree", "-r", "--name-only", "ccf7e23", "--", *protected],
                                    cwd=ROOT, text=True).splitlines()
    assert len(paths) >= 35
    for path in paths:
        # Compare canonical Git bytes: Windows text checkout may materialize CRLF.
        before = subprocess.check_output(["git", "rev-parse", f"ccf7e23:{path}"], cwd=ROOT).strip()
        now = subprocess.check_output(["git", "hash-object", f"--path={path}", path], cwd=ROOT).strip()
        assert before == now, path


def _figures():
    dev = csv_table("dev_summary_pareto.csv")
    holm = csv_table("heldout_holm_stats.csv")
    family = csv_table("heldout_by_family_summary.csv")
    sens = csv_table("sensitivity_runs.csv")
    trace = csv_table("heldout_block_traces.csv")
    hist = csv_table("historical_block_traces.csv")
    gas = csv_table("gas_benchmark.csv")
    summary = json_data("gas_benchmark_summary.json")
    small_trace = [dict(path="treatment", block_index=0, external_eth=100, pre_liq_spot_eth=100,
                        end_spot_eth=99, cumulative_written_off_A=0, cumulative_written_off_B=0),
                   dict(path="treatment", block_index=1, external_eth=98, pre_liq_spot_eth=99,
                        end_spot_eth=97, cumulative_written_off_A=1, cumulative_written_off_B=0)]
    return [
        charts.system_map(),
        charts.health_reference(reference_health("H1_00", "B"), "B"),
        charts.eligibility_map(trace[(trace.scenario_id == "H1_00") & (trace.mechanism == "M0") & (trace.path == "treatment")]),
        charts.dev_pareto(dev),
        charts.heldout_endpoints(holm, "net_bad_debt_ratio"),
        charts.heldout_tradeoff(holm),
        charts.family_debt(family, "H2"),
        charts.family_flows(family, "H2"),
        charts.sensitivity(sens, "order_flow"),
        charts.historical(hist, "2024-08", "M0"),
        charts.historical_fee(hist, "2024-08", "M0"),
        charts.historical_dual(hist, "2024-08", "M0"),
        charts.gas_receipts(gas, summary),
        charts.gas_payers(summary),
        charts.gas_payer(summary, "protocol_admin"),
        charts.gas_payer(summary, "liquidator"),
        charts.demo_prices(small_trace),
        charts.demo_debt(small_trace),
        charts.demo_dual(small_trace),
        charts.gas_sensitivity(summary, 80),
    ]


def test_all_plotly_charts_follow_legend_and_label_contract() -> None:
    figures = _figures()
    assert len(figures) == 20
    for fig in figures:
        layout = fig.layout
        assert layout.legend.orientation == "h"
        assert layout.legend.y >= 1.0
        assert layout.legend.x == 0
        assert layout.margin.t >= 70
        visible = " ".join([str(layout.title.text), str(layout.xaxis.title.text), str(layout.yaxis.title.text),
                            *(str(t.name) + " " + str(t.hovertemplate) for t in fig.data)])
        assert not any(term in visible for term in BANNED), visible
    pareto = charts.dev_pareto(csv_table("dev_summary_pareto.csv"))
    assert all(trace.type == "scatter" and trace.mode == "lines+markers" for trace in pareto.data)
    assert len(pareto.data) == 11
    assert {trace.y[-1] for trace in pareto.data} == set(csv_table("dev_summary_pareto.csv")["candidate_id"])
    assert all(trace.hovertemplate for trace in pareto.data)
    tradeoff = charts.heldout_tradeoff(csv_table("heldout_holm_stats.csv"))
    assert len(tradeoff._grid_ref) == 2 and all(len(row) == 2 for row in tradeoff._grid_ref)
    assert len(tradeoff.data) == 12
    assert all(trace.type == "scatter" and trace.error_x.type == "data" for trace in tradeoff.data)
    assert {trace.marker.color for trace in tradeoff.data} == {"#F43F5E", "#10B981"}
    historical = charts.historical_dual(csv_table("historical_block_traces.csv"), "2024-08", "M0")
    assert len(historical._grid_ref) == 2 and historical.layout.hovermode == "x unified"
    assert historical.data[0].line.shape == "hv"
    assert len(charts.demo_dual([dict(path="treatment", block_index=i, external_eth=100,
                                     pre_liq_spot_eth=100, end_spot_eth=99,
                                     cumulative_written_off_A=0, cumulative_written_off_B=0)
                                 for i in range(2)])._grid_ref) == 2
    summary = json_data("gas_benchmark_summary.json")
    sensitivity = charts.gas_sensitivity(summary, 80)
    lines = [trace for trace in sensitivity.data if trace.mode == "lines"]
    assert len(lines) == 4
    for line, target in zip(lines, (105.0, 70.1, 100.3, 89.7), strict=True):
        slope = (line.y[-1] - line.y[0]) / (line.x[-1] - line.x[0])
        assert abs((-line.y[0] / slope) - target) < .25
    admin = charts.gas_payer(summary, "protocol_admin")
    liquidator = charts.gas_payer(summary, "liquidator")
    assert admin.layout.yaxis.range[1] > liquidator.layout.yaxis.range[1] * 5
    assert [int(v) for v in admin.data[0].y] == [summary["lifecycle_gas_by_mode_phase_payer"][f"{m}|success_pair|protocol_admin"] for m in ("M0", "M1", "M2", "M3")]


def test_markdown_is_safe_and_claims_are_searchable() -> None:
    assert len(claims_table()) == 16
    for name in ("REPORT.md", "docs/CLAIMS_EVIDENCE_LIMITS.md", "docs/TRUST_MODEL.md", "DATA_CARD.md"):
        cleaned = sanitize_markdown(document(name))
        for target in re.findall(r"!?\[[^\]]*\]\(([^)]+)\)", cleaned):
            assert target.startswith("https://"), (name, target)
        assert not any(term in cleaned for term in BANNED), name
    assert sanitize_markdown("[Nguồn](file:///C:/secret.csv) [Web](https://example.org/x)") == "Nguồn [Web](https://example.org/x)"


def test_locked_snapshot_status_and_initial_hf_recalculate() -> None:
    passed, total, errors = verify_snapshot()
    assert passed == total and total >= 27 and not errors
    table = default_positions()
    first = positions_with_initial_hf(table)
    assert "HF ban đầu" in first.columns and first["HF ban đầu"].notna().all()
    edited = table.copy()
    edited.loc[0, "Nợ (USD nghiên cứu)"] *= 2
    second = positions_with_initial_hf(edited)
    assert second.loc[0, "HF ban đầu"] < first.loc[0, "HF ban đầu"]


def test_signature_and_stale_state_machine() -> None:
    table = default_positions()
    params = dict(next(iter(PRESETS.values())))
    first = canonical_signature(table, params)
    assert first == canonical_signature(table[table.columns[::-1]].iloc[::-1].reset_index(drop=True), dict(reversed(list(params.items()))))
    assert not is_stale(first, first)
    changed_table = table.copy()
    changed_table.loc[0, "Nợ (USD nghiên cứu)"] += 1
    changed = canonical_signature(changed_table, params)
    assert changed != first and is_stale(changed, first)
    assert not is_stale(changed, changed)
    changed_params = dict(params, base_fee=params["base_fee"] + 1)
    assert is_stale(canonical_signature(table, changed_params), first)
    # A numeric display round-trip must not create a false stale warning.
    retyped = table.copy()
    retyped["Thế chấp (đơn vị)"] = retyped["Thế chấp (đơn vị)"].map(lambda x: float(f"{x:.8f}"))
    assert canonical_signature(retyped, params) == first


@pytest.mark.parametrize("index", range(3))
def test_stage_preset_finishes_within_three_seconds(index: int) -> None:
    name, params = list(PRESETS.items())[index]
    result = run_demo(default_positions(), params)
    assert result["elapsed_seconds"] <= 3.0, (name, result["elapsed_seconds"])
    assert result["metrics"]["unsolved_rate"] == 0
    assert len(result["traces"]) == 2 * params["blocks"]


def test_app_renders_five_preloaded_tabs_and_stale_transition() -> None:
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
    assert not app.exception
    assert len(app.tabs) == 5 and all(len(list(tab.children)) > 2 for tab in app.tabs)
    assert len(app.get("plotly_chart")) >= 12
    text = " ".join(str(x.value) for x in app.markdown if x.value)
    assert r"\n" not in text
    assert "Rủi ro Lây nhiễm Thanh lý trong DeFi Lending" in text
    assert "M0: 0.000013" in text
    assert text.count("Bằng chứng định lượng:") >= 16
    assert "BẰNG CHỨNG NGHIÊN CỨU ĐÃ KHÓA" in text
    assert "DEMO CỤC BỘ" in text
    assert "CHƯA MAINNET" in text
    assert '<svg class="flow-circuit"' in text
    assert not any(term in text for term in BANNED)
    assert all(code in text for code in (f"C{i:02d}" for i in range(1, 17)))
    assert text.count("**Nhận định:**") >= 16
    assert text.count("**Bằng chứng định lượng:**") >= 16
    assert text.count("**Giới hạn không được suy rộng:**") >= 16
    for table in app.dataframe:
        assert not any(term in " ".join(map(str, table.value.columns)) for term in BANNED)
    holm_tables = [table.value for table in app.dataframe if "Thước đo" in table.value.columns and "p Holm" in table.value.columns]
    assert len(holm_tables) == 1 and len(holm_tables[0]) == 12
    assert "HF ban đầu" in app.get("data_editor")[0].value.columns
    assert any("hash khớp offline" in str(x.value) for x in app.success)
    assert not app.button(key="ui_compare").disabled
    assert all(not x.proto.disabled for x in app._tree if x.type == "download_button")

    app.selectbox(key="overview_protocol").set_value("B").run()
    assert not app.exception and len(app.get("plotly_chart")) >= 13

    app.slider(key="ui_base_fee").set_value(80).run()
    assert not app.exception
    assert app.button(key="ui_compare").disabled
    assert all(x.proto.disabled for x in app._tree if x.type == "download_button")
    assert any("DỮ LIỆU CŨ" in str(w.value) for w in app.warning)

    app.button(key="ui_run").click().run()
    assert not app.exception
    assert not app.button(key="ui_compare").disabled
    assert all(not x.proto.disabled for x in app._tree if x.type == "download_button")
    assert not any("DỮ LIỆU CŨ" in str(w.value) for w in app.warning)
