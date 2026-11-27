"""Plotly-only charts with a shared Vietnamese visual system."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

from .labels_vi import PALETTE, field, mode

INK = "#e8edf7"
MUTED = "#a6b3ca"
GRID = "#2c3b55"
PANEL = "#142039"
LEGEND = dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0)


def finish(fig: go.Figure, title: str, y: str = "", x: str = "", height: int = 430) -> go.Figure:
    fig.update_layout(
        title=dict(text=title, font=dict(size=18, color=INK), x=0),
        template="plotly_dark", paper_bgcolor=PANEL, plot_bgcolor=PANEL,
        font=dict(family="Inter, Segoe UI, sans-serif", color=INK, size=12),
        legend=LEGEND, margin=dict(l=42, r=28, t=86, b=54),
        height=height, hovermode="closest",
        xaxis=dict(title=x, gridcolor=GRID, zerolinecolor=GRID),
        yaxis=dict(title=y, gridcolor=GRID, zerolinecolor=GRID),
    )
    return fig


def system_map() -> go.Figure:
    nodes = [
        ("Giao thức A", 0, 1.1, "#5ac7c4"), ("Giao thức B", 0, -1.1, "#a995ee"),
        ("Bể CPMM ETH", 1.5, 1.1, "#5ac7c4"), ("Bể CPMM WBTC", 1.5, -1.1, "#a995ee"),
        ("Oracle trễ λ", 3.0, 0, "#f9ba67"),
        ("Thanh lý L1", 4.5, 1.1, "#d8e4f7"), ("Thanh lý L2", 4.5, -1.1, "#d8e4f7"),
    ]
    edges = [(0, 2), (1, 3), (2, 4), (3, 4), (4, 5), (4, 6), (5, 0), (6, 1)]
    fig = go.Figure()
    for i, j in edges:
        a, b = nodes[i], nodes[j]
        fig.add_trace(go.Scatter(x=[a[1], b[1]], y=[a[2], b[2]], mode="lines",
                                 line=dict(color="#51647e", width=2), hoverinfo="skip", showlegend=False))
    for label, x, y, color in nodes:
        fig.add_trace(go.Scatter(x=[x], y=[y], mode="markers+text", text=[label],
                                 textposition="bottom center", marker=dict(size=24, color=color, line=dict(width=2, color=PANEL)),
                                 hovertemplate=f"{label}<extra></extra>", showlegend=False))
    finish(fig, "Tầng 1 · Luồng giá, oracle và quyết định thanh lý", height=340)
    fig.update_xaxes(visible=False, range=[-.45, 5])
    fig.update_yaxes(visible=False, range=[-1.8, 1.8])
    return fig


def health_reference(data: pd.DataFrame, protocol: str) -> go.Figure:
    fig = go.Figure()
    for position, part in data.groupby("Vị thế"):
        fig.add_trace(go.Scatter(x=part["Block"], y=part["HF tham chiếu"], mode="lines+markers",
                                 name=position, line=dict(width=2), marker=dict(size=5),
                                 hovertemplate="Block %{x}<br>HF tham chiếu %{y:.3f}<extra>" + position + "</extra>"))
    fig.add_hline(y=1, line_dash="dash", line_color="#f9ba67", annotation_text="Ngưỡng HF = 1",
                  annotation_position="bottom right")
    return finish(fig, f"Tầng 2 · Giao thức {protocol}: sáu vị thế ban đầu", y="HF tham chiếu", x="Block")


def eligibility_map(trace: pd.DataFrame) -> go.Figure:
    if trace.empty:
        return finish(go.Figure(), "Không có vết đủ điều kiện")
    ids = [f"B{i}" for i in range(6)]
    z = [[int(position in str(ids_in_block).split("|")) for ids_in_block in trace["eligible_B_ids"].fillna("")]
         for position in ids]
    fig = go.Figure(go.Heatmap(z=z, x=trace["block_index"], y=ids, colorscale=[[0, "#1e3048"], [1, "#f9ba67"]],
                               zmin=0, zmax=1, showscale=False,
                               hovertemplate="Block %{x}<br>Vị thế %{y}<br>Đủ điều kiện thanh lý: %{z}<extra></extra>"))
    return finish(fig, "Dấu vết khóa · B đủ điều kiện thanh lý theo block", x="Block", y="Vị thế B", height=320)


def dev_pareto(data: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    for mechanism, part in data.groupby("mechanism", sort=False):
        fig.add_trace(go.Scatter(x=part["mean_d"], y=part["mean_s"], mode="markers", name=mode(mechanism),
                                 marker=dict(size=[16 if x else 10 for x in part["is_pareto"]],
                                             color=PALETTE[mechanism], line=dict(width=2, color=PANEL)),
                                 customdata=[[r.candidate_id, r.J, "Có" if r.is_pareto else "Không"] for r in part.itertuples()],
                                 hovertemplate="Cấu hình %{customdata[0]}<br>Nợ xấu ròng %{x:.6f}<br>Sai khác B / 6: %{y:.4f}<br>Điểm Dev %{customdata[1]:.6f}<br>Thuộc biên Pareto: %{customdata[2]}<extra></extra>"))
    return finish(fig, "Dev · Đánh đổi nợ xấu và sai khác B", x="Nợ xấu ròng trung bình", y="Sai khác B trung bình / 6")


def heldout_endpoints(data: pd.DataFrame, endpoint: str) -> go.Figure:
    part = data[data["endpoint"] == endpoint]
    fig = go.Figure()
    for row in part.itertuples():
        fig.add_trace(go.Bar(x=[row.mechanism], y=[row.mean_diff], name=mode(row.mechanism),
                             marker_color=PALETTE[row.mechanism],
                             error_y=dict(type="data", symmetric=False,
                                          array=[row.bootstrap_ci_high - row.mean_diff],
                                          arrayminus=[row.mean_diff - row.bootstrap_ci_low]),
                             customdata=[[row.holm_adjusted_p, row.raw_p, row.win_count, row.loss_count, row.tie_count]],
                             hovertemplate="Cơ chế %{x}<br>Chênh trung bình %{y:.6f}<br>p Holm %{customdata[0]:.6f}<br>p thô %{customdata[1]:.6f}<br>Thắng/thua/hòa %{customdata[2]}/%{customdata[3]}/%{customdata[4]}<extra></extra>"))
    fig.add_hline(y=0, line_color=MUTED, line_width=1)
    return finish(fig, "Held-out · " + field(endpoint), y="Chênh lệch trung bình so với M0")


def family_debt(data: pd.DataFrame, family: str) -> go.Figure:
    part = data[data["family"] == family]
    fig = go.Figure()
    for col, label, pattern in (("mean_gross_bad_debt_ratio", "Nợ xấu gộp", ""),
                                ("mean_net_bad_debt_ratio", "Nợ xấu ròng", "/")):
        fig.add_trace(go.Bar(x=part["mechanism"], y=part[col], name=label,
                             marker=dict(color=[PALETTE[m] for m in part["mechanism"]], pattern=dict(shape=pattern)),
                             hovertemplate=label + ": %{y:.6f}<extra></extra>"))
    fig.update_layout(barmode="group")
    return finish(fig, f"{family} · Nợ xấu gộp và ròng", y="Tỷ lệ trên nợ ban đầu")


def family_flows(data: pd.DataFrame, family: str) -> go.Figure:
    part = data[data["family"] == family]
    fig = go.Figure()
    for col, label, color in (("mean_base_fee_burned_usd", "Phí cơ sở bị đốt", "#5ac7c4"),
                              ("mean_priority_tip_usd", "Tip cho proposer", "#f9ba67"),
                              ("mean_protocol_rebate_A", "Quỹ A", "#a995ee"),
                              ("mean_protocol_rebate_B", "Quỹ B", "#d8e4f7")):
        fig.add_trace(go.Bar(x=part["mechanism"], y=part[col], name=label, marker_color=color,
                             hovertemplate=label + ": %{y:.3f} USD<extra></extra>"))
    fig.update_layout(barmode="group")
    return finish(fig, f"{family} · Các dòng phí và quỹ tách biệt", y="USD nghiên cứu")


def sensitivity(data: pd.DataFrame, axis: str) -> go.Figure:
    part = data[data["axis"] == axis]
    grouped = part.groupby(["axis_value", "mechanism"], as_index=False)[["net_bad_debt_ratio", "causal_b_spillover_count"]].mean()
    values = list(dict.fromkeys(part["axis_value"].astype(str)))
    value_labels = {"random": "Ngẫu nhiên", "adversarial": "Bất lợi",
                    "theta=.02,heartbeat=5": "Ngưỡng 2% · nhịp 5",
                    "2": "H = 2", "3": "H = 3"}
    fig = go.Figure()
    for mechanism, subset in grouped.groupby("mechanism", sort=False):
        subset = subset.assign(_order=subset["axis_value"].astype(str).map({v: i for i, v in enumerate(values)})).sort_values("_order")
        fig.add_trace(go.Scatter(x=[value_labels.get(str(v), str(v)) for v in subset["axis_value"]], y=subset["causal_b_spillover_count"],
                                 mode="lines+markers", name=mode(mechanism), line=dict(color=PALETTE[mechanism], width=3),
                                 customdata=subset[["net_bad_debt_ratio"]].to_numpy(),
                                 hovertemplate="Lát cắt %{x}<br>Sai khác B %{y:.3f}<br>Nợ xấu ròng %{customdata[0]:.5f}<extra></extra>"))
    return finish(fig, "Độ nhạy · " + field(axis), x=field(axis), y="Sai khác B trung bình")


def historical(trace: pd.DataFrame, period: str, mechanism: str) -> go.Figure:
    part = trace[(trace["family"] == period) & (trace["mechanism"] == mechanism) & (trace["path"] == "treatment")]
    fig = go.Figure()
    for column, label, color in (("external_eth", "ETH ngoại sinh", "#f9ba67"),
                                  ("pre_liq_spot_eth", "Spot ETH trước thanh lý", "#5ac7c4"),
                                  ("end_spot_eth", "Spot ETH cuối block", "#a995ee")):
        fig.add_trace(go.Scatter(x=part["block_index"], y=part[column], mode="lines", name=label,
                                 line=dict(color=color, width=2), hovertemplate="Block %{x}<br>Giá %{y:.3f}<extra>" + label + "</extra>"))
    return finish(fig, f"{period} · Quỹ đạo giá từ 120 block đã khóa", x="Block trong lát cắt", y="Giá ETH quy đổi")


def gas_receipts(data: pd.DataFrame, summary: dict) -> go.Figure:
    allowed = ["success_cold", "success_warm", "success_writeoff", "revert_slippage", "revert_cap_exhausted"]
    part = data[(data["payer"] == "liquidator") & (data["action"].isin(allowed))]
    fig = go.Figure()
    for mechanism, group in part.groupby("mode", sort=False):
        fig.add_trace(go.Bar(x=[field(a) for a in group["action"]], y=group["gas_used"], name=mode(mechanism),
                             marker_color=PALETTE[mechanism], customdata=group[["overhead_percent_vs_m0"]].to_numpy(),
                             hovertemplate="%{x}<br>Receipt %{y:,.0f} gas<br>So với M0: %{customdata[0]}%<extra></extra>"))
    fig.add_hline(y=summary["gate2_assumptions"]["success_gas"], line_dash="dash", line_color="#f9ba67",
                  annotation_text="Giả định thành công Gate 2")
    fig.add_hline(y=summary["gate2_assumptions"]["revert_gas"], line_dash="dot", line_color="#a995ee",
                  annotation_text="Giả định hoàn tác Gate 2")
    fig.update_layout(barmode="group")
    return finish(fig, "Gas đã mine · Chi phí của tác nhân thanh lý", y="Gas dùng theo receipt", height=490)


def gas_payers(summary: dict) -> go.Figure:
    data = summary["lifecycle_gas_by_mode_phase_payer"]
    labels = ["M0", "M1", "M2", "M3"]
    fig = go.Figure()
    for payer, color in (("protocol_admin", "#5ac7c4"), ("liquidator", "#f9ba67")):
        values = [data[f"{m}|success_pair|{payer}"] for m in labels]
        fig.add_trace(go.Bar(x=labels, y=values, name=field(payer), marker_color=color,
                             hovertemplate="%{x}<br>%{y:,.0f} gas<extra>" + field(payer) + "</extra>"))
    fig.update_layout(barmode="group")
    return finish(fig, "Fixture cặp giao dịch · Ai trả gas?", y="Tổng gas trong fixture")


def demo_prices(traces: list[dict]) -> go.Figure:
    part = [r for r in traces if r["path"] == "treatment"]
    fig = go.Figure()
    for key, label, color in (("external_eth", "ETH ngoại sinh", "#f9ba67"),
                              ("pre_liq_spot_eth", "Spot trước thanh lý", "#5ac7c4"),
                              ("end_spot_eth", "Spot cuối block", "#a995ee")):
        fig.add_trace(go.Scatter(x=[r["block_index"] for r in part], y=[r[key] for r in part], mode="lines+markers",
                                 name=label, line=dict(color=color, width=2), hovertemplate="Block %{x}<br>Giá %{y:.3f}<extra>" + label + "</extra>"))
    return finish(fig, "Phiên phản thực · Diễn biến giá ETH", x="Block", y="Giá ETH nghiên cứu")


def demo_debt(traces: list[dict]) -> go.Figure:
    part = [r for r in traces if r["path"] == "treatment"]
    fig = go.Figure()
    for key, label, color in (("cumulative_written_off_A", "Xóa nợ A tích lũy", "#5ac7c4"),
                              ("cumulative_written_off_B", "Xóa nợ B tích lũy", "#a995ee")):
        fig.add_trace(go.Scatter(x=[r["block_index"] for r in part], y=[r[key] for r in part], mode="lines+markers",
                                 name=label, line=dict(color=color, width=2), hovertemplate="Block %{x}<br>%{y:.3f} USD<extra>" + label + "</extra>"))
    return finish(fig, "Phiên phản thực · Nợ đã xóa trong đường đi", x="Block", y="USD nghiên cứu")
