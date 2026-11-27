"""Plotly-only charts with a shared Vietnamese visual system."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from .labels_vi import BAD, GOOD, PALETTE, field, mode

INK = "#F1F5F9"
MUTED = "#94A3B8"
GRID = "rgba(148,163,184,0.08)"
PANEL = "#111622"
MONO = "JetBrains Mono, Consolas, monospace"
LEGEND = dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0)


def finish(fig: go.Figure, title: str, y: str = "", x: str = "", height: int = 430) -> go.Figure:
    fig.update_layout(
        title=dict(text=title, font=dict(size=17, color=INK, family="Inter, Segoe UI, sans-serif"), x=0),
        template="plotly_dark", paper_bgcolor=PANEL, plot_bgcolor=PANEL,
        font=dict(family=MONO, color=INK, size=12),
        legend=LEGEND, margin=dict(l=50, r=32, t=86, b=54),
        height=height, hovermode="closest",
        hoverlabel=dict(bgcolor="#1E293B", bordercolor="#38667A", font=dict(family=MONO, color=INK)),
        xaxis=dict(title=x, gridcolor=GRID, zerolinecolor=GRID, linecolor="#304154", tickfont=dict(family=MONO)),
        yaxis=dict(title=y, gridcolor=GRID, zerolinecolor=GRID, linecolor="#304154", tickfont=dict(family=MONO)),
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
    fig.add_hrect(y0=0, y1=1, fillcolor="rgba(244,63,94,0.10)", line_width=0, layer="below",
                  annotation_text="Vùng có thể bị thanh lý", annotation_position="bottom left")
    for position, part in data.groupby("Vị thế"):
        asset = str(part["Tài sản"].iloc[0]) if "Tài sản" in part else ""
        label = f"{position} · {asset}" if asset else position
        fig.add_trace(go.Scatter(x=part["Block"], y=part["HF tham chiếu"], mode="lines+markers",
                                 name=label, line=dict(width=2), marker=dict(size=5),
                                 hovertemplate="Block %{x}<br>HF tham chiếu %{y:.3f}<extra>" + label + "</extra>"))
    fig.add_hline(y=1, line_dash="dash", line_color="#F59E0B", annotation_text="Ngưỡng HF = 1",
                  annotation_position="bottom right")
    finish(fig, f"Tầng 2 · Giao thức {protocol}: sáu vị thế ban đầu", y="HF tham chiếu", x="Block")
    fig.update_layout(hovermode="x unified", spikedistance=-1)
    fig.update_xaxes(showspikes=True, spikemode="across", spikecolor="rgba(34,211,238,.35)", spikethickness=1)
    return fig


def eligibility_map(trace: pd.DataFrame) -> go.Figure:
    if trace.empty:
        return finish(go.Figure(), "Không có vết đủ điều kiện")
    ids = [f"B{i}" for i in range(6)]
    z = [[int(position in str(ids_in_block).split("|")) for ids_in_block in trace["eligible_B_ids"].fillna("")]
         for position in ids]
    fig = go.Figure(go.Heatmap(z=z, x=trace["block_index"], y=ids, colorscale=[[0, "#1E293B"], [1, "#F59E0B"]],
                               zmin=0, zmax=1, showscale=False,
                               hovertemplate="Block %{x}<br>Vị thế %{y}<br>Đủ điều kiện thanh lý: %{z}<extra></extra>"))
    return finish(fig, "Dấu vết khóa · B đủ điều kiện thanh lý theo block", x="Block", y="Vị thế B", height=320)


def dev_pareto(data: pd.DataFrame) -> go.Figure:
    ordered = data.sort_values(["J", "candidate_id"], ascending=[True, True]).reset_index(drop=True)
    fig = go.Figure()
    for row in ordered.itertuples():
        color = PALETTE[row.mechanism]
        selected = bool(row.selected_for_mechanism)
        fig.add_trace(go.Scatter(x=[0, row.J], y=[row.candidate_id, row.candidate_id], mode="lines+markers",
                                 line=dict(color=color, width=2 if selected else 1),
                                 marker=dict(color=color, size=[0, 15 if selected else 10],
                                             line=dict(color=INK if selected else color, width=2 if selected else 0)),
                                 name=mode(row.mechanism), showlegend=False,
                                 customdata=[[row.mean_s, selected, bool(row.is_pareto)]] * 2,
                                 hovertemplate="Cấu hình %{y}<br>Điểm Dev J %{x:.6f}<br>Sai khác B / 6: %{customdata[0]:.4f}<br>Đã khóa: %{customdata[1]}<br>Pareto Dev: %{customdata[2]}<extra></extra>"))
        fig.add_annotation(x=row.J + .008, y=row.candidate_id, text=f"{row.J:.4f}", showarrow=False,
                           xanchor="left", font=dict(family=MONO, size=11, color=color))
    finish(fig, "Dev · Ranked lollipop / 11 cấu hình", x="Điểm Dev J (thấp hơn là tốt hơn)", y="Cấu hình", height=560)
    fig.update_yaxes(categoryorder="array", categoryarray=list(reversed(ordered["candidate_id"].tolist())), showgrid=False)
    fig.update_xaxes(range=[0, float(ordered["J"].max()) * 1.28], zeroline=False)
    fig.add_annotation(x=.180556, y="M1_1", text="M1_1 · Pareto Dev", showarrow=True, arrowhead=2,
                       ax=90, ay=-30, font=dict(color=PALETTE["M1"], size=11))
    return fig


def heldout_tradeoff(data: pd.DataFrame) -> go.Figure:
    endpoints = ["net_bad_debt_ratio", "causal_b_spillover_count", "peak_endogenous_drawdown", "proposer_tip_plus_burned_usd"]
    fig = make_subplots(rows=2, cols=2, subplot_titles=[field(e) for e in endpoints],
                        vertical_spacing=.23, horizontal_spacing=.13)
    for index, endpoint in enumerate(endpoints):
        row, col = divmod(index, 2)
        row += 1
        col += 1
        part = data[data["endpoint"] == endpoint]
        lower = min(0.0, float(part["bootstrap_ci_low"].min()))
        upper = max(0.0, float(part["bootstrap_ci_high"].max()))
        span = max(upper - lower, 1e-6)
        label_x = upper + .07 * span
        for item in part.itertuples():
            positive = item.mean_diff > 0
            color = BAD if positive else GOOD
            label = "Xấu hơn M0" if positive else "Tốt hơn M0"
            fig.add_trace(go.Scatter(x=[item.mean_diff], y=[item.mechanism], mode="markers",
                                 marker=dict(color=color, size=11, line=dict(color=PANEL, width=1)),
                                 name=label, legendgroup=label,
                                 showlegend=(index == 0 and item.mechanism == "M1") or (index == 1 and item.mechanism == "M1"),
                                 error_x=dict(type="data", symmetric=False, color=color, thickness=2, width=7,
                                              array=[item.bootstrap_ci_high - item.mean_diff],
                                              arrayminus=[item.mean_diff - item.bootstrap_ci_low]),
                                 customdata=[[item.holm_adjusted_p, item.bootstrap_ci_low, item.bootstrap_ci_high]],
                                 hovertemplate="%{y}<br>Chênh lệch %{x:+.6f}<br>CI 95% [%{customdata[1]:.6f}, %{customdata[2]:.6f}]<br>p Holm %{customdata[0]:.6f}<extra></extra>"),
                          row=row, col=col)
            fig.add_annotation(x=label_x, y=item.mechanism, row=row, col=col, xanchor="left", showarrow=False,
                               text=f"{item.mean_diff:+.4f}<br>p={item.holm_adjusted_p:.4f}",
                               align="left", font=dict(family=MONO, size=10, color=color))
        fig.add_vline(x=0, line_color=MUTED, line_width=1, line_dash="dash", row=row, col=col)
        fig.update_xaxes(range=[lower - .13 * span, upper + .62 * span], row=row, col=col)
    finish(fig, "Held-out · Forest plot / bốn trục đánh đổi", height=730)
    fig.update_layout(margin=dict(l=60, r=60, t=105, b=55))
    for annotation in fig.layout.annotations:
        annotation.font = dict(size=14, color=INK)
    fig.update_xaxes(gridcolor=GRID, zerolinecolor=GRID)
    fig.update_yaxes(gridcolor=GRID, zerolinecolor=GRID, showgrid=False, categoryorder="array", categoryarray=["M3", "M2", "M1"])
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
    for col, label, color in (("mean_gross_bad_debt_ratio", "Nợ xấu gộp", "#22D3EE"),
                              ("mean_net_bad_debt_ratio", "Nợ xấu ròng", "#0E7490")):
        fig.add_trace(go.Bar(x=part["mechanism"], y=part[col], name=label,
                             marker_color=color,
                             text=["0" if float(v) == 0 else f"{v:.5f}" for v in part[col]],
                             textposition="outside", cliponaxis=False,
                             hovertemplate=label + ": %{y:.6f}<extra></extra>"))
    fig.update_layout(barmode="group", bargap=.35)
    return finish(fig, f"{family} · Nợ xấu gộp và ròng", y="Tỷ lệ trên nợ ban đầu")


def family_flows(data: pd.DataFrame, family: str) -> go.Figure:
    part = data[data["family"] == family]
    fig = go.Figure()
    for col, label, color in (("mean_base_fee_burned_usd", "Phí cơ sở bị đốt", "#22D3EE"),
                              ("mean_priority_tip_usd", "Tip cho proposer", "#F59E0B"),
                              ("mean_protocol_rebate_A", "Quỹ A", "#A78BFA"),
                              ("mean_protocol_rebate_B", "Quỹ B", "#94A3B8")):
        fig.add_trace(go.Bar(x=part["mechanism"], y=part[col], name=label, marker_color=color,
                             hovertemplate=label + ": %{y:.3f} USD<extra></extra>"))
    fig.update_layout(barmode="group", bargap=.35)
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
                                 mode="lines+markers", name=mode(mechanism), line=dict(color=PALETTE[mechanism], width=2),
                                 customdata=subset[["net_bad_debt_ratio"]].to_numpy(),
                                 hovertemplate="Lát cắt %{x}<br>Sai khác B %{y:.3f}<br>Nợ xấu ròng %{customdata[0]:.5f}<extra></extra>"))
    finish(fig, "Độ nhạy · " + field(axis), x=field(axis), y="Sai khác B trung bình")
    fig.update_layout(hovermode="x unified")
    return fig


def historical(trace: pd.DataFrame, period: str, mechanism: str) -> go.Figure:
    part = trace[(trace["family"] == period) & (trace["mechanism"] == mechanism) & (trace["path"] == "treatment")]
    fig = go.Figure()
    for column, label, color in (("external_eth", "ETH ngoại sinh", "#F59E0B"),
                                  ("pre_liq_spot_eth", "Spot ETH trước thanh lý", "#22D3EE"),
                                  ("end_spot_eth", "Spot ETH cuối block", "#A78BFA")):
        fig.add_trace(go.Scatter(x=part["block_index"], y=part[column], mode="lines", name=label,
                                 line=dict(color=color, width=2), hovertemplate="Block %{x}<br>Giá %{y:.3f}<extra>" + label + "</extra>"))
    finish(fig, f"{period} · Quỹ đạo giá từ 120 block đã khóa", x="Block trong lát cắt", y="Giá ETH quy đổi")
    fig.update_layout(hovermode="x unified")
    return fig


def historical_fee(trace: pd.DataFrame, period: str, mechanism: str) -> go.Figure:
    part = trace[(trace["family"] == period) & (trace["mechanism"] == mechanism) & (trace["path"] == "treatment")]
    fig = go.Figure()
    for column, label, color in (("base_fee_observed_wei", "Phí cơ sở quan sát", "#94A3B8"),
                                  ("base_fee_simulated_wei", "Phí cơ sở mô phỏng", "#F59E0B")):
        fig.add_trace(go.Scatter(x=part["block_index"], y=part[column] / 1e9, mode="lines", name=label,
                                 line=dict(color=color, width=2),
                                 hovertemplate="Block %{x}<br>%{y:.2f} gwei<extra>" + label + "</extra>"))
    finish(fig, f"{period} · Phí cơ sở theo block", x="Block trong lát cắt", y="Gwei")
    fig.update_layout(hovermode="x unified")
    return fig


def gas_receipts(data: pd.DataFrame, summary: dict) -> go.Figure:
    allowed = ["success_cold", "success_warm", "success_writeoff", "revert_slippage"]
    part = data[(data["payer"] == "liquidator") & (data["action"].isin(allowed))]
    fig = go.Figure()
    for mechanism, group in part.groupby("mode", sort=False):
        fig.add_trace(go.Bar(x=[field(a) for a in group["action"]], y=group["gas_used"], name=mode(mechanism),
                             marker_color=PALETTE[mechanism], customdata=group[["overhead_percent_vs_m0"]].to_numpy(),
                             text=[f"{int(v / 1000)}k" for v in group["gas_used"]], textposition="outside", cliponaxis=False,
                             hovertemplate="%{x}<br>Receipt %{y:,.0f} gas<br>So với M0: %{customdata[0]}%<extra></extra>"))
    fig.add_hline(y=summary["gate2_assumptions"]["success_gas"], line_dash="dash", line_color="#F59E0B",
                  annotation_text="Giả định thành công Gate 2")
    fig.add_hline(y=summary["gate2_assumptions"]["revert_gas"], line_dash="dash", line_color="#A78BFA",
                  annotation_text="Giả định hoàn tác Gate 2")
    fig.update_layout(barmode="group", bargap=.3)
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
    if payer == "liquidator":
        fig.add_annotation(x="M1", y=values[1], text=f"+{(values[1]/values[0]-1):.1%} so M0",
                           showarrow=True, arrowhead=2, ax=30, ay=-40,
                           font=dict(family=MONO, color=PALETTE["M1"], size=11))
    return fig


def demo_prices(traces: list[dict]) -> go.Figure:
    part = [r for r in traces if r["path"] == "treatment"]
    fig = go.Figure()
    for key, label, color in (("external_eth", "ETH ngoại sinh", "#F59E0B"),
                              ("pre_liq_spot_eth", "Spot trước thanh lý", "#22D3EE"),
                              ("end_spot_eth", "Spot cuối block", "#A78BFA")):
        fig.add_trace(go.Scatter(x=[r["block_index"] for r in part], y=[r[key] for r in part], mode="lines+markers",
                                 name=label, line=dict(color=color, width=2), hovertemplate="Block %{x}<br>Giá %{y:.3f}<extra>" + label + "</extra>"))
    finish(fig, "Phiên phản thực · Diễn biến giá ETH", x="Block", y="Giá ETH nghiên cứu")
    fig.update_layout(hovermode="x unified")
    return fig


def demo_debt(traces: list[dict]) -> go.Figure:
    part = [r for r in traces if r["path"] == "treatment"]
    fig = go.Figure()
    for key, label, color in (("cumulative_written_off_A", "Xóa nợ A tích lũy", "#22D3EE"),
                              ("cumulative_written_off_B", "Xóa nợ B tích lũy", "#A78BFA")):
        fig.add_trace(go.Scatter(x=[r["block_index"] for r in part], y=[r[key] for r in part], mode="lines+markers",
                                 name=label, line=dict(color=color, width=2), hovertemplate="Block %{x}<br>%{y:.3f} USD<extra>" + label + "</extra>"))
    finish(fig, "Phiên phản thực · Nợ đã xóa trong đường đi", x="Block", y="USD nghiên cứu")
    fig.update_layout(hovermode="x unified")
    return fig


def historical_dual(trace: pd.DataFrame, period: str, mechanism: str) -> go.Figure:
    """Shared-block view; observed fee and model fee remain distinct traces."""
    part = trace[(trace["family"] == period) & (trace["mechanism"] == mechanism) & (trace["path"] == "treatment")]
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[.64, .36], vertical_spacing=.12,
                        subplot_titles=["Giá ETH ngoại sinh / spot CPMM", "Base fee theo block (gwei)"])
    fig.add_trace(go.Scatter(x=part.block_index, y=part.external_eth, mode="lines", name="ETH ngoại sinh",
                             line=dict(color=PALETTE["M1"], width=2, shape="hv"),
                             hovertemplate="Block %{x}<br>Giá ngoại sinh %{y:.3f}<extra></extra>"), row=1, col=1)
    fig.add_trace(go.Scatter(x=part.block_index, y=part.pre_liq_spot_eth, mode="lines", name="Spot trước thanh lý",
                             line=dict(color=PALETTE["M2"], width=1.5),
                             hovertemplate="Block %{x}<br>Spot trước %{y:.3f}<extra></extra>"), row=1, col=1)
    fig.add_trace(go.Scatter(x=part.block_index, y=part.end_spot_eth, mode="lines", name="Spot cuối block",
                             line=dict(color=PALETTE["M3"], width=2), fill="tozeroy",
                             fillcolor="rgba(167,139,250,.07)",
                             hovertemplate="Block %{x}<br>Spot cuối %{y:.3f}<extra></extra>"), row=1, col=1)
    fig.add_trace(go.Bar(x=part.block_index, y=part.base_fee_observed_wei / 1e9,
                         name="Base fee quan sát", marker_color="rgba(148,163,184,.55)",
                         hovertemplate="Block %{x}<br>Quan sát %{y:.2f} gwei<extra></extra>"), row=2, col=1)
    fig.add_trace(go.Scatter(x=part.block_index, y=part.base_fee_simulated_wei / 1e9, mode="lines",
                             name="Base fee mô phỏng", line=dict(color=PALETTE["M1"], width=1.7),
                             hovertemplate="Block %{x}<br>Mô phỏng %{y:.2f} gwei<extra></extra>"), row=2, col=1)
    finish(fig, f"{period} · Stress lịch sử / 120 block đã khóa", x="Block trong lát cắt", height=680)
    fig.update_layout(hovermode="x unified", spikedistance=-1)
    fig.update_xaxes(showspikes=True, spikemode="across", spikecolor="rgba(34,211,238,.35)", spikethickness=1,
                     gridcolor=GRID)
    fig.update_yaxes(title="Giá ETH quy đổi", gridcolor=GRID, row=1, col=1)
    fig.update_yaxes(title="Gwei", gridcolor=GRID, row=2, col=1)
    return fig


def demo_dual(traces: list[dict]) -> go.Figure:
    """Current session only; aligned price and write-off paths."""
    part = [r for r in traces if r["path"] == "treatment"]
    x = [r["block_index"] for r in part]
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[.6, .4], vertical_spacing=.12,
                        subplot_titles=["Giá ETH", "Nợ đã xóa tích lũy"])
    for key, label, color in (("external_eth", "ETH ngoại sinh", PALETTE["M1"]),
                              ("pre_liq_spot_eth", "Spot trước thanh lý", PALETTE["M2"]),
                              ("end_spot_eth", "Spot cuối block", PALETTE["M3"])):
        fig.add_trace(go.Scatter(x=x, y=[r[key] for r in part], mode="lines+markers", name=label,
                                 line=dict(color=color, width=2), marker=dict(size=5),
                                 hovertemplate="Block %{x}<br>Giá %{y:.3f}<extra></extra>"), row=1, col=1)
    for key, label, color in (("cumulative_written_off_A", "Xóa nợ A", PALETTE["M2"]),
                              ("cumulative_written_off_B", "Xóa nợ B", PALETTE["M3"])):
        fig.add_trace(go.Scatter(x=x, y=[r[key] for r in part], mode="lines+markers", name=label,
                                 line=dict(color=color, width=2), marker=dict(size=5),
                                 hovertemplate="Block %{x}<br>%{y:.3f} USD<extra></extra>"), row=2, col=1)
    finish(fig, "Phiên phản thực · Giá và nợ đã xóa theo block", x="Block", height=650)
    fig.update_layout(hovermode="x unified", spikedistance=-1)
    fig.update_xaxes(showspikes=True, spikemode="across", spikecolor="rgba(34,211,238,.35)", spikethickness=1)
    fig.update_yaxes(title="Giá ETH nghiên cứu", row=1, col=1)
    fig.update_yaxes(title="USD nghiên cứu", row=2, col=1)
    return fig


def gas_sensitivity(summary: dict, selected_fee: int) -> go.Figure:
    """One-position fee sensitivity using the already published Gate 2 witness constants."""
    fees = list(range(0, 201, 2))
    fig = go.Figure()
    for mechanism in ("M0", "M1", "M2", "M3"):
        receipt = next(r for r in summary["comparable_receipts"] if r["mode"] == mechanism and r["action"] == "success_cold")
        gas = receipt["gas_used"]
        margins = [1.86341959 - .01 - gas * (fee + 10) * 1e-7 for fee in fees]
        at_selected = 1.86341959 - .01 - gas * (selected_fee + 10) * 1e-7
        fig.add_trace(go.Scatter(x=fees, y=margins, mode="lines", name=mode(mechanism),
                                 line=dict(color=PALETTE[mechanism], width=2),
                                 hovertemplate="Base fee %{x} gwei<br>Lãi minh họa %{y:+.3f} USD<extra></extra>"))
        fig.add_trace(go.Scatter(x=[selected_fee], y=[at_selected], mode="markers", showlegend=False,
                                 marker=dict(color=PALETTE[mechanism], size=9, line=dict(color=PANEL, width=1)),
                                 hovertemplate=mode(mechanism) + "<br>Lãi tại mức chọn %{y:+.3f} USD<extra></extra>"))
    fig.add_hline(y=0, line_color=BAD, line_dash="dash", annotation_text="Hòa vốn")
    fig.add_vline(x=selected_fee, line_color=MUTED, line_dash="dot", annotation_text=f"Đang chọn {selected_fee} gwei")
    finish(fig, "Độ nhạy base fee · Lãi lệnh đơn minh họa", x="Base fee (gwei)", y="Lãi minh họa (USD)", height=450)
    fig.update_layout(hovermode="x unified")
    fig.update_xaxes(range=[0, 200])
    return fig
