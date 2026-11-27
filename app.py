"""Gate 5: Vietnamese, offline-first research demo. Run: streamlit run app.py."""

from __future__ import annotations

import json
import html
import base64
from pathlib import Path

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

@st.cache_data(show_spinner=False)
def terminal_style() -> str:
    root = Path(__file__).parent / "src/defi_contagion_ui"
    font_files = (
        ("Inter", "inter-latin-wght-normal.woff2", "U+0000-00FF,U+0131,U+0152-0153,U+2000-206F,U+20AC,U+2122"),
        ("Inter", "inter-vietnamese-wght-normal.woff2", "U+0102-0103,U+0110-0111,U+0128-0129,U+0168-0169,U+01A0-01A1,U+01AF-01B0,U+0300-0301,U+0303-0304,U+0308-0309,U+0323,U+0329,U+1EA0-1EF9,U+20AB"),
        ("JetBrains Mono", "jetbrains-mono-latin-wght-normal.woff2", "U+0000-00FF,U+0131,U+0152-0153,U+2000-206F,U+20AC,U+2122"),
        ("JetBrains Mono", "jetbrains-mono-vietnamese-wght-normal.woff2", "U+0102-0103,U+0110-0111,U+0128-0129,U+0168-0169,U+01A0-01A1,U+01AF-01B0,U+0300-0301,U+0303-0304,U+0308-0309,U+0323,U+0329,U+1EA0-1EF9,U+20AB"),
    )
    faces = []
    for family, filename, characters in font_files:
        encoded = base64.b64encode((root / "fonts" / filename).read_bytes()).decode("ascii")
        faces.append(f"@font-face{{font-family:'{family}';src:url(data:font/woff2;base64,{encoded}) format('woff2');font-style:normal;font-weight:100 900;font-display:swap;unicode-range:{characters};}}")
    return "<style>" + "".join(faces) + (root / "terminal.css").read_text(encoding="utf-8") + "</style>"


st.markdown(terminal_style(), unsafe_allow_html=True)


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
    st.markdown('''<div class="side-brand"><span class="brand-symbol">◈</span><span><b>CONTAGION / LAB</b><small>DEFI RESEARCH TERMINAL · 05</small></span></div>''', unsafe_allow_html=True)
    badge("NGUYÊN MẪU HỌC THUẬT CỤC BỘ · CHƯA MAINNET", "evm")
    st.caption("Mô hình hai giao thức giả lập. Mọi kết quả thử trong tab 03 chỉ tồn tại trong phiên.")
    st.markdown("**Bốn quy tắc thanh lý**")
    st.markdown('''<ul class="sidebar-list">
      <li style="--dot:#94A3B8"><b>M0</b> · Thưởng cố định</li>
      <li style="--dot:#F59E0B"><b>M1</b> · Chặn trần mỗi block</li>
      <li style="--dot:#22D3EE"><b>M2</b> · Thưởng theo HF</li>
      <li style="--dot:#A78BFA"><b>M3</b> · Trích quỹ dự phòng</li>
    </ul>''', unsafe_allow_html=True)
    st.divider()
    passed, total, errors = verify_snapshot()
    if errors:
        st.error(f"Snapshot khóa: {passed}/{total} hash khớp. Cần kiểm tra {len(errors)} tệp.")
    else:
        st.success(f"Snapshot Gate 1–4: {passed}/{total} hash khớp offline")
    st.caption("Đọc từ tệp cục bộ, không gọi API sống.")

st.markdown("""<section class="hero" aria-label="Tổng quan nghiên cứu">
  <div class="hero-copy">
    <div class="hero-topline"><span class="live-dot"></span> RESEARCH TERMINAL <span class="hero-divider">/</span> BÀI TOÁN TRONG 15 GIÂY</div>
    <h1>Rủi ro Lây nhiễm Thanh lý trong DeFi Lending</h1>
    <p>Khi tài sản thế chấp ETH/WBTC giảm sâu, bot thanh lý bán tài sản qua bể AMM để trả nợ. Giá bể có thể giảm thêm, truyền qua oracle và khiến khoản vay ở giao thức khác mất an toàn.</p>
    <p class="hero-question">Mô hình trò chơi SPE và hợp đồng EVM kiểm chứng M1–M3 có giải quyết được đánh đổi lây nhiễm ↔ nợ xấu tốt hơn M0 hay không.</p>
    <div class="hero-tags"><span>04 CƠ CHẾ</span><span>02 GIAO THỨC</span><span>33/33 HASH KHỚP</span></div>
  </div>
  <div class="hero-visual" role="img" aria-label="Sơ đồ minh họa: cú sốc tại giao thức A truyền qua bể AMM và oracle sang giao thức B. Đây không phải dữ liệu giá thị trường.">
    <div class="visual-head"><span>RISK PROPAGATION</span><span>01 / 03</span></div>
    <svg viewBox="0 0 460 235" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
      <defs><linearGradient id="shock" x1="0" y1="0" x2="1" y2="0"><stop stop-color="#4DE0CA"/><stop offset=".64" stop-color="#F9BC70"/><stop offset="1" stop-color="#FF7779"/></linearGradient></defs>
      <g stroke="#31465A" stroke-width="1" opacity=".65"><path d="M0 43H460M0 93H460M0 143H460M0 193H460"/><path d="M45 0V235M137 0V235M229 0V235M321 0V235M413 0V235"/></g>
      <path d="M25 69 L87 66 L120 75 L157 74 L197 91 L229 110 L269 118 L307 151 L343 146 L379 173 L432 189" fill="none" stroke="url(#shock)" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>
      <path d="M25 69 L87 66 L120 75 L157 74 L197 91 L229 110 L269 118 L307 151 L343 146 L379 173 L432 189 L432 223 L25 223Z" fill="#37CBB7" opacity=".055"/>
      <circle cx="87" cy="66" r="6" fill="#4DE0CA"/><circle cx="229" cy="110" r="6" fill="#F9BC70"/><circle cx="379" cy="173" r="7" fill="#FF7779"/>
      <path d="M87 79V208M229 123V208M379 186V208" stroke="#91A9B5" stroke-dasharray="4 5" opacity=".65"/>
      <g font-family="Segoe UI, Arial, sans-serif" font-size="12" font-weight="700"><text x="60" y="228" fill="#9AD7CF">A · HF &lt; 1</text><text x="196" y="228" fill="#F9BC70">AMM / ORACLE</text><text x="355" y="228" fill="#FF9394">B · RỦI RO</text></g>
    </svg>
    <div class="visual-foot"><span><i></i> CÚ SỐC GIÁ</span><span>→</span><span>THANH LÝ</span><span>→</span><span>LAN TRUYỀN</span></div>
    <small>SƠ ĐỒ CƠ CHẾ · KHÔNG PHẢI GIÁ THỊ TRƯỜNG</small>
  </div>
</section>""", unsafe_allow_html=True)

tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "01 · Cơ chế 30 giây", "02 · Kết quả đã khóa", "03 · Phòng phản thực", "04 · Gas EVM local", "05 · Hồ sơ bằng chứng"
])

with tab1:
    badge("BẰNG CHỨNG NGHIÊN CỨU ĐÃ KHÓA (GATE 1–3)")
    st.markdown('<div class="section-kicker">01 / POLICY ENGINE</div>', unsafe_allow_html=True)
    st.subheader("Bốn cách ứng xử khi một khoản vay mất an toàn")
    mechanism_cards = [
        ("M0 · Chuẩn", "Thưởng thanh lý cố định 5% ở A, 8% ở B.", "#94A3B8"),
        ("M1 · Chặn trần block", "Giới hạn lượng thế chấp bán mỗi block theo độ sâu bể.", "#F59E0B"),
        ("M2 · Thưởng động HF", "Thưởng thấp khi mới chạm ngưỡng, tăng khi nợ xấu đi.", "#22D3EE"),
        ("M3 · Trích quỹ riêng", "Trích 40% thặng dư trước gas vào quỹ riêng từng giao thức.", "#A78BFA"),
    ]
    for column, (title, description, color) in zip(st.columns(4), mechanism_cards, strict=True):
        code, name = title.split(" · ", 1)
        column.markdown(f'<div class="mechanism" style="--accent:{color}"><div class="mechanism-top"><b>{code}</b><span>↗</span></div><strong>{name}</strong><span>{description}</span></div>', unsafe_allow_html=True)
    h2m1 = family[(family.family == "H2") & (family.mechanism == "M1")].iloc[0]
    h2m0 = family[(family.family == "H2") & (family.mechanism == "M0")].iloc[0]
    m1cold = next(x for x in gas_summary["comparable_receipts"] if x["mode"] == "M1" and x["action"] == "success_cold")
    st.markdown('<div class="conclusion">Kết luận cốt lõi: Không cơ chế nào thắng toàn diện M0. Cả ba cơ chế thay thế giảm sai khác B, drawdown và phí gas mô hình, nhưng đều tăng nợ xấu ròng trên Held-out.</div>', unsafe_allow_html=True)
    k1, k2, k3, k4 = st.columns(4, gap="small")
    with k1:
        kpi("Kiểm định có khác biệt", f"{int(holm.holm_reject_0_05.sum())} / 12", "p Holm ≤ 0,0455; khác biệt không đồng nghĩa thắng toàn diện.")
    with k2:
        kpi("Nợ xấu ròng H2", f'<div class="pair"><b style="color:#F43F5E">M1: {h2m1.mean_net_bad_debt_ratio:.5f}</b><b>M0: {h2m0.mean_net_bad_debt_ratio:.6f}</b></div>',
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
      <svg class="flow-circuit" viewBox="0 0 1200 220" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
        <defs><marker id="wire-arrow" markerWidth="8" markerHeight="8" refX="6" refY="4" orient="auto"><path d="M1 1L7 4L1 7" fill="none" stroke="#22D3EE" stroke-width="1.4"/></marker></defs>
        <g fill="none" stroke="#22D3EE" stroke-width="2" marker-end="url(#wire-arrow)"><path d="M281 105H305"/><path d="M581 105H605"/><path d="M881 105H905"/></g>
        <g font-family="Inter,Segoe UI,sans-serif">
          <rect x="8" y="16" width="273" height="190" rx="8" fill="#111622" stroke="#526174"/><path d="M9 17H280" stroke="#94A3B8" stroke-width="3"/>
          <text x="26" y="50" fill="#94A3B8" font-size="14" font-weight="800">01 / PRICE SHOCK</text><text x="26" y="88" fill="#F1F5F9" font-size="19" font-weight="750">Giao thức A · HF &lt; 1</text><text x="26" y="124" fill="#A6B5C9" font-size="14">ETH/WBTC giảm sâu</text><text x="26" y="149" fill="#A6B5C9" font-size="14">→ vị thế đủ điều kiện</text><text x="26" y="182" fill="#94A3B8" font-size="12">TRIGGER / A</text>
          <rect x="308" y="16" width="273" height="190" rx="8" fill="#111622" stroke="#745321"/><path d="M309 17H580" stroke="#F59E0B" stroke-width="3"/>
          <text x="326" y="50" fill="#F59E0B" font-size="14" font-weight="800">02 / PGA · CPMM</text><text x="326" y="88" fill="#F1F5F9" font-size="19" font-weight="750">L1/L2 đấu gas · x·y=k</text><text x="326" y="124" fill="#A6B5C9" font-size="14">Bán thế chấp lên bể</text><text x="326" y="149" fill="#A6B5C9" font-size="14">→ trượt giá nội sinh</text><text x="326" y="182" fill="#F59E0B" font-size="12">EXECUTION / AMM</text>
          <rect x="608" y="16" width="273" height="190" rx="8" fill="#111622" stroke="#236B79"/><path d="M609 17H880" stroke="#22D3EE" stroke-width="3"/>
          <text x="626" y="50" fill="#22D3EE" font-size="14" font-weight="800">03 / ORACLE λ</text><text x="626" y="88" fill="#F1F5F9" font-size="19" font-weight="750">Giá bể đi qua oracle</text><text x="626" y="124" fill="#A6B5C9" font-size="14">Trễ cập nhật λ</text><text x="626" y="149" fill="#A6B5C9" font-size="14">→ giá thế chấp B đổi</text><text x="626" y="182" fill="#22D3EE" font-size="12">TRANSMISSION / PRICE</text>
          <rect x="908" y="16" width="273" height="190" rx="8" fill="#111622" stroke="#664B86"/><path d="M909 17H1180" stroke="#A78BFA" stroke-width="3"/>
          <text x="926" y="50" fill="#A78BFA" font-size="14" font-weight="800">04 / SPILLOVER</text><text x="926" y="88" fill="#F1F5F9" font-size="19" font-weight="750">Giao thức B · HF &lt; 1</text><text x="926" y="124" fill="#A6B5C9" font-size="14">Vị thế B lệch ngưỡng</text><text x="926" y="149" fill="#A6B5C9" font-size="14">so với đường đối chứng</text><text x="926" y="182" fill="#A78BFA" font-size="12">OUTCOME / B</text>
        </g>
      </svg>
      <div class="flow-step" style="--accent:#94A3B8"><div class="step">01 · SỐC GIÁ</div><strong>Giao thức A · HF &lt; 1</strong><p>ETH/WBTC giảm; vị thế A đủ điều kiện thanh lý.</p></div>
      <div class="flow-step" style="--accent:#F59E0B"><div class="step">02 · PGA / CPMM</div><strong>L1/L2 đấu gas · x·y=k</strong><p>Tài sản thế chấp được bán qua bể để hoàn trả nợ.</p></div>
      <div class="flow-step" style="--accent:#22D3EE"><div class="step">03 · ORACLE λ</div><strong>Trượt giá qua oracle trễ</strong><p>Giá bể giảm; oracle phản ánh một phần tác động.</p></div>
      <div class="flow-step" style="--accent:#A78BFA"><div class="step">04 · SPILLOVER</div><strong>Giao thức B · HF &lt; 1</strong><p>Vị thế B lệch ngưỡng tại cùng block so với đối chứng.</p></div>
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
    st.caption("Chấm lớn có viền là cấu hình được khóa trong từng cơ chế. Cả 11 cấu hình có nợ xấu ròng Dev = 0; J chọn theo sai khác B.")
    show(charts.heldout_tradeoff(holm))
    st.caption("Đỏ: xấu hơn M0; xanh: cải thiện. Chấm là chênh lệch trung bình, thanh ngang là CI bootstrap 95%; p hiển thị là p Holm.")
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
    show(charts.historical_dual(history_trace, period, hist_mode))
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
            show(charts.demo_dual(result["traces"]))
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
    st.markdown(f'<div class="terminal-callout"><span>REVERT / M1 ONLY</span><b>{cap_used} gas</b><small>Hoàn tác do hết trần; không áp dụng cho M0, M2, M3.</small></div>', unsafe_allow_html=True)
    payer_admin, payer_liquidator = st.columns(2)
    with payer_admin:
        show(charts.gas_payer(gas_summary, "protocol_admin"))
    with payer_liquidator:
        show(charts.gas_payer(gas_summary, "liquidator"))
    st.caption("Quản trị trả gas triển khai và khởi tạo một lần (~4,53 triệu); tác nhân thanh lý trả gas vận hành cặp lệnh mẫu (473.750–574.741). Hai đồ thị dùng trục Y độc lập.")
    st.info("Lệnh thứ hai cùng block rẻ hơn chủ yếu do đường thực thi và SSTORE ghi từ giá trị khác 0 sang khác 0. EIP-2929 đặt lại trạng thái warm ở **mỗi giao dịch**; không có warm slot truyền từ lệnh trước.")
    fee_demo = st.slider("Phí cơ sở minh họa (gwei)", 0, 200, 80, 1, key="evm_fee")
    show(charts.gas_sensitivity(gas_summary, fee_demo))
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
                        st.markdown(f'<span class="claim-id">{html.escape(row["Mã"])}</span>', unsafe_allow_html=True)
                        st.markdown("**Nhận định:** " + sanitize_markdown(row["Nhận định"]))
                        st.markdown("**Bằng chứng định lượng:** " + sanitize_markdown(row["Bằng chứng"]))
                        st.markdown("**Giới hạn không được suy rộng:** " + sanitize_markdown(row["Giới hạn"]))
    choices = {"Báo cáo học thuật": "REPORT.md", "Mô hình tin cậy": "docs/TRUST_MODEL.md",
               "Ma trận bằng chứng": "docs/CLAIMS_EVIDENCE_LIMITS.md", "Thẻ dữ liệu": "DATA_CARD.md"}
    selected_document = st.selectbox("Đọc toàn văn tài liệu", list(choices), key="document_choice")
    with st.container(border=True):
        st.markdown(sanitize_markdown(document(choices[selected_document])))
    st.caption("Bản trình bày đã chuyển liên kết tệp cục bộ thành nhãn chữ để tránh 404. Tệp gốc trong repo vẫn giữ nguyên cho việc đối chiếu.")
