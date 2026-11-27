"""Single source of Vietnamese display names for research fields."""

from __future__ import annotations

FIELDS = {
    "net_bad_debt_ratio": "Tỷ lệ nợ xấu ròng",
    "gross_bad_debt_ratio": "Tỷ lệ nợ xấu gộp",
    "causal_b_spillover_count": "Số vị thế B lệch ngưỡng theo block",
    "strict_excess_b_breach_count": "Số vị thế B chỉ mất an toàn ở đường xử lý",
    "peak_endogenous_drawdown": "Đỉnh sụt giá nội sinh",
    "proposer_tip_plus_burned_usd": "Tổng phí gas mô hình (USD)",
    "base_fee_burned_usd": "Phí cơ sở bị đốt (USD)",
    "priority_tip_usd": "Tiền tip cho proposer (USD)",
    "protocol_rebate_A": "Quỹ hoàn trích A (USD)",
    "protocol_rebate_B": "Quỹ hoàn trích B (USD)",
    "participation_rate": "Tỷ lệ gửi lệnh",
    "revert_rate": "Tỷ lệ hoàn tác",
    "mean_diff": "Chênh lệch trung bình so với M0",
    "holm_adjusted_p": "Giá trị p sau hiệu chỉnh Holm",
    "candidate_id": "Cấu hình",
    "mean_d": "Nợ xấu ròng trung bình",
    "mean_s": "Sai khác B trung bình / 6",
    "J": "Điểm chọn Dev",
    "tip_desc": "Ưu tiên tiền tip",
    "gamma_arb": "Mức hồi phục nhờ kinh doanh chênh lệch",
    "cap_fraction": "Trần thế chấp mỗi block",
    "realizable_bad_debt_net_total": "Tổng nợ xấu ròng có thể thực hiện",
    "success_cold": "Thành công: lệnh đầu block",
    "success_warm": "Thành công: lệnh thứ hai cùng block",
    "success_writeoff": "Thành công kèm xóa nợ",
    "revert_slippage": "Hoàn tác do trượt giá",
    "revert_cap_exhausted": "Hoàn tác do hết trần",
    "protocol_admin": "Quản trị giao thức",
    "liquidator": "Tác nhân thanh lý",
    "H1": "H1 · Sập – hồi – sập",
    "H2": "H2 · Rút thanh khoản và nghẽn",
    "H3": "H3 · Sốc chéo lệch pha",
    "lambda": "Độ trễ oracle λ",
    "order_flow": "Thứ tự giao dịch",
    "oracle_gate": "Ngưỡng cập nhật oracle",
    "horizon": "Tầm nhìn chiến lược H",
    "baseline": "Mốc chuẩn",
}

MODES = {
    "M0": "M0 · Thưởng cố định",
    "M1": "M1 · Giới hạn mỗi block",
    "M2": "M2 · Thưởng theo HF",
    "M3": "M3 · Trích quỹ riêng",
}

PALETTE = {"M0": "#475569", "M1": "#D97706", "M2": "#0D9488", "M3": "#4F46E5"}
BAD = "#DC2626"
GOOD = "#059669"


def field(name: str) -> str:
    return FIELDS.get(name, name)


def mode(name: str) -> str:
    return MODES[name]
