"""Gate 5: Vietnamese, offline-first research demo. Run: streamlit run app.py."""

from __future__ import annotations

import json

import pandas as pd
import streamlit as st

from defi_contagion_ui import charts
from defi_contagion_ui.data_loader import claims_table, csv_table, document, json_data, reference_health
from defi_contagion_ui.labels_vi import MODES, field, mode
from defi_contagion_ui.markdown_sanitizer import sanitize_markdown
from defi_contagion_ui.whatif import PRESETS, canonical_signature, default_positions, is_stale, mini_transaction, run_demo

st.set_page_config(page_title="Lan truyền thanh lý DeFi · Phòng nghiên cứu", page_icon="◈", layout="wide",
                   initial_sidebar_state="expanded")

st.markdown("""
<style>
:root { color-scheme: dark; }
html, body, [data-testid="stAppViewContainer"], [data-testid="stSidebar"] { background: #0b1425; color: #e8edf7; }
html, body, .stApp, button, input, textarea { font-family: Inter, 'Segoe UI', sans-serif; }
.block-container { max-width: 1420px; padding-top: 1.8rem; }
h1 { letter-spacing: -.04em; font-weight: 800; }
h2, h3 { letter-spacing: -.025em; }
[data-testid="stMetric"] { background: #15233b; border: 1px solid #2c3b55; border-radius: 14px; padding: 17px; min-height: 116px; }
[data-testid="stMetricLabel"] { color: #b9c8dc; }
[data-testid="stMetricValue"] { color: #f4f7fc; }
.badge { display:inline-block; padding: 6px 11px; border-radius: 999px; font-size: .74rem; font-weight: 800;
letter-spacing: .055em; margin: .35rem 0 .65rem 0; border: 1px solid; }
.locked { color:#9de3df; background:#153734; border-color:#376e68; }
.demo { color:#ffd39a; background:#48321b; border-color:#86603b; }
.evm { color:#e6c4a6; background:#423228; border-color:#876348; }
.document { color:#bfcdfb; background:#263455; border-color:#506494; }
.hero { border:1px solid #35516a; border-radius:18px; background:linear-gradient(125deg,#162b43 0%,#102239 62%,#14312f 100%);
padding:22px 26px; margin-bottom:18px; }
.hero .eyebrow { color:#8fd4d0; text-transform:uppercase; letter-spacing:.15em; font-size:.72rem; font-weight:800; }
.hero h1 { margin:.3rem 0 .5rem 0; font-size:clamp(1.9rem,3vw,2.8rem); }
.hero p { color:#c9d7e7; font-size:.96rem; margin:0; max-width:75ch; line-height:1.55; }
[data-testid="stTabs"] [role="tablist"] { gap:.5rem; }
[data-testid="stTabs"] button[role="tab"] { border-radius:10px 10px 0 0; padding:.7rem 1rem; }
[data-testid="stTabs"] button[aria-selected="true"] { color:#88d8d2; border-bottom-color:#65c8bf; }
div.stButton > button, div.stDownloadButton > button { border-radius:10px; border:1px solid #477b81; }
div.stButton > button:hover, div.stDownloadButton > button:hover { border-color:#89e2dc; color:#b2ece7; }
@media (max-width: 760px) { .block-container { padding-left:1rem; padding-right:1rem; } .hero { padding:17px; } }
</style>
""", unsafe_allow_html=True)


def badge(text: str, kind: str = "locked") -> None:
    st.markdown(f'<span class="badge {kind}">{text}</span>', unsafe_allow_html=True)


def show(fig) -> None:
    st.plotly_chart(fig, use_container_width=True)


def load_preset(parameters: dict) -> None:
    for key, value in parameters.items():
        shown = value * 100 if key in ("drop_eth", "drop_btc") else value / 1_000_000 if key == "congestion" else value
        shown = int(shown) if key in ("drop_eth", "drop_btc") else shown
        st.session_state[f"ui_{key}" if key != "congestion" else "ui_congestion_m"] = shown
    st.session_state.ui_positions = default_positions()
    st.session_state.pop("ui_editor", None)


@st.cache_data(show_spinner=False)
def opening_demo() -> dict:
    return run_demo(default_positions(), PRESETS["Sốc thanh khoản và nghẽn mạng"])


dev = csv_table("dev_summary_pareto.csv")
holm = csv_table("heldout_holm_stats.csv")
family = csv_table("heldout_by_family_summary.csv")
gas_csv = csv_table("gas_benchmark.csv")
gas_summary = json_data("gas_benchmark_summary.json")
runtime = json_data("runtime_log.json")

with st.sidebar:
    st.markdown("### ◈ Bản đồ nghiên cứu")
    badge("NGUYÊN MẪU HỌC THUẬT CỤC BỘ — CHƯA TRIỂN KHAI MAINNET", "evm")
    st.caption("Mốc bằng chứng Gate 1–4 đã khóa. Phòng phản thực tạo kết quả tạm trong phiên, không cập nhật CSV nghiên cứu.")
    st.markdown("**Dòng đọc đề xuất**")
    st.markdown("① Cơ chế 30 giây  \\n② Kết quả đã khóa  \\n③ Thử phản thực  \\n④ Gas EVM local  \\n⑤ Bằng chứng và giới hạn")
    st.divider()
    st.caption("Dữ liệu đọc từ snapshot cục bộ · Không cần API sống")

st.markdown("""<div class="hero"><div class="eyebrow">Nghiên cứu mô hình · DeFi lending</div>
<h1>Khi thanh lý trở thành kênh lây nhiễm</h1>
<p>Đọc đánh đổi giữa nợ xấu, lan truyền oracle, giá bể và phí gas; sau đó tự chỉnh một phiên phản thực ngắn. Kết quả nghiên cứu khóa và bản demo luôn được đánh dấu riêng.</p></div>""", unsafe_allow_html=True)

tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "01 · Cơ chế 30 giây", "02 · Kết quả đã khóa", "03 · Phòng phản thực", "04 · Gas EVM local", "05 · Hồ sơ bằng chứng"
])

with tab1:
    badge("BẰNG CHỨNG NGHIÊN CỨU ĐÃ KHÓA (GATE 1–3)")
    st.subheader("Một cải thiện ở một trục có thể đổi lấy nợ xấu lớn hơn")
    h2m1 = family[(family.family == "H2") & (family.mechanism == "M1")].iloc[0]
    h2m0 = family[(family.family == "H2") & (family.mechanism == "M0")].iloc[0]
    m1cold = next(x for x in gas_summary["comparable_receipts"] if x["mode"] == "M1" and x["action"] == "success_cold")
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Kiểm định có khác biệt", f"{int(holm.holm_reject_0_05.sum())}/12", help="Mười hai so sánh hai phía đã hiệu chỉnh Holm; không có cơ chế thống trị toàn diện.")
    k2.metric("Nợ xấu ròng H2 · M1 / M0", f"{h2m1.mean_net_bad_debt_ratio:.5f} / {h2m0.mean_net_bad_debt_ratio:.6f}")
    k3.metric("Gas EVM M1 so M0", f"+{m1cold['overhead_percent_vs_m0']:.2f}%", help="Receipt thành công đầu block trên Hardhat local.")
    k4.metric("Lần giải thất bại", str(runtime["unsolved_count"]))
    st.caption("12 phép kiểm định cùng cho p sau hiệu chỉnh Holm ≤ 0,045500264; ba quy tắc thay thế đều tăng nợ xấu ròng trên Held-out. Số liệu trong mô hình, không phải ước lượng thị trường.")

    st.divider()
    badge("DEMO CỤC BỘ — PHẢN THỰC TRONG PHIÊN", "demo")
    st.subheader("Một lệnh thanh lý: lợi nhuận đổi dấu ở đâu?")
    st.caption("Phép tính một giao dịch minh họa đường cong CPMM và gas, chưa phải quyết định cân bằng SPE. Giá ETH nghiên cứu 100 USD; phí swap 0,3%; tip 10 gwei.")
    st.session_state.setdefault("mini_bonus", 5.0)
    st.session_state.setdefault("mini_lam", .5)
    st.session_state.setdefault("mini_base", 20)
    p1, p2, p3, p4 = st.columns([1, 1, 1, 1])
    if p1.button("Nhân chứng: thưởng 5%", key="witness_bonus5"):
        st.session_state["mini_bonus"] = 5.0
    if p2.button("Nhân chứng: thưởng 2%", key="witness_bonus2"):
        st.session_state["mini_bonus"] = 2.0
    if p3.button("Oracle λ = 0", key="witness_lam0"):
        st.session_state["mini_lam"] = 0.0
    if p4.button("Oracle λ = 1", key="witness_lam1"):
        st.session_state["mini_lam"] = 1.0
    a, b, c = st.columns(3)
    bonus = a.slider("Thưởng thanh lý (%)", 0.0, 12.0, step=.5, key="mini_bonus") / 100
    lam = b.slider("Độ trễ oracle λ", 0.0, 1.0, step=.1, key="mini_lam")
    base_fee = c.slider("Phí cơ sở (gwei)", 1, 160, step=1, key="mini_base")
    mini = mini_transaction(bonus, lam, base_fee)
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Thế chấp bị thu", f"{mini['seized']:.4f} ETH")
    m2.metric("Giá trị bán qua CPMM", f"{mini['quote']:.3f} USD")
    m3.metric("Gas của một lệnh", f"{mini['gas']:.3f} USD")
    m4.metric("Lãi ròng tác nhân", f"{mini['profit']:+.3f} USD")
    if mini["profit"] < 0:
        st.error("Rút lui theo phép tính lệnh đơn — nếu không ai thay thế, nợ xấu có thể phát sinh. Đây chưa phải nghiệm SPE.")
    else:
        st.success("Lệnh đơn có biên lợi nhuận dương trước cạnh tranh. Kết quả SPE có thể khác.")
    st.caption(f"Ngưỡng phí cơ sở hòa vốn của lệnh đơn: {mini['break_even_base_fee']:.1f} gwei; SPE hai tác nhân có thể rút lui ở ngưỡng khác. Spot sau bán: {mini['post_spot']:.3f} USD/ETH · HF tham chiếu của một vị thế B: {mini['b_hf_reference']:.3f}. HF này là minh họa một bước, không phải HF từ quỹ đạo đã khóa.")

    st.divider()
    st.subheader("Hai tầng để lần theo đường lây nhiễm")
    show(charts.system_map())
    st.caption("Mũi liên hệ biểu diễn đường truyền giả định: thanh lý tác động bể; giá bể cùng giá ngoại sinh đi qua oracle; HF quyết định khả năng thanh lý tiếp.")
    left, right = st.columns([1, 1])
    protocol = left.selectbox("Phóng to giao thức", ("A", "B"), key="overview_protocol")
    scenario_id = right.selectbox("Kịch bản Held-out", [f"{f}_{i:02d}" for f in ("H1", "H2", "H3") for i in range(8)], key="overview_scenario")
    reference = reference_health(scenario_id, protocol)
    show(charts.health_reference(reference, protocol))
    st.info("Đường HF là **tham chiếu** từ giá ngoại sinh và nợ/thế chấp ban đầu. CSV đã khóa không lưu HF thực tế của từng vị thế sau thanh lý, nên không thể khôi phục đường HF thực thi từ trace này.")
    if protocol == "B":
        trace = csv_table("heldout_block_traces.csv")
        subset = trace[(trace.scenario_id == scenario_id) & (trace.mechanism == "M0") & (trace.path == "treatment")]
        show(charts.eligibility_map(subset))
        st.caption("Bản đồ trên là dấu vết B đủ điều kiện thanh lý thực sự được lưu; màu sáng nghĩa HF < 1 trước thực thi trong block.")

with tab2:
    badge("BẰNG CHỨNG NGHIÊN CỨU ĐÃ KHÓA (GATE 2)")
    st.subheader("Dev, Held-out và ba phép kiểm tra sức bền")
    show(charts.dev_pareto(dev))
    st.caption("Dev có 11 cấu hình trên 12 kịch bản; nợ xấu ròng trung bình đều bằng 0, nên quy tắc chọn ở đây phản ánh sai khác B. Chỉ M1_1 ở biên Pareto Dev.")
    endpoint = st.selectbox("Chọn thước đo Held-out", list(holm.endpoint.unique()), format_func=field, key="endpoint")
    show(charts.heldout_endpoints(holm, endpoint))
    display_holm = holm[["comparison", "mean_diff", "bootstrap_ci_low", "bootstrap_ci_high", "median_diff", "win_count", "loss_count", "tie_count", "raw_p", "holm_adjusted_p"]].copy()
    display_holm.columns = ["So sánh", "Chênh trung bình", "CI thấp 95%", "CI cao 95%", "Chênh trung vị", "Thắng", "Thua", "Hòa", "p thô", "p Holm"]
    st.dataframe(display_holm, use_container_width=True, hide_index=True)
    st.caption("Wilcoxon Pratt hai phía kiểm định vị trí sai khác ghép cặp; bootstrap phân tầng cho khoảng tin cậy của **trung bình**. 24 kịch bản là 24 đơn vị, không phải số block.")
    selected_family = st.selectbox("Phân rã theo họ Held-out", ("H1", "H2", "H3"), key="family")
    fc1, fc2 = st.columns(2)
    with fc1:
        show(charts.family_debt(family, selected_family))
    with fc2:
        show(charts.family_flows(family, selected_family))
    diagnostic = family[family.family == selected_family][["mechanism", "mean_participation_rate", "mean_revert_rate", "mean_causal_b_spillover_count", "mean_strict_excess_b_breach_count"]].copy()
    diagnostic.columns = ["Cơ chế", "Tỷ lệ gửi lệnh", "Tỷ lệ hoàn tác", "Sai khác B theo block", "B chỉ mất an toàn ở đường xử lý"]
    st.dataframe(diagnostic, use_container_width=True, hide_index=True)
    st.caption("Quỹ A/B không bù chéo; phí cơ sở bị đốt không chảy về proposer. Chỉ số B theo block có thể gồm chạm ngưỡng sớm hoặc còn dưới ngưỡng sau khi đối chứng hồi phục.")

    axis_labels = {"lambda": "Độ trễ oracle λ", "order_flow": "Thứ tự giao dịch", "gamma_arb": "Mức hồi phục γ", "oracle_gate": "Ngưỡng cập nhật oracle", "horizon": "Tầm nhìn H"}
    selected_axis = st.selectbox("Trục độ nhạy", list(axis_labels), format_func=axis_labels.get, key="sensitivity_axis")
    show(charts.sensitivity(csv_table("sensitivity_runs.csv"), selected_axis))
    st.caption("Đây là lát cắt mô tả, không thuộc 12 kiểm định Holm. Tầm nhìn H dùng 8 block đầu của 3 kịch bản; các trục còn lại dùng 6 kịch bản.")
    h1, h2 = st.columns(2)
    period = h1.selectbox("Cửa sổ stress lịch sử", ("2022-11", "2024-08"), format_func=lambda s: "11/2022" if s == "2022-11" else "08/2024", key="historical_period")
    hist_mode = h2.selectbox("Cơ chế trong cửa sổ", tuple(MODES), format_func=mode, key="historical_mode")
    show(charts.historical(csv_table("historical_block_traces.csv"), period, hist_mode))
    hist = csv_table("historical_stress_runs.csv")
    chosen_hist = hist[(hist.family == period)][["mechanism", "mean_base_fee_observed_gwei", "mean_base_fee_simulated_gwei", "mean_abs_base_fee_gap_gwei", "participation_rate", "causal_b_spillover_count"]].copy()
    chosen_hist.columns = ["Cơ chế", "Phí cơ sở quan sát (gwei)", "Phí cơ sở mô phỏng (gwei)", "Sai lệch tuyệt đối (gwei)", "Tỷ lệ gửi lệnh", "Sai khác B theo block"]
    st.dataframe(chosen_hist, use_container_width=True, hide_index=True)
    st.warning("08/2024: cả bốn cơ chế có 0% lệnh thanh lý được gửi nhưng chỉ số B vẫn bằng 1. Nhịp hồi giá ngoại sinh kết hợp oracle trễ một block tạo sai khác với đối chứng λ = 0; không quy sai khác này cho bán tháo.")

with tab3:
    badge("DEMO CỤC BỘ — PHẢN THỰC TRONG PHIÊN (KHÔNG PHẢI BẰNG CHỨNG KHÓA)", "demo")
    st.subheader("Chỉnh một bàn thử nhỏ; chỉ tính khi bạn yêu cầu")
    st.caption("Preset được tính sẵn khi mở trang. Sau mọi thay đổi, kết quả cũ bị khóa cho tới khi chạy lại; dữ liệu nghiên cứu không bị ghi đè.")
    if "ui_positions" not in st.session_state:
        st.session_state.ui_positions = default_positions()
    if "ui_params_initialized" not in st.session_state:
        load_preset(PRESETS["Sốc thanh khoản và nghẽn mạng"])
        st.session_state.ui_params_initialized = True
    buttons = st.columns(3)
    for column, (preset_name, preset_params) in zip(buttons, PRESETS.items(), strict=True):
        if column.button(preset_name, use_container_width=True, key="preset_" + str(list(PRESETS).index(preset_name))):
            load_preset(preset_params)
            st.session_state.pop("ui_baseline", None)
    edited = st.data_editor(st.session_state.ui_positions, num_rows="dynamic", use_container_width=True,
                            hide_index=True, key="ui_editor", column_config={
                                "Giao thức": st.column_config.SelectboxColumn("Giao thức", options=["A", "B"], required=True),
                                "Tài sản": st.column_config.SelectboxColumn("Tài sản", options=["ETH", "WBTC"], required=True),
                                "Thế chấp (đơn vị)": st.column_config.NumberColumn("Thế chấp (đơn vị)", min_value=.0001),
                                "Nợ (USD nghiên cứu)": st.column_config.NumberColumn("Nợ (USD nghiên cứu)", min_value=.0001),
                            })
    st.session_state.ui_positions = edited
    ca, cb, cc = st.columns(3)
    selected_mode = ca.selectbox("Cơ chế", tuple(MODES), format_func=mode, key="ui_mode")
    lam = cb.slider("Độ trễ oracle λ", 0.0, 1.0, step=.1, key="ui_lam")
    gamma = cc.slider("Mức hồi phục kinh doanh chênh lệch γ", 0.0, 1.0, step=.1, key="ui_gamma")
    cd, ce, cf = st.columns(3)
    liquidity = cd.slider("Hệ số sâu bể", .2, 2.0, step=.05, key="ui_liquidity")
    fee = ce.slider("Phí cơ sở (gwei)", 1, 160, step=1, key="ui_base_fee")
    blocks = cf.slider("Số block trình diễn", 4, 12, step=1, key="ui_blocks")
    cg, ch = st.columns(2)
    drop_eth = cg.slider("Mức giảm ETH (%)", 0, 35, step=1, key="ui_drop_eth")
    drop_btc = ch.slider("Mức giảm WBTC (%)", 0, 35, step=1, key="ui_drop_btc")
    # A fixed, explicit congestion input is included in the signature and updated by presets.
    congestion = st.slider("Gas nền mỗi block (triệu)", 10.0, 29.0, step=.5,
                           key="ui_congestion_m", help="Bộ điều khiển này thay đổi sức chứa giao dịch mô hình.")
    params = dict(mode=selected_mode, lam=lam, gamma=gamma, liquidity=liquidity,
                  base_fee=fee, drop_eth=drop_eth / 100, drop_btc=drop_btc / 100,
                  blocks=blocks, congestion=int(congestion * 1_000_000))
    current_signature = canonical_signature(edited, params)
    if "ui_last_signature" not in st.session_state:
        st.session_state.ui_last_signature = current_signature
        st.session_state.ui_last_result = opening_demo()
    stale = is_stale(current_signature, st.session_state.ui_last_signature)
    if stale:
        st.warning("DỮ LIỆU CŨ: bảng hoặc tham số đã đổi. Hãy chạy lại trước khi tải kết quả hoặc đối chiếu M0.", icon="⚠️")
    else:
        st.success("Đã đồng bộ: kết quả đang hiển thị khớp toàn bộ đầu vào hiện tại.")
    if st.button("Chạy mô phỏng phản thực", type="primary", key="ui_run"):
        try:
            with st.spinner("Đang giải trò chơi cục bộ…"):
                new_result = run_demo(edited, params)
            st.session_state.ui_last_result = new_result
            st.session_state.ui_last_signature = current_signature
            st.session_state.pop("ui_baseline", None)
            stale = False
            st.success(f"Đã tính xong trong {new_result['elapsed_seconds']:.3f} giây.")
            st.rerun()
        except (ValueError, RuntimeError) as exc:
            st.error(f"Không thể chạy phiên: {exc}")
    result = st.session_state.ui_last_result
    if not stale:
        metric = result["metrics"]
        r1, r2, r3, r4 = st.columns(4)
        r1.metric("Nợ xấu ròng", f"{metric['net_bad_debt_ratio']:.5f}")
        r2.metric("Sai khác B theo block", str(metric["causal_b_spillover_count"]))
        r3.metric("Đỉnh sụt giá nội sinh", f"{metric['peak_endogenous_drawdown']:.2%}")
        r4.metric("Thời gian tính", f"{result['elapsed_seconds']:.3f} giây")
        d1, d2 = st.columns(2)
        with d1:
            show(charts.demo_prices(result["traces"]))
        with d2:
            show(charts.demo_debt(result["traces"]))
        st.caption("Đồ thị nợ theo block là nợ đã xóa tích lũy; nợ xấu ròng được đánh giá cuối đường bằng phép thanh lý cưỡng bức giả định, không phải cùng một chuỗi.")
    else:
        st.info("Đồ thị kết quả tạm ẩn vì không còn khớp đầu vào. Bảng và tham số vẫn có thể sửa tiếp.")
    payload = json.dumps(result, ensure_ascii=False, indent=2).encode("utf-8") if not stale else b""
    output_rows = pd.DataFrame(result["traces"]).to_csv(index=False).encode("utf-8") if not stale else b""
    out1, out2, out3 = st.columns(3)
    out1.download_button("Tải JSON phiên", payload, "phien-phan-thuc.json", "application/json", disabled=stale, key="ui_json")
    out2.download_button("Tải CSV phiên", output_rows, "phien-phan-thuc.csv", "text/csv", disabled=stale, key="ui_csv")
    if out3.button("Đối chiếu cùng đầu vào với M0", disabled=stale, key="ui_compare"):
        baseline_params = dict(params, mode="M0")
        st.session_state.ui_baseline = run_demo(edited, baseline_params)
    if not stale and "ui_baseline" in st.session_state:
        base = st.session_state.ui_baseline["metrics"]
        this = result["metrics"]
        compare = pd.DataFrame([{"Thước đo": field(k), "Phiên đang chọn": this[k], "M0 cùng đầu vào": base[k]}
                                for k in ("net_bad_debt_ratio", "causal_b_spillover_count", "peak_endogenous_drawdown", "proposer_tip_plus_burned_usd")])
        st.dataframe(compare, use_container_width=True, hide_index=True)
    st.caption("Tối đa 8 vị thế, 12 block, H = 2. Kết quả là phản thực trong phiên, không thêm vào tập Held-out và không thay đổi cấu hình khóa.")

with tab4:
    badge("BẰNG CHỨNG GATE 3 (HARDHAT CỤC BỘ) — CHƯA TRIỂN KHAI MAINNET", "evm")
    st.subheader("Receipt đã mine, tách setup khỏi người trả gas")
    st.caption(f"{gas_summary['total_receipts']} giao dịch trong fixture local; chi phí là receipt thực, không phải ước lượng gas hay chi phí mainnet.")
    show(charts.gas_receipts(gas_csv, gas_summary))
    show(charts.gas_payers(gas_summary))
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
    st.subheader("Từ một kết luận đến bằng chứng và giới hạn")
    claims = claims_table()
    keyword = st.text_input("Tìm mã, nhận định hoặc giới hạn", placeholder="Ví dụ: C12, oracle, mainnet", key="claim_search")
    if keyword:
        mask = claims.apply(lambda col: col.astype(str).str.contains(keyword, case=False, regex=False)).any(axis=1)
        claims = claims[mask]
    if claims.empty:
        st.info("Không có nhận định khớp từ khóa. Hãy thử mã C01–C16 hoặc một chủ đề khác.")
    else:
        visible = claims[["Mã", "Nhận định", "Giới hạn"]].copy()
        visible["Nhận định"] = visible["Nhận định"].map(sanitize_markdown)
        visible["Giới hạn"] = visible["Giới hạn"].map(sanitize_markdown)
        st.dataframe(visible, use_container_width=True, hide_index=True)
    choices = {"Báo cáo học thuật": "REPORT.md", "Mô hình tin cậy": "docs/TRUST_MODEL.md",
               "Ma trận bằng chứng": "docs/CLAIMS_EVIDENCE_LIMITS.md", "Thẻ dữ liệu": "DATA_CARD.md"}
    selected_document = st.selectbox("Đọc toàn văn tài liệu", list(choices), key="document_choice")
    st.markdown(sanitize_markdown(document(choices[selected_document])))
    st.caption("Bản trình bày đã chuyển liên kết tệp cục bộ thành nhãn chữ để tránh 404. Tệp gốc trong repo vẫn giữ nguyên cho việc đối chiếu.")
