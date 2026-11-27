"""Gate 5: Vietnamese, offline-first research demo. Run: streamlit run app.py."""

from __future__ import annotations

import json
import html

import pandas as pd
import streamlit as st

from defi_contagion_ui import charts
from defi_contagion_ui.data_loader import claims_table, csv_table, document, json_data, reference_health, verify_snapshot
from defi_contagion_ui.labels_vi import MODES, field, mode
from defi_contagion_ui.markdown_sanitizer import sanitize_markdown
from defi_contagion_ui.whatif import (PRESETS, canonical_signature, default_positions, is_stale,
                                     mini_transaction, positions_with_initial_hf, run_demo)

st.set_page_config(page_title="Lan truyền thanh lý DeFi · Phòng nghiên cứu", page_icon="◈", layout="wide",
                   initial_sidebar_state="expanded")

st.markdown("""
<style>
:root { color-scheme: light; }
html, body, [data-testid="stAppViewContainer"] { background: #F8FAFC; color: #0F172A; }
[data-testid="stSidebar"] { background: #FFFFFF; border-right: 1px solid #E2E8F0; }
html, body, .stApp, button, input, textarea { font-family: 'Segoe UI', Arial, sans-serif; }
.block-container { max-width: 1760px; padding: 1.5rem 2.25rem 4rem; }
h1 { letter-spacing: -.035em; font-weight: 800; color: #0F172A; }
h2, h3 { letter-spacing: -.02em; color: #0F172A; }
p, .stCaption { color: #475569; font-size: .94rem; line-height: 1.55; }
[data-testid="stDeployButton"], [data-testid="stToolbar"], #MainMenu, footer { display: none !important; }
[data-testid="stTabs"] button[role="tab"] { font-weight: 650; color: #475569; }
[data-testid="stTabs"] button[aria-selected="true"] { color: #0F766E; border-bottom-color: #0F766E; }
div.stButton > button, div.stDownloadButton > button { border-radius: 10px; border: 1px solid #CBD5E1; font-weight: 600; }
div.stButton > button p, div.stDownloadButton > button p { color: inherit !important; }
div.stButton > button:hover, div.stDownloadButton > button:hover { border-color: #0F766E; color: #0F766E; }
div.stButton > button[kind="primary"], div.stButton > button[data-testid="stBaseButton-primary"] { background:#0F766E; border-color:#0F766E; color:#FFFFFF; }
div.stButton > button[kind="primary"]:hover, div.stButton > button[data-testid="stBaseButton-primary"]:hover { background:#0B5E58; border-color:#0B5E58; color:#FFFFFF; }
.badge { display:inline-block; padding: 6px 11px; border-radius: 999px; font-size: .78rem; font-weight: 800; letter-spacing: .025em; margin: .2rem 0 .65rem; border: 1px solid; }
.locked { color:#0F766E; background:#ECFDF5; border-color:#99F6E4; }
.demo { color:#9A3412; background:#FFF7ED; border-color:#FED7AA; }
.evm { color:#7C2D12; background:#FFF7ED; border-color:#FED7AA; }
.document { color:#3730A3; background:#EEF2FF; border-color:#C7D2FE; }
.hero { border:1px solid #E2E8F0; border-radius: 16px; background:#FFFFFF; padding: 21px 27px; margin-bottom:18px; box-shadow:0 1px 3px rgba(15,23,42,.06); }
.hero .eyebrow { color:#0F766E; text-transform:uppercase; letter-spacing:.11em; font-size:.78rem; font-weight:800; }
.hero h1 { margin:.25rem 0 .55rem; font-size:clamp(1.75rem,2.5vw,2.55rem); line-height:1.15; }
.hero p { color:#334155; font-size:1rem; margin:.25rem 0; max-width:105ch; }
.mechanism { background:#FFFFFF; border:1px solid #E2E8F0; border-left:5px solid var(--accent); border-radius:12px; padding:13px 15px; min-height:112px; box-shadow:0 1px 3px rgba(15,23,42,.06); }
.mechanism strong { color:#0F172A; font-size:.94rem; display:block; margin-bottom:6px; }
.mechanism span { color:#475569; font-size:.88rem; line-height:1.42; display:block; }
.conclusion { background:#EFF6FF; border:1px solid #BFDBFE; border-radius:12px; padding:14px 18px; color:#0F172A; font-size:1.05rem; font-weight:750; margin:15px 0; }
.kpi-card { background:#FFFFFF; border:1px solid #E2E8F0; border-radius:12px; padding:14px 16px; box-shadow:0 1px 3px rgba(15,23,42,.06); min-height:164px; overflow:visible; }
.kpi-card .label { color:#475569; font-size:.875rem; font-weight:700; }
.kpi-card .number { color:#0F172A; font-size:clamp(1.3rem,1.7vw,1.9rem); font-weight:800; line-height:1.25; margin:7px 0; overflow-wrap:anywhere; }
.kpi-card .note { color:#475569; font-size:.875rem; line-height:1.42; }
.kpi-card .pair { display:flex; gap:12px; flex-wrap:wrap; }
.kpi-card .pair b { white-space:nowrap; font-size:1.12rem; }
.panel { background:#FFFFFF; border:1px solid #E2E8F0; border-radius:12px; padding:16px 18px; box-shadow:0 1px 3px rgba(15,23,42,.06); }
.verdict { border-radius:12px; padding:13px 16px; font-weight:800; font-size:1.15rem; margin:7px 0 15px; }
.verdict.good { background:#ECFDF5; border:1px solid #6EE7B7; color:#047857; }
.verdict.bad { background:#FEF2F2; border:1px solid #FCA5A5; color:#B91C1C; }
.flow { display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:21px; margin:12px 0 8px; }
.flow-step { position:relative; border:1px solid #E2E8F0; background:#FFFFFF; border-top:4px solid var(--accent); border-radius:12px; padding:13px 15px; min-height:154px; box-shadow:0 1px 3px rgba(15,23,42,.06); }
.flow-step:not(:last-child)::after { content:'➜'; position:absolute; right:-23px; top:43%; color:#0F766E; font-size:22px; font-weight:900; }
.flow-step .step { color:#334155; font-weight:800; font-size:.875rem; text-transform:uppercase; }
.flow-step strong { display:block; color:#0F172A; font-size:1rem; margin:6px 0; line-height:1.3; }
.flow-step p { margin:0; font-size:.875rem; }
.doc-card { border:1px solid #E2E8F0; border-radius:12px; padding:14px 16px; background:#FFFFFF; box-shadow:0 1px 3px rgba(15,23,42,.06); margin-bottom:12px; }
.doc-card .claim-id { color:#0F766E; font-weight:800; font-size:.82rem; letter-spacing:.05em; }
.doc-card p { color:#334155; font-size:.9rem; margin:.4rem 0; overflow-wrap:anywhere; }
.doc-card strong { color:#0F172A; }
code, .stMarkdown code { background:#F1F5F9 !important; color:#1E293B !important; border-radius:4px; padding:1px 4px; }
.sidebar-list { margin:0; padding-left:1.1rem; color:#334155; line-height:1.7; font-size:.91rem; }
.sidebar-list b { color:#0F172A; }
@media (max-width: 1050px) { .flow { grid-template-columns:repeat(2,minmax(0,1fr)); } .flow-step:nth-child(2)::after { display:none; } }
@media (max-width: 760px) { .block-container { padding:1rem; } .hero { padding:17px; } .flow { grid-template-columns:1fr; } .flow-step::after { display:none; } .kpi-card { min-height:unset; } }
</style>
""", unsafe_allow_html=True)


def badge(text: str, kind: str = "locked") -> None:
    st.markdown(f'<span class="badge {kind}">{text}</span>', unsafe_allow_html=True)


def show(fig) -> None:
    st.plotly_chart(fig, use_container_width=True)


def kpi(label: str, number_html: str, note: str) -> None:
    st.markdown(f'<div class="kpi-card"><div class="label">{html.escape(label)}</div><div class="number">{number_html}</div><div class="note">{html.escape(note)}</div></div>', unsafe_allow_html=True)


def load_preset(parameters: dict) -> None:
    for key, value in parameters.items():
        shown = value * 100 if key in ("drop_eth", "drop_btc") else value / 1_000_000 if key == "congestion" else value
        shown = int(shown) if key in ("drop_eth", "drop_btc") else shown
        st.session_state[f"ui_{key}" if key != "congestion" else "ui_congestion_m"] = shown
    st.session_state.ui_positions = default_positions()
    st.session_state.pop("ui_editor", None)


@st.cache_data(show_spinner=False)
def opening_demo() -> tuple[dict, dict]:
    table = default_positions()
    preset = PRESETS["Sốc thanh khoản và nghẽn mạng"]
    return run_demo(table, preset), run_demo(table, dict(preset, mode="M0"))


dev = csv_table("dev_summary_pareto.csv")
holm = csv_table("heldout_holm_stats.csv")
family = csv_table("heldout_by_family_summary.csv")
gas_csv = csv_table("gas_benchmark.csv")
gas_summary = json_data("gas_benchmark_summary.json")
runtime = json_data("runtime_log.json")

with st.sidebar:
    st.markdown("### ◈ Phòng nghiên cứu")
    badge("NGUYÊN MẪU HỌC THUẬT CỤC BỘ — CHƯA TRIỂN KHAI MAINNET", "evm")
    st.caption("Mô hình hai giao thức giả lập. Mọi kết quả thử trong tab 03 chỉ tồn tại trong phiên.")
    st.markdown("**Bốn quy tắc thanh lý**")
    st.markdown('''<ul class="sidebar-list">
      <li><b>M0</b> · Thưởng cố định</li>
      <li><b>M1</b> · Chặn trần mỗi block</li>
      <li><b>M2</b> · Thưởng theo HF</li>
      <li><b>M3</b> · Trích quỹ dự phòng</li>
    </ul>''', unsafe_allow_html=True)
    st.divider()
    passed, total, errors = verify_snapshot()
    if errors:
        st.error(f"Snapshot khóa: {passed}/{total} hash khớp. Cần kiểm tra {len(errors)} tệp.")
    else:
        st.success(f"Snapshot Gate 1–4: {passed}/{total} hash khớp offline")
    st.caption("Đọc từ tệp cục bộ, không gọi API sống.")

st.markdown("""<div class="hero"><div class="eyebrow">Bài toán trong 15 giây · Nghiên cứu mô hình</div>
<h1>Thanh lý trong DeFi: Khi cơ chế bảo vệ lại kích hoạt lây nhiễm</h1>
<p>Khi giá ETH/WBTC giảm sâu, người thanh lý bán tài sản thế chấp qua bể AMM để trả nợ. Lệnh bán có thể kéo giá bể xuống thêm, truyền qua oracle và khiến khoản vay ở giao thức khác mất an toàn.</p>
<p>Nghiên cứu so sánh ba quy tắc thay thế M1–M3 với M0 để xem liệu giảm lây nhiễm có phải đánh đổi bằng nợ xấu ròng lớn hơn.</p></div>""", unsafe_allow_html=True)

tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "01 · Cơ chế 30 giây", "02 · Kết quả đã khóa", "03 · Phòng phản thực", "04 · Gas EVM local", "05 · Hồ sơ bằng chứng"
])

with tab1:
    badge("BẰNG CHỨNG NGHIÊN CỨU ĐÃ KHÓA (GATE 1–3)")
    st.subheader("Bốn cách ứng xử khi một khoản vay mất an toàn")
    mechanism_cards = [
        ("M0 · Chuẩn", "Thưởng thanh lý cố định 5% ở A, 8% ở B.", "#475569"),
        ("M1 · Chặn trần mỗi block", "Giới hạn lượng thế chấp bán mỗi block để giảm trượt giá.", "#D97706"),
        ("M2 · Thưởng động theo HF", "Thưởng thấp khi mới chạm ngưỡng, tăng khi sức khỏe khoản vay xấu đi.", "#0D9488"),
        ("M3 · Trích quỹ dự phòng", "Trích 40% thặng dư trước gas vào quỹ bù lỗ riêng từng giao thức.", "#4F46E5"),
    ]
    for column, (title, description, color) in zip(st.columns(4), mechanism_cards, strict=True):
        column.markdown(f'<div class="mechanism" style="--accent:{color}"><strong>{title}</strong><span>{description}</span></div>', unsafe_allow_html=True)
    h2m1 = family[(family.family == "H2") & (family.mechanism == "M1")].iloc[0]
    h2m0 = family[(family.family == "H2") & (family.mechanism == "M0")].iloc[0]
    m1cold = next(x for x in gas_summary["comparable_receipts"] if x["mode"] == "M1" and x["action"] == "success_cold")
    st.markdown('<div class="conclusion">Kết luận cốt lõi: Không cơ chế nào thắng toàn diện M0. Cả ba cơ chế thay thế giảm sai khác B, drawdown và phí gas mô hình, nhưng đều tăng nợ xấu ròng trên Held-out.</div>', unsafe_allow_html=True)
    k1, k2, k3, k4 = st.columns(4, gap="small")
    with k1:
        kpi("Kiểm định có khác biệt", f"{int(holm.holm_reject_0_05.sum())} / 12", "p Holm ≤ 0,0455; khác biệt không đồng nghĩa thắng toàn diện.")
    with k2:
        kpi("Nợ xấu ròng H2", f'<div class="pair"><b style="color:#DC2626">M1: {h2m1.mean_net_bad_debt_ratio:.5f}</b><b>M0: {h2m0.mean_net_bad_debt_ratio:.6f}</b></div>',
            "M1 không gửi lệnh ở họ rút thanh khoản và nghẽn gas.")
    with k3:
        kpi("Gas EVM · M1 so M0", f"+{m1cold['overhead_percent_vs_m0']:.2f}%".replace(".", ","),
            "231.273 so với 161.159 gas ở lệnh thành công đầu block.")
    with k4:
        kpi("Lượt giải không thành công", str(runtime["unsolved_count"]), "Bộ giải hữu hạn không thất bại trong artifact Gate 2.")
    st.caption("Số liệu thuộc mô hình và Hardhat local, không phải ước lượng thị trường.")

    badge("DEMO CỤC BỘ — PHẢN THỰC TRONG PHIÊN", "demo")
    st.subheader("Một lệnh thanh lý: khi nào người thực hiện rút lui?")
    st.caption("Phép tính một giao dịch minh họa đường cong CPMM và gas, chưa phải quyết định cân bằng SPE. Giá ETH nghiên cứu 100 USD; phí swap 0,3%; tip 10 gwei.")
    st.session_state.setdefault("mini_bonus", 5.0)
    st.session_state.setdefault("mini_lam", .5)
    st.session_state.setdefault("mini_base", 20)
    mini_left, mini_right = st.columns([1, 1.08], gap="large")
    with mini_left:
        p1, p2 = st.columns(2)
        if p1.button("Thưởng 5% · Có lãi", key="witness_bonus5", use_container_width=True):
            st.session_state["mini_bonus"] = 5.0
        if p2.button("Thưởng 2% · Lỗ, rút lui", key="witness_bonus2", use_container_width=True):
            st.session_state["mini_bonus"] = 2.0
        p3, p4 = st.columns(2)
        if p3.button("Oracle λ = 0 · Tắt truyền dẫn", key="witness_lam0", use_container_width=True):
            st.session_state["mini_lam"] = 0.0
        if p4.button("Oracle λ = 1 · Có truyền dẫn", key="witness_lam1", use_container_width=True):
            st.session_state["mini_lam"] = 1.0
        a, b = st.columns(2)
        bonus = a.slider("Thưởng thanh lý (%)", 0.0, 12.0, step=.5, key="mini_bonus") / 100
        lam = b.slider("Độ trễ oracle λ", 0.0, 1.0, step=.1, key="mini_lam")
        base_fee = st.slider("Phí cơ sở (gwei)", 1, 160, step=1, key="mini_base")
    mini = mini_transaction(bonus, lam, base_fee)
    with mini_right:
        verdict = "LỖ — RÚT LUI, NGUY CƠ NỢ XẤU" if mini["profit"] < 0 else "CÓ LÃI — LỆNH ĐƠN CÓ THỂ THỰC HIỆN"
        st.markdown(f'<div class="verdict {"bad" if mini["profit"] < 0 else "good"}">{verdict}</div>', unsafe_allow_html=True)
        breakdown = pd.DataFrame([
            {"Dòng tiền": "Thu từ bể CPMM", "USD nghiên cứu": mini["quote"]},
            {"Dòng tiền": "Trả nợ", "USD nghiên cứu": -mini["repay"]},
            {"Dòng tiền": "Phí gas", "USD nghiên cứu": -mini["gas"]},
            {"Dòng tiền": "Chi phí hoạt động", "USD nghiên cứu": -.01},
            {"Dòng tiền": "Lãi ròng", "USD nghiên cứu": mini["profit"]},
        ])
        st.dataframe(breakdown.style.format({"USD nghiên cứu": "{:+.3f}"}), hide_index=True, use_container_width=True, height=215)
        st.markdown(f"**HF tham chiếu của B:** {mini['b_hf_before']:.3f} trước bán → **{mini['b_hf_reference']:.3f}** sau bán qua oracle λ = {lam:.1f}.")
        st.caption(f"Ngưỡng phí cơ sở hòa vốn của lệnh đơn: {mini['break_even_base_fee']:.1f} gwei. SPE hai tác nhân có thể cho ngưỡng khác; HF chỉ là minh họa một bước.")

    st.divider()
    st.subheader("Đường lây nhiễm: bốn bước có hướng")
    st.markdown('''<div class="flow" role="img" aria-label="Bốn bước lây nhiễm từ sốc giá ở A tới mất an toàn ở B">
      <div class="flow-step" style="--accent:#475569"><div class="step">Bước 1 · Sốc giá</div><strong>Vị thế A xuống HF &lt; 1</strong><p>ETH/WBTC giảm; một khoản vay ở giao thức A chạm ngưỡng thanh lý.</p></div>
      <div class="flow-step" style="--accent:#D97706"><div class="step">Bước 2 · Cạnh tranh gas</div><strong>L1/L2 đấu PGA và bán CPMM</strong><p>Tài sản thế chấp bị bán qua bể ETH/WBTC để hoàn trả nợ.</p></div>
      <div class="flow-step" style="--accent:#0D9488"><div class="step">Bước 3 · Kênh giá</div><strong>Trượt giá truyền qua oracle λ</strong><p>Giá bể giảm và oracle trễ phản ánh một phần tác động.</p></div>
      <div class="flow-step" style="--accent:#4F46E5"><div class="step">Bước 4 · Lây sang B</div><strong>HF của B có thể xuống dưới 1</strong><p>Vị thế ở giao thức B lệch ngưỡng tại cùng block so với đối chứng.</p></div>
    </div>''', unsafe_allow_html=True)
    st.caption("Đây là luồng nhân quả giả định trong mô hình; chỉ số sai khác B còn có thể bị ảnh hưởng bởi độ trễ oracle khi giá ngoại sinh hồi phục.")
    st.markdown("#### Phóng to một cụm giao thức")
    left, right = st.columns([1, 1])
    protocol = left.selectbox("Phóng to giao thức", ("A", "B"), key="overview_protocol")
    scenario_id = right.selectbox("Kịch bản Held-out", [f"{f}_{i:02d}" for f in ("H1", "H2", "H3") for i in range(8)], key="overview_scenario")
    reference = reference_health(scenario_id, protocol)
    show(charts.health_reference(reference, protocol))
    st.info("Đường HF là **tham chiếu** từ giá ngoại sinh và nợ/thế chấp ban đầu. CSV khóa không lưu HF thực tế sau thanh lý; không thể khôi phục đường HF thực thi từ trace này.")
    if protocol == "B":
        trace = csv_table("heldout_block_traces.csv")
        subset = trace[(trace.scenario_id == scenario_id) & (trace.mechanism == "M0") & (trace.path == "treatment")]
        show(charts.eligibility_map(subset))
        st.caption("Bản đồ trên là dấu vết B đủ điều kiện thanh lý thực sự được lưu; màu sáng nghĩa HF < 1 trước thực thi trong block.")

with tab2:
    badge("BẰNG CHỨNG NGHIÊN CỨU ĐÃ KHÓA (GATE 2)")
    st.subheader("Đường chọn Dev và đánh đổi Held-out")
    st.info("Cả 11 cấu hình đều có nợ xấu ròng Dev = 0. Vì thế điểm chọn J phụ thuộc hoàn toàn vào sai khác B; chỉ M1_1 nằm trên biên Pareto Dev.")
    show(charts.dev_pareto(dev))
    st.caption("Thanh đậm viền là cấu hình được khóa trong từng cơ chế. 11 ứng viên được xếp theo J, không theo diễn giải hậu nghiệm.")
    show(charts.heldout_tradeoff(holm))
    st.caption("Đỏ: xấu hơn M0; xanh: cải thiện. ★: p Holm ≤ 0,05. Mỗi trục dùng đơn vị riêng và khoảng tin cậy bootstrap 95% của **trung bình**.")
    display_holm = pd.DataFrame([
        {"Thước đo": field(row.endpoint), "So sánh": row.comparison,
         "Chênh lệch TB": f"{row.mean_diff:+.6f}",
         "CI 95%": f"[{row.bootstrap_ci_low:.6f}; {row.bootstrap_ci_high:.6f}]",
         "Trung vị": f"{row.median_diff:+.6f}",
         "Thắng / Thua / Hòa": f"{row.win_count} / {row.loss_count} / {row.tie_count}",
         "p thô": f"{row.raw_p:.6f}", "p Holm": f"{row.holm_adjusted_p:.6f}",
         "Hướng tác động": "Xấu hơn M0" if row.mean_diff > 0 else "Tốt hơn M0"}
        for row in holm.itertuples()
    ])
    st.dataframe(display_holm, use_container_width=True, hide_index=True, height=456)
    st.caption("Wilcoxon Pratt hai phía kiểm định vị trí sai khác ghép cặp; bootstrap phân tầng cho khoảng tin cậy của **trung bình**. 24 kịch bản là 24 đơn vị, không phải số block.")
    selected_family = st.radio("Phân rã theo họ Held-out", ("H1", "H2", "H3"), horizontal=True,
                               format_func=lambda value: {"H1": "H1 · Sập – hồi – sập", "H2": "H2 · Rút thanh khoản và nghẽn", "H3": "H3 · Sốc lệch pha"}[value], key="family")
    fc1, fc2 = st.columns(2)
    with fc1:
        show(charts.family_debt(family, selected_family))
    with fc2:
        show(charts.family_flows(family, selected_family))
    diagnostic = family[family.family == selected_family][["mechanism", "mean_participation_rate", "mean_revert_rate", "mean_causal_b_spillover_count", "mean_strict_excess_b_breach_count"]].copy()
    diagnostic.columns = ["Cơ chế", "Tỷ lệ gửi lệnh", "Tỷ lệ giao dịch hoàn tác", "Vị thế B lệch ngưỡng theo block", "Vị thế B phát sinh thuần ngoài đối chứng"]
    st.dataframe(diagnostic, use_container_width=True, hide_index=True)
    st.caption("Quỹ A/B không bù chéo; phí cơ sở bị đốt không chảy về proposer. Chỉ số B theo block có thể gồm chạm ngưỡng sớm hoặc còn dưới ngưỡng sau khi đối chứng hồi phục.")

    axis_labels = {"lambda": "Độ trễ oracle λ", "order_flow": "Thứ tự giao dịch", "gamma_arb": "Mức hồi phục γ", "oracle_gate": "Ngưỡng cập nhật oracle", "horizon": "Tầm nhìn H"}
    selected_axis = st.selectbox("Trục độ nhạy", list(axis_labels), format_func=axis_labels.get, key="sensitivity_axis")
    show(charts.sensitivity(csv_table("sensitivity_runs.csv"), selected_axis))
    st.caption("Đây là lát cắt mô tả, không thuộc 12 kiểm định Holm. Tầm nhìn H dùng 8 block đầu của 3 kịch bản; các trục còn lại dùng 6 kịch bản.")
    h1, h2 = st.columns(2)
    period = h1.selectbox("Cửa sổ stress lịch sử", ("2022-11", "2024-08"), format_func=lambda s: "11/2022" if s == "2022-11" else "08/2024", key="historical_period")
    hist_mode = h2.selectbox("Cơ chế trong cửa sổ", tuple(MODES), format_func=mode, key="historical_mode")
    history_trace = csv_table("historical_block_traces.csv")
    price_panel, fee_panel = st.columns(2)
    with price_panel:
        show(charts.historical(history_trace, period, hist_mode))
    with fee_panel:
        show(charts.historical_fee(history_trace, period, hist_mode))
    hist = csv_table("historical_stress_runs.csv")
    chosen_hist = hist[(hist.family == period)][["mechanism", "mean_base_fee_observed_gwei", "mean_base_fee_simulated_gwei", "mean_abs_base_fee_gap_gwei", "participation_rate", "causal_b_spillover_count"]].copy()
    chosen_hist.columns = ["Cơ chế", "Phí cơ sở quan sát (gwei)", "Phí cơ sở mô phỏng (gwei)", "Sai lệch tuyệt đối (gwei)", "Tỷ lệ gửi lệnh", "Sai khác B theo block"]
    st.dataframe(chosen_hist, use_container_width=True, hide_index=True)
    st.warning("08/2024: cả bốn cơ chế có 0% lệnh thanh lý được gửi nhưng chỉ số B vẫn bằng 1. Nhịp hồi giá ngoại sinh kết hợp oracle trễ một block tạo sai khác với đối chứng λ = 0; không quy sai khác này cho bán tháo.")

with tab3:
    badge("DEMO CỤC BỘ — PHẢN THỰC TRONG PHIÊN (KHÔNG PHẢI BẰNG CHỨNG KHÓA)", "demo")
    st.subheader("Chỉnh bên trái, đọc phán quyết ngay bên phải")
    st.caption("Bảng và tham số nằm ngoài form để nhận thay đổi tức thì. Bản demo chỉ tính lại khi bấm Chạy; artifact nghiên cứu không bị ghi đè.")
    if "ui_positions" not in st.session_state:
        st.session_state.ui_positions = default_positions()
    if "ui_params_initialized" not in st.session_state:
        load_preset(PRESETS["Sốc thanh khoản và nghẽn mạng"])
        st.session_state.ui_params_initialized = True
    input_col, result_col = st.columns([1, 1.15], gap="large")
    with input_col:
        st.markdown("#### Đầu vào kịch bản")
        preset_descriptions = [
            "Bể mỏng và nghẽn gas: kiểm tra nguy cơ M1 ngừng tham gia.",
            "So λ = 1 với đối chứng λ = 0: xem B lệch ngưỡng theo block.",
            "Phí cơ sở 80 gwei: biên lợi nhuận thanh lý bị ép xuống.",
        ]
        for index, ((preset_name, preset_params), description) in enumerate(zip(PRESETS.items(), preset_descriptions, strict=True)):
            if st.button(preset_name, use_container_width=True, key=f"preset_{index}"):
                load_preset(preset_params)
                st.session_state.pop("ui_show_comparison", None)
            st.caption(description)
        st.markdown("**Bảng vị thế có thể sửa** · HF ban đầu tính lại từ thế chấp và nợ, không lấy từ trace sau thanh lý.")
        shown = positions_with_initial_hf(st.session_state.ui_positions)
        edited_with_hf = st.data_editor(shown, num_rows="dynamic", use_container_width=True, hide_index=True,
                                        key="ui_editor", disabled=["HF ban đầu"], column_config={
                                            "Giao thức": st.column_config.SelectboxColumn("Giao thức", options=["A", "B"], required=True),
                                            "Tài sản": st.column_config.SelectboxColumn("Tài sản", options=["ETH", "WBTC"], required=True),
                                            "Thế chấp (đơn vị)": st.column_config.NumberColumn("Thế chấp (đơn vị)", min_value=.0001),
                                            "Nợ (USD nghiên cứu)": st.column_config.NumberColumn("Nợ (USD nghiên cứu)", min_value=.0001),
                                            "HF ban đầu": st.column_config.NumberColumn("HF ban đầu", format="%.3f", help="Dưới 1: đủ điều kiện thanh lý tại giá khởi tạo."),
                                        })
        edited = edited_with_hf.drop(columns=["HF ban đầu"])
        st.session_state.ui_positions = edited
        current_health = positions_with_initial_hf(edited)
        unsafe = current_health.loc[current_health["HF ban đầu"] < 1, "Mã vị thế"].astype(str).tolist()
        st.caption("HF < 1 ban đầu: " + (", ".join(unsafe) if unsafe else "không có vị thế nào"))
        s1, s2 = st.columns(2)
        selected_mode = s1.selectbox("Cơ chế", tuple(MODES), format_func=mode, key="ui_mode")
        lam = s2.slider("Độ trễ oracle λ", 0.0, 1.0, step=.1, key="ui_lam")
        s3, s4 = st.columns(2)
        gamma = s3.slider("Hồi phục γ", 0.0, 1.0, step=.1, key="ui_gamma")
        liquidity = s4.slider("Hệ số sâu bể", .2, 2.0, step=.05, key="ui_liquidity")
        s5, s6 = st.columns(2)
        fee = s5.slider("Phí cơ sở (gwei)", 1, 160, step=1, key="ui_base_fee")
        blocks = s6.slider("Số block", 4, 12, step=1, key="ui_blocks")
        s7, s8 = st.columns(2)
        drop_eth = s7.slider("ETH giảm (%)", 0, 35, step=1, key="ui_drop_eth")
        drop_btc = s8.slider("WBTC giảm (%)", 0, 35, step=1, key="ui_drop_btc")
        congestion = st.slider("Gas nền mỗi block (triệu)", 10.0, 29.0, step=.5, key="ui_congestion_m")
    params = dict(mode=selected_mode, lam=lam, gamma=gamma, liquidity=liquidity,
                  base_fee=fee, drop_eth=drop_eth / 100, drop_btc=drop_btc / 100,
                  blocks=blocks, congestion=int(congestion * 1_000_000))
    current_signature = canonical_signature(edited, params)
    if "ui_last_signature" not in st.session_state:
        st.session_state.ui_last_signature = current_signature
        st.session_state.ui_last_result, st.session_state.ui_baseline = opening_demo()
    if "ui_baseline" not in st.session_state:
        st.session_state.ui_last_signature = ""
        st.session_state.ui_baseline = opening_demo()[1]
    stale = is_stale(current_signature, st.session_state.ui_last_signature)
    with result_col:
        st.markdown("#### Điều khiển và kết quả")
        if st.button("Chạy mô phỏng phản thực", type="primary", key="ui_run", use_container_width=True):
            try:
                with st.spinner("Đang giải trò chơi cục bộ và đường M0 cùng đầu vào…"):
                    new_result = run_demo(edited, params)
                    new_baseline = run_demo(edited, dict(params, mode="M0")) if selected_mode != "M0" else new_result
                st.session_state.ui_last_result = new_result
                st.session_state.ui_baseline = new_baseline
                st.session_state.ui_last_signature = current_signature
                st.session_state.pop("ui_show_comparison", None)
                st.rerun()
            except (ValueError, RuntimeError) as exc:
                st.error(f"Không thể chạy phiên: {exc}")
        if stale:
            st.warning("DỮ LIỆU CŨ: đầu vào đã đổi. Chạy lại để mở khóa kết quả, tải xuống và đối chiếu M0.", icon="⚠️")
        else:
            st.success("Đã đồng bộ: kết quả khớp bảng vị thế và toàn bộ tham số hiện tại.")
        result = st.session_state.ui_last_result
        payload = json.dumps(result, ensure_ascii=False, indent=2).encode("utf-8") if not stale else b""
        output_rows = pd.DataFrame(result["traces"]).to_csv(index=False).encode("utf-8") if not stale else b""
        out1, out2, out3 = st.columns(3)
        out1.download_button("Tải JSON", payload, "phien-phan-thuc.json", "application/json", disabled=stale, key="ui_json")
        out2.download_button("Tải CSV", output_rows, "phien-phan-thuc.csv", "text/csv", disabled=stale, key="ui_csv")
        if out3.button("Đối chiếu M0", disabled=stale, key="ui_compare"):
            st.session_state.ui_show_comparison = True
        if not stale:
            metric = result["metrics"]
            base = st.session_state.ui_baseline["metrics"]
            cards = st.columns(2)
            with cards[0]:
                kpi("Nợ xấu ròng · thử / M0", f"{metric['net_bad_debt_ratio']:.5f} / {base['net_bad_debt_ratio']:.5f}", "Giá trị thấp hơn là tốt hơn.")
            with cards[1]:
                kpi("B lệch ngưỡng · thử / M0", f"{metric['causal_b_spillover_count']} / {base['causal_b_spillover_count']}", "Số vị thế B sai khác tại cùng block.")
            cards2 = st.columns(2)
            with cards2[0]:
                kpi("Đỉnh sụt giá · thử / M0", f"{metric['peak_endogenous_drawdown']:.2%} / {base['peak_endogenous_drawdown']:.2%}", "Tác động nội sinh trong block.")
            with cards2[1]:
                kpi("Thời gian chạy phiên", f"{result['elapsed_seconds']:.3f} giây", "H = 2; tối đa 8 vị thế và 12 block.")
            show(charts.demo_prices(result["traces"]))
            show(charts.demo_debt(result["traces"]))
            st.caption("Đường nợ là nợ đã xóa tích lũy; tỷ lệ nợ xấu ròng đánh giá cuối kỳ bằng thanh lý cưỡng bức giả định.")
            if st.session_state.get("ui_show_comparison"):
                compare = pd.DataFrame([{"Thước đo": field(k), "Phiên đang chọn": metric[k], "M0 cùng đầu vào": base[k]}
                                        for k in ("net_bad_debt_ratio", "causal_b_spillover_count", "peak_endogenous_drawdown", "proposer_tip_plus_burned_usd")])
                st.dataframe(compare, use_container_width=True, hide_index=True)
        else:
            st.info("Kết quả cũ được ẩn để tránh nhầm với đầu vào mới; bạn có thể tiếp tục chỉnh bảng trước khi chạy.")
        st.caption("Phiên phản thực không thuộc tập Held-out và không sửa bằng chứng đã khóa.")

with tab4:
    badge("BẰNG CHỨNG GATE 3 (HARDHAT CỤC BỘ) — CHƯA TRIỂN KHAI MAINNET", "evm")
    st.subheader("Gas thực thi: chi phí nào lặp lại, chi phí nào chỉ khởi tạo?")
    st.caption(f"{gas_summary['total_receipts']} giao dịch trong fixture local; chi phí là receipt thực, không phải ước lượng gas hay chi phí mainnet.")
    show(charts.gas_receipts(gas_csv, gas_summary))
    cap_receipt = next(r for r in gas_summary["comparable_receipts"] if r["action"] == "revert_cap_exhausted")
    cap_used = f"{cap_receipt['gas_used']:,}".replace(",", ".")
    st.info(f"M1 có thêm ca hoàn tác do hết trần: **{cap_used} gas**. Ca này chỉ áp dụng cho M1 nên được tách riêng, không vẽ ba cột rỗng của cơ chế còn lại.")
    payer_admin, payer_liquidator = st.columns(2)
    with payer_admin:
        show(charts.gas_payer(gas_summary, "protocol_admin"))
    with payer_liquidator:
        show(charts.gas_payer(gas_summary, "liquidator"))
    st.caption("Quản trị trả gas triển khai và khởi tạo một lần (~4,53 triệu); tác nhân thanh lý trả gas vận hành cặp lệnh mẫu (473.750–574.741). Hai đồ thị dùng trục Y độc lập.")
    st.info("Lệnh thứ hai cùng block rẻ hơn chủ yếu do đường thực thi và SSTORE ghi từ giá trị khác 0 sang khác 0. EIP-2929 đặt lại trạng thái warm ở **mỗi giao dịch**; không có warm slot truyền từ lệnh trước.")
    fee_demo = st.slider("Phí cơ sở minh họa (gwei)", 1, 500, 80, 1, key="evm_fee")
    margins = []
    for m in MODES:
        receipt = next(r for r in gas_summary["comparable_receipts"] if r["mode"] == m and r["action"] == "success_cold")
        gross = 1.86341959
        margin = gross - .01 - receipt["gas_used"] * (fee_demo + 10) * 1e-7
        margins.append({"Cơ chế": mode(m), "Gas đầu block": receipt["gas_used"], "Lãi lệnh đơn minh họa (USD)": margin})
    st.dataframe(pd.DataFrame(margins), use_container_width=True, hide_index=True)
    st.caption("Ngưỡng hòa vốn minh họa M0/M1/M2/M3 là 105,0 / 70,1 / 100,3 / 89,7 gwei trong phép tính một vị thế Gate 2. Slider chỉ thay gas vào cùng phép tính; không chạy lại SPE hay thay kết quả Held-out.")

with tab5:
    badge("TÀI LIỆU ĐÃ KHÓA — LIÊN KẾT NỘI BỘ ĐÃ LÀM SẠCH", "document")
    st.subheader("Mỗi nhận định đều đi cùng bằng chứng và giới hạn")
    claims = claims_table()
    groups = {"Tất cả": list(claims["Mã"]),
              "Dữ liệu và bộ giải": ["C01", "C02"],
              "Dev và Held-out": [f"C{i:02d}" for i in range(3, 12)],
              "Lịch sử và oracle": ["C12", "C13"],
              "Gas EVM và hợp đồng": ["C14", "C15", "C16"]}
    group_col, search_col = st.columns([1, 2])
    group = group_col.selectbox("Nhóm nhận định", list(groups), key="claim_group")
    keyword = search_col.text_input("Tìm mã, nhận định, bằng chứng hoặc giới hạn", placeholder="Ví dụ: C12, oracle, mainnet", key="claim_search")
    claims = claims[claims["Mã"].isin(groups[group])]
    if keyword:
        mask = claims.apply(lambda col: col.astype(str).str.contains(keyword, case=False, regex=False)).any(axis=1)
        claims = claims[mask]
    if claims.empty:
        st.info("Không có nhận định khớp từ khóa. Hãy thử mã C01–C16 hoặc một chủ đề khác.")
    else:
        records = claims.to_dict(orient="records")
        for start in range(0, len(records), 2):
            columns = st.columns(2)
            for column, row in zip(columns, records[start:start + 2], strict=False):
                with column:
                    with st.container(border=True):
                        st.markdown(f"**{row['Mã']} · {sanitize_markdown(row['Nhận định'])}**")
                        st.markdown("**Bằng chứng định lượng:** " + sanitize_markdown(row["Bằng chứng"]))
                        st.markdown("**Giới hạn không được suy rộng:** " + sanitize_markdown(row["Giới hạn"]))
    choices = {"Báo cáo học thuật": "REPORT.md", "Mô hình tin cậy": "docs/TRUST_MODEL.md",
               "Ma trận bằng chứng": "docs/CLAIMS_EVIDENCE_LIMITS.md", "Thẻ dữ liệu": "DATA_CARD.md"}
    selected_document = st.selectbox("Đọc toàn văn tài liệu", list(choices), key="document_choice")
    with st.container(border=True):
        st.markdown(sanitize_markdown(document(choices[selected_document])))
    st.caption("Bản trình bày đã chuyển liên kết tệp cục bộ thành nhãn chữ để tránh 404. Tệp gốc trong repo vẫn giữ nguyên cho việc đối chiếu.")
