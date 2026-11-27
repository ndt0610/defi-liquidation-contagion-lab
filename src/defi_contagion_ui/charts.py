"""Plotly-only charts with a shared Vietnamese visual system."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from .labels_vi import BAD, GOOD, PALETTE, field, mode

INK = "#0F172A"
MUTED = "#475569"
GRID = "#E2E8F0"
PANEL = "#FFFFFF"
LEGEND = dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0)


def finish(fig: go.Figure, title: str, y: str = "", x: str = "", height: int = 430) -> go.Figure:
    fig.update_layout(
        title=dict(text=title, font=dict(size=18, color=INK), x=0),
        template="plotly_white", paper_bgcolor=PANEL, plot_bgcolor=PANEL,
        font=dict(family="Segoe UI, Arial, sans-serif", color=INK, size=13),
        legend=LEGEND, margin=dict(l=42, r=28, t=86, b=54),
        height=height, hovermode="closest",
        xaxis=dict(title=x, gridcolor=GRID, zerolinecolor=GRID),
        yaxis=dict(title=y, gridcolor=GRID, zerolinecolor=GRID),
    )
    return fig


def system_map() -> go.Figure:
    # Plotly fallback for export/tests. The live overview uses a richer HTML flow.
    labels = ["1 · Sốc giá ở A", "2 · Đấu gas và bán CPMM", "3 · Oracle trễ λ", "4 · HF của B giảm"]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=[1, 2, 3, 4], y=[0, 0, 0, 0], mode="markers+text", text=labels,
                             textposition="bottom center", marker=dict(size=28, color=list(PALETTE.values())),
                             hovertemplate="%{text}<extra></extra>", showlegend=False))
    for i in range(1, 4):
        fig.add_annotation(x=i + .8, y=0, ax=i + .2, ay=0, xref="x", yref="y", axref="x", ayref="y",
                           showarrow=True, arrowhead=3, arrowcolor=MUTED, arrowsize=1.3, arrowwidth=2)
    finish(fig, "Tầng 1 · Bốn bước lây nhiễm", height=240)
    fig.update_xaxes(visible=False, range=[.5, 4.5])
    fig.update_yaxes(visible=False, range=[-.5, .5])
    return fig


def health_reference(data: pd.DataFrame, protocol: str) -> go.Figure:
    fig = go.Figure()
    fig.add_hrect(y0=0, y1=1, fillcolor="#FEE2E2", opacity=.5, line_width=0, layer="below",
                  annotation_text="Vùng có thể bị thanh lý", annotation_position="bottom left")
    for position, part in data.groupby("Vị thế"):
        asset = str(part["Tài sản"].iloc[0]) if "Tài sản" in part else ""
        label = f"{position} ({asset})" if asset else position
        fig.add_trace(go.Scatter(x=part["Block"], y=part["HF tham chiếu"], mode="lines+markers",
                                 name=label, line=dict(width=2), marker=dict(size=5),
                                 hovertemplate="Block %{x}<br>HF tham chiếu %{y:.3f}<extra>" + label + "</extra>"))
    fig.add_hline(y=1, line_dash="dash", line_color=BAD, annotation_text="Ngưỡng HF = 1",
                  annotation_position="bottom right")
    return finish(fig, f"Tầng 2 · Giao thức {protocol}: sáu vị thế ban đầu", y="HF tham chiếu", x="Block")


def eligibility_map(trace: pd.DataFrame) -> go.Figure:
    if trace.empty:
        return finish(go.Figure(), "Không có vết đủ điều kiện")
    ids = [f"B{i}" for i in range(6)]
    z = [[int(position in str(ids_in_block).split("|")) for ids_in_block in trace["eligible_B_ids"].fillna("")]
         for position in ids]
    fig = go.Figure(go.Heatmap(z=z, x=trace["block_index"], y=ids, colorscale=[[0, "#F1F5F9"], [1, "#D97706"]],
                               zmin=0, zmax=1, showscale=False,
                               hovertemplate="Block %{x}<br>Vị thế %{y}<br>Đủ điều kiện thanh lý: %{z}<extra></extra>"))
    return finish(fig, "Dấu vết khóa · B đủ điều kiện thanh lý theo block", x="Block", y="Vị thế B", height=320)


def dev_pareto(data: pd.DataFrame) -> go.Figure:
    ordered = data.sort_values(["J", "candidate_id"], ascending=[True, True])
    fig = go.Figure()
    for mechanism, part in ordered.groupby("mechanism", sort=False):
        selected = part["selected_for_mechanism"].astype(bool)
        fig.add_trace(go.Bar(x=part["J"], y=part["candidate_id"], orientation="h", name=mode(mechanism),
                             marker=dict(color=PALETTE[mechanism], line=dict(color=INK, width=[2 if x else 0 for x in selected])),
                             text=[f"{value:.4f}" for value in part["J"]], textposition="outside", cliponaxis=False,
                             customdata=[[row.mean_s, "Có" if row.is_pareto else "Không", "Đã chọn" if row.selected_for_mechanism else "Khác"]
                                         for row in part.itertuples()],
                             hovertemplate="Cấu hình %{y}<br>Điểm Dev %{x:.6f}<br>Sai khác B / 6: %{customdata[0]:.4f}<br>Biên Pareto: %{customdata[1]}<br>%{customdata[2]}<extra></extra>"))
    finish(fig, "Dev · Xếp hạng đủ 11 cấu hình theo điểm chọn", x="Điểm Dev J (thấp hơn là tốt hơn)", y="Cấu hình", height=560)
    fig.update_yaxes(categoryorder="array", categoryarray=list(reversed(ordered["candidate_id"].tolist())))
    fig.update_xaxes(range=[0, float(ordered["J"].max()) * 1.22])
    return fig


def heldout_tradeoff(data: pd.DataFrame) -> go.Figure:
    endpoints = ["net_bad_debt_ratio", "causal_b_spillover_count", "peak_endogenous_drawdown", "proposer_tip_plus_burned_usd"]
    fig = make_subplots(rows=2, cols=2, subplot_titles=[field(e) for e in endpoints],
                        vertical_spacing=.22, horizontal_spacing=.13)
    for index, endpoint in enumerate(endpoints):
        row, col = divmod(index, 2)
        row += 1
        col += 1
        part = data[data["endpoint"] == endpoint]
        for item in part.itertuples():
            positive = item.mean_diff > 0
            color = BAD if positive else GOOD
            label = "Xấu hơn M0" if positive else "Tốt hơn M0"
            shown = f"{item.mean_diff:+.4f} ★"
            fig.add_trace(go.Bar(x=[item.mechanism], y=[item.mean_diff], marker_color=color,
                                 name=label, legendgroup=label,
                                 showlegend=(index == 0 and item.mechanism == "M1") or (index == 1 and item.mechanism == "M1"),
                                 text=[shown], textposition="outside", cliponaxis=False,
                                 error_y=dict(type="data", symmetric=False,
                                              array=[item.bootstrap_ci_high - item.mean_diff],
                                              arrayminus=[item.mean_diff - item.bootstrap_ci_low]),
                                 customdata=[[item.holm_adjusted_p, item.bootstrap_ci_low, item.bootstrap_ci_high]],
                                 hovertemplate="%{x}<br>Chênh lệch %{y:+.6f}<br>CI 95% [%{customdata[1]:.6f}, %{customdata[2]:.6f}]<br>p Holm %{customdata[0]:.6f}<extra></extra>"),
                          row=row, col=col)
        fig.add_hline(y=0, line_color=MUTED, line_width=1, row=row, col=col)
    finish(fig, "Held-out · Một trục xấu đi, ba trục cải thiện", height=730)
    fig.update_layout(barmode="group", margin=dict(l=50, r=28, t=105, b=55))
    for annotation in fig.layout.annotations:
        annotation.font = dict(size=14, color=INK)
    fig.update_xaxes(gridcolor=GRID)
    fig.update_yaxes(gridcolor=GRID, zerolinecolor=GRID)
    return fig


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
    for col, label, color in (("mean_gross_bad_debt_ratio", "Nợ xấu gộp", "#0F766E"),
                              ("mean_net_bad_debt_ratio", "Nợ xấu ròng", "#84CCCA")):
        fig.add_trace(go.Bar(x=part["mechanism"], y=part[col], name=label,
                             marker_color=color,
                             text=["0" if float(v) == 0 else f"{v:.5f}" for v in part[col]],
                             textposition="outside", cliponaxis=False,
                             hovertemplate=label + ": %{y:.6f}<extra></extra>"))
    fig.update_layout(barmode="group")
    return finish(fig, f"{family} · Nợ xấu gộp và ròng", y="Tỷ lệ trên nợ ban đầu")


def family_flows(data: pd.DataFrame, family: str) -> go.Figure:
    part = data[data["family"] == family]
    fig = go.Figure()
    for col, label, color in (("mean_base_fee_burned_usd", "Phí cơ sở bị đốt", "#0D9488"),
                              ("mean_priority_tip_usd", "Tip cho proposer", "#D97706"),
                              ("mean_protocol_rebate_A", "Quỹ A", "#4F46E5"),
                              ("mean_protocol_rebate_B", "Quỹ B", "#94A3B8")):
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
    for column, label, color in (("external_eth", "ETH ngoại sinh", "#D97706"),
                                  ("pre_liq_spot_eth", "Spot ETH trước thanh lý", "#0D9488"),
                                  ("end_spot_eth", "Spot ETH cuối block", "#4F46E5")):
        fig.add_trace(go.Scatter(x=part["block_index"], y=part[column], mode="lines", name=label,
                                 line=dict(color=color, width=2), hovertemplate="Block %{x}<br>Giá %{y:.3f}<extra>" + label + "</extra>"))
    return finish(fig, f"{period} · Quỹ đạo giá từ 120 block đã khóa", x="Block trong lát cắt", y="Giá ETH quy đổi")


def historical_fee(trace: pd.DataFrame, period: str, mechanism: str) -> go.Figure:
    part = trace[(trace["family"] == period) & (trace["mechanism"] == mechanism) & (trace["path"] == "treatment")]
    fig = go.Figure()
    for column, label, color in (("base_fee_observed_wei", "Phí cơ sở quan sát", "#475569"),
                                  ("base_fee_simulated_wei", "Phí cơ sở mô phỏng", "#D97706")):
        fig.add_trace(go.Scatter(x=part["block_index"], y=part[column] / 1e9, mode="lines", name=label,
                                 line=dict(color=color, width=2),
                                 hovertemplate="Block %{x}<br>%{y:.2f} gwei<extra>" + label + "</extra>"))
    return finish(fig, f"{period} · Phí cơ sở theo block", x="Block trong lát cắt", y="Gwei")


def gas_receipts(data: pd.DataFrame, summary: dict) -> go.Figure:
    allowed = ["success_cold", "success_warm", "success_writeoff", "revert_slippage"]
    part = data[(data["payer"] == "liquidator") & (data["action"].isin(allowed))]
    fig = go.Figure()
    for mechanism, group in part.groupby("mode", sort=False):
        fig.add_trace(go.Bar(x=[field(a) for a in group["action"]], y=group["gas_used"], name=mode(mechanism),
                             marker_color=PALETTE[mechanism], customdata=group[["overhead_percent_vs_m0"]].to_numpy(),
                             text=[f"{int(v / 1000)}k" for v in group["gas_used"]], textposition="outside", cliponaxis=False,
                             hovertemplate="%{x}<br>Receipt %{y:,.0f} gas<br>So với M0: %{customdata[0]}%<extra></extra>"))
    fig.add_hline(y=summary["gate2_assumptions"]["success_gas"], line_dash="dash", line_color="#D97706",
                  annotation_text="Giả định thành công Gate 2")
    fig.add_hline(y=summary["gate2_assumptions"]["revert_gas"], line_dash="dot", line_color="#4F46E5",
                  annotation_text="Giả định hoàn tác Gate 2")
    fig.update_layout(barmode="group")
    finish(fig, "Gas đã mine · Chi phí của tác nhân thanh lý", y="Gas dùng theo receipt", height=510)
    fig.update_yaxes(range=[0, float(part["gas_used"].max()) * 1.25])
    return fig


def gas_payers(summary: dict) -> go.Figure:
    data = summary["lifecycle_gas_by_mode_phase_payer"]
    labels = ["M0", "M1", "M2", "M3"]
    fig = make_subplots(rows=1, cols=2, subplot_titles=["Quản trị · khởi tạo", "Tác nhân thanh lý · vận hành"])
    for col, payer in enumerate(("protocol_admin", "liquidator"), 1):
        values = [data[f"{m}|success_pair|{payer}"] for m in labels]
        fig.add_trace(go.Bar(x=labels, y=values, name=field(payer), marker_color=[PALETTE[m] for m in labels],
                             text=[f"{v:,}".replace(",", ".") for v in values], textposition="outside",
                             hovertemplate="%{x}<br>%{y:,.0f} gas<extra>" + field(payer) + "</extra>"), row=1, col=col)
        fig.update_yaxes(range=[0, max(values) * 1.23], row=1, col=col)
    finish(fig, "Fixture cặp giao dịch · Ai trả gas?", height=440)
    fig.update_yaxes(gridcolor=GRID)
    return fig


def gas_payer(summary: dict, payer: str) -> go.Figure:
    if payer not in ("protocol_admin", "liquidator"):
        raise ValueError("Người trả gas ngoài phạm vi fixture")
    source = summary["lifecycle_gas_by_mode_phase_payer"]
    modes = ("M0", "M1", "M2", "M3")
    values = [source[f"{mechanism}|success_pair|{payer}"] for mechanism in modes]
    fig = go.Figure(go.Bar(x=modes, y=values, marker_color=[PALETTE[m] for m in modes],
                           text=[f"{v:,}".replace(",", ".") for v in values],
                           textposition="outside", cliponaxis=False,
                           hovertemplate="%{x}<br>%{y:,.0f} gas<extra></extra>"))
    label = "Quản trị · triển khai và khởi tạo" if payer == "protocol_admin" else "Tác nhân thanh lý · vận hành cặp lệnh"
    finish(fig, label, y="Tổng gas fixture", height=410)
    fig.update_yaxes(range=[0, max(values) * 1.23])
    return fig


def demo_prices(traces: list[dict]) -> go.Figure:
    part = [r for r in traces if r["path"] == "treatment"]
    fig = go.Figure()
    for key, label, color in (("external_eth", "ETH ngoại sinh", "#D97706"),
                              ("pre_liq_spot_eth", "Spot trước thanh lý", "#0D9488"),
                              ("end_spot_eth", "Spot cuối block", "#4F46E5")):
        fig.add_trace(go.Scatter(x=[r["block_index"] for r in part], y=[r[key] for r in part], mode="lines+markers",
                                 name=label, line=dict(color=color, width=2), hovertemplate="Block %{x}<br>Giá %{y:.3f}<extra>" + label + "</extra>"))
    return finish(fig, "Phiên phản thực · Diễn biến giá ETH", x="Block", y="Giá ETH nghiên cứu")


def demo_debt(traces: list[dict]) -> go.Figure:
    part = [r for r in traces if r["path"] == "treatment"]
    fig = go.Figure()
    for key, label, color in (("cumulative_written_off_A", "Xóa nợ A tích lũy", "#0D9488"),
                              ("cumulative_written_off_B", "Xóa nợ B tích lũy", "#4F46E5")):
        fig.add_trace(go.Scatter(x=[r["block_index"] for r in part], y=[r[key] for r in part], mode="lines+markers",
                                 name=label, line=dict(color=color, width=2), hovertemplate="Block %{x}<br>%{y:.3f} USD<extra>" + label + "</extra>"))
    return finish(fig, "Phiên phản thực · Nợ đã xóa trong đường đi", x="Block", y="USD nghiên cứu")
