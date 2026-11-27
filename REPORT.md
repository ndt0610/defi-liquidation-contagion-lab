# Báo cáo nghiên cứu và kỹ thuật — lan truyền rủi ro thanh lý DeFi

## Tóm tắt

Câu hỏi nghiên cứu là liệu ba quy tắc thay thế bonus cố định `M0` có đồng thời giảm nợ xấu ròng, sai khác mất an toàn của B do kênh oracle trong mô hình, drawdown nội sinh và chi phí gas dưới cú sốc giá hay không. Trên **24 scenario Held-out**, không cơ chế `M1`, `M2`, `M3` nào thống trị toàn diện `M0`: cả 12 phép kiểm định hai phía cho bốn endpoint đều có **p Holm ≤ 0,045500264**, nhưng cả ba cơ chế đều **tăng** nợ xấu ròng so với `M0` trong khi giảm ba endpoint còn lại. Đây là suy luận trong mô hình giả lập, không phải tác động ước lượng ngoài thị trường. [Đặc tả toán](docs/MATH_SPEC.md), [giao thức tiền đăng ký](docs/EXPERIMENT_PROTOCOL.md), [ma trận bằng chứng](docs/CLAIMS_EVIDENCE_LIMITS.md) và [mô hình tin cậy](docs/TRUST_MODEL.md) xác định phạm vi.

## 1. Mô hình, dữ liệu và kỷ luật thực nghiệm

Hai giao thức giả lập là **Aave v3-like** và **Compound v2-like**; đây không phải Compound III `absorb`. Mỗi giao thức có quỹ dự phòng và sổ nợ riêng. Bể thanh khoản CPMM giữ phí và thỏa `x·y=k` trước phí; thanh lý làm đổi spot, arbitrage hữu hạn khôi phục một phần; oracle cập nhật trễ tuyến tính với `λ=0,5` ở đường chuẩn. EIP-1559 được tính bằng wei số nguyên, tách `base_fee_burned` khỏi `priority_tip_proposer`. Hai người thanh lý đấu giá hữu hạn `M=2`; solver chứng nhận sai lệch đơn phương `ε_NE=10⁻¹⁰` sau chuẩn hóa payoff. Chính sách lăn cửa sổ `H=2` là nghiệm của trò chơi cục bộ được giải lại theo trạng thái, **không phải SPE toàn cục của 20 block**.

`M0` dùng bonus cố định; `M1` giới hạn thế chấp lấy được mỗi block; `M2` điều chỉnh bonus theo health factor; `M3` chuyển phần thặng dư trước gas vào quỹ riêng của giao thức. Dev có 12 instance cho 11 cấu hình. Chỉ sau khi chọn bằng `J=0,5·mean(d)+0,5·mean(s)`, cấu hình được khóa ở [frozen_config.json](artifacts/gate2/frozen_config.json): `M1_1` với `cap_fraction=0,0025`, `M2_3` với `(b_min,slope,b_max)=(0,03;0,10;0,08)`, `M3_3` với `alpha=0,40`. Held-out gồm 24 instance ghép cặp, mỗi họ H1/H2/H3 có 8; đơn vị suy luận là **instance**, không phải block. H1 sập–hồi–sập, H2 rút thanh khoản và nghẽn gas, H3 sốc ETH/BTC lệch pha. Mọi seed và quy tắc chọn đã tiền định; chỉ có `m=12` kiểm định confirmatory Holm–Bonferroni. Sensitivity và lịch sử chỉ mang tính mô tả.

Dữ liệu [Binance 5 phút và Ethereum block headers](DATA_CARD.md) cung cấp đường sốc nền, không cung cấp trạng thái lending/AMM lịch sử. Giá nến được ghép theo **cây đã đóng trước hoặc tại timestamp block**, không nhìn giá đóng của nến đang chạy. BTCUSDT là proxy CEX/USDT của `WBTC_PROXY`. Hai cửa sổ 300 block đã khóa SHA; stress dùng đúng 120 block giữa mỗi cửa sổ. Độ sâu bể, danh mục, ví liquidator và oracle là giả định. `unsolved_count=0`; mọi dòng scenario CSV giữ `unsolved_rate` và `degenerate_rate`, kể cả các chứng nhận suy biến. Từ cột `pair_degenerate_count/pair_certificate_count`, Dev có **5/46046** chứng nhận suy biến (0,0109%), Held-out **0/42358** (0%), sensitivity **47/114300** (0,0411%, có dòng baseline tham chiếu), lịch sử **0/22864** (0%); `pair_unsolved_count=0` ở cả bốn panel. Đây là tỷ lệ chứng nhận trong các lần giải ghi nhận, không phải tỷ lệ scenario độc lập. Tổng chạy Gate 2 đã khóa là **334.190 giây** với 1 worker; không chạy lại để viết báo cáo này.

## 2. Dev: điểm chọn và Pareto

Đơn vị `d` là tỷ lệ nợ xấu ròng, `s` là số ID B sai khác chia 6. Sáu chữ số thập phân trong bảng là làm tròn để đọc; [CSV gốc](artifacts/gate2/dev_summary_pareto.csv) giữ toàn bộ độ chính xác.

| Ứng viên | mean d | mean s | J | Pareto | Khóa |
| --- | --- | --- | --- | --- | --- |
| M0 | 0.000000 | 0.444444 | 0.222222 | Không | Có |
| M1_1 | 0.000000 | 0.361111 | 0.180556 | Có | Có |
| M1_2 | 0.000000 | 0.416667 | 0.208333 | Không | Không |
| M1_3 | 0.000000 | 0.444444 | 0.222222 | Không | Không |
| M2_1 | 0.000000 | 0.555556 | 0.277778 | Không | Không |
| M2_2 | 0.000000 | 0.555556 | 0.277778 | Không | Không |
| M2_3 | 0.000000 | 0.430556 | 0.215278 | Không | Có |
| M2_4 | 0.000000 | 0.430556 | 0.215278 | Không | Không |
| M3_1 | 0.000000 | 0.444444 | 0.222222 | Không | Không |
| M3_2 | 0.000000 | 0.444444 | 0.222222 | Không | Không |
| M3_3 | 0.000000 | 0.416667 | 0.208333 | Không | Có |

Trên Dev, `mean_d=0` cho cả 11 ứng viên, nên `J` ở đây chỉ còn phản ánh `mean_s` (trọng số 0,5). Vì vậy `M1` chọn trần hẹp nhất `M1_1`; `M2_3` và `M3_3` là các điểm tối ưu trong cơ chế của mình theo quy tắc hòa điểm. Chỉ `M1_1` thuộc Pareto frontier Dev; điều này không đảm bảo hiệu quả Held-out.

![Fig 1: Dev Pareto](artifacts/gate2/figures/fig1_dev_pareto_frontier.png)

## 3. Held-out confirmatory: đánh đổi và thất bại quan trọng

Bảng dưới lấy trực tiếp từ [heldout_holm_stats.csv](artifacts/gate2/heldout_holm_stats.csv). `Δ=Mk−M0`, tất cả `n=24`; W/L/T là số instance Mk tốt hơn/kém hơn/bằng M0 vì **giá trị thấp hơn là tốt hơn**. Wilcoxon Pratt hai phía kiểm định vị trí của phân phối sai khác ghép cặp (xử lý zero theo Pratt); CI 95% bootstrap ghép cặp phân tầng theo họ với 2.000 lần lặp là **cho trung bình Δ**, không phải CI của estimand Wilcoxon. Hai thước đo không nên diễn giải là cùng một tham số.

| So sánh | Endpoint | Mean Δ | 95% CI của mean Δ | Median Δ | W/L/T | p thô | p Holm |
| --- | --- | --- | --- | --- | --- | --- | --- |
| M1-M0 | net_bad_debt_ratio | +0.012610 | [0.007829, 0.017110] | +0.001698 | 0/13/11 | 0.000415418 | 0.002492506 |
| M2-M0 | net_bad_debt_ratio | +0.007043 | [0.002404, 0.011434] | +0.000000 | 0/8/16 | 0.004939948 | 0.019759794 |
| M3-M0 | net_bad_debt_ratio | +0.001537 | [0.000200, 0.003348] | +0.000000 | 0/6/18 | 0.014614308 | 0.043842924 |
| M1-M0 | causal_b_spillover_count | -2.875000 | [-3.416667, -2.333333] | -3.000000 | 21/0/3 | 0.000022463 | 0.000179702 |
| M2-M0 | causal_b_spillover_count | -1.125000 | [-1.876042, -0.291667] | -2.000000 | 16/4/4 | 0.017007432 | 0.043842924 |
| M3-M0 | causal_b_spillover_count | -0.625000 | [-0.917708, -0.333333] | +0.000000 | 11/1/12 | 0.003565415 | 0.017827073 |
| M1-M0 | peak_endogenous_drawdown | -0.017584 | [-0.017859, -0.017308] | -0.008832 | 24/0/0 | 0.000011141 | 0.000111413 |
| M2-M0 | peak_endogenous_drawdown | -0.004413 | [-0.005682, -0.003041] | -0.004684 | 24/0/0 | 0.000013353 | 0.000120180 |
| M3-M0 | peak_endogenous_drawdown | -0.001856 | [-0.003247, -0.000464] | +0.000000 | 4/0/20 | 0.045500264 | 0.045500264 |
| M1-M0 | proposer_tip_plus_burned_usd | -6.782250 | [-7.418331, -6.098832] | -7.759667 | 20/4/0 | 0.000053287 | 0.000373006 |
| M2-M0 | proposer_tip_plus_burned_usd | -11.255964 | [-11.983263, -10.537613] | -11.327605 | 24/0/0 | 0.000000119 | 0.000001431 |
| M3-M0 | proposer_tip_plus_burned_usd | -9.271793 | [-10.072817, -8.545186] | -9.219400 | 24/0/0 | 0.000000119 | 0.000001431 |

Mọi khoảng CI của nợ xấu ròng đều dương; cả ba cơ chế giảm spill B, drawdown nội sinh và chi phí gas theo dấu trung bình. Không có cơ chế thống trị `M0` trên bốn trục. [Hình 2](artifacts/gate2/figures/fig2_heldout_primary_endpoints.png) biểu diễn endpoint và [Hình 3](artifacts/gate2/figures/fig3_heldout_by_family_tradeoff.png) phân rã theo họ.

![Fig 2: Endpoint Held-out](artifacts/gate2/figures/fig2_heldout_primary_endpoints.png)

### 3.1. Phân rã theo họ (mô tả, không có p-value riêng)

Các số là trung bình trong tám instance mỗi họ từ [heldout_by_family_summary.csv](artifacts/gate2/heldout_by_family_summary.csv). `Gross` và `Net` là tỷ lệ; `Spill B` là số ID; `Gửi lệnh` là tỷ lệ nộp, `Revert` tính trên giao dịch được đưa vào block và ghi `N/A` khi mẫu số 0. Burn là base fee bị đốt, tip trả proposer, hai quỹ A/B tách biệt, đơn vị USD nghiên cứu.

| Họ | M | Gross | Net | Spill B | Strict | Gửi lệnh | Revert | Burn USD | Tip USD | Quỹ A | Quỹ B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| H1 | M0 | 0.000000 | 0.000000 | 3.250 | 0.000 | 0.925000 | 0.404931 | 10.96990 | 15.51443 | 0.00000 | 0.00000 |
| H1 | M1 | 0.004147 | 0.004147 | 1.000 | 0.000 | 0.884375 | 0.421946 | 10.37687 | 9.67661 | 0.00000 | 0.00000 |
| H1 | M2 | 0.000000 | 0.000000 | 3.125 | 0.000 | 0.737500 | 0.371658 | 8.92194 | 8.01074 | 0.00000 | 0.00000 |
| H1 | M3 | 0.000412 | 0.000000 | 2.750 | 0.000 | 0.693750 | 0.369100 | 8.54731 | 7.52714 | 6.21495 | 7.51043 |
| H2 | M0 | 0.000013 | 0.000013 | 2.875 | 0.000 | 0.390625 | 0.374154 | 7.80290 | 6.19948 | 0.00000 | 0.00000 |
| H2 | M1 | 0.033696 | 0.033696 | 0.000 | 0.000 | 0.000000 | N/A | 0.00000 | 0.00000 | 0.00000 | 0.00000 |
| H2 | M2 | 0.021141 | 0.021141 | 1.500 | 0.000 | 0.062500 | 0.125000 | 0.99470 | 0.46301 | 0.00000 | 0.00000 |
| H2 | M3 | 0.005999 | 0.004623 | 1.625 | 0.000 | 0.162500 | 0.251984 | 3.33665 | 1.14449 | 1.44759 | 2.07514 |
| H3 | M0 | 0.000000 | 0.000000 | 4.250 | 0.000 | 0.768750 | 0.442786 | 9.47355 | 14.36018 | 0.00000 | 0.00000 |
| H3 | M1 | 0.000000 | 0.000000 | 0.750 | 0.000 | 0.990625 | 0.495108 | 11.76842 | 12.15178 | 0.00000 | 0.00000 |
| H3 | M2 | 0.000000 | 0.000000 | 2.375 | 0.000 | 0.656250 | 0.428693 | 8.21973 | 3.94242 | 0.00000 | 0.00000 |
| H3 | M3 | 0.000000 | 0.000000 | 4.125 | 0.000 | 0.621875 | 0.406958 | 7.93483 | 8.01463 | 5.47356 | 7.03838 |

**H2 và M1:** `participation_rate=0,000000`; nợ xấu ròng trung bình `0,033696` so với `0,000013` ở M0 (giá trị bảng được làm tròn sáu chữ số). M1 được chọn từ Dev với cap `0,0025`; dưới bể mỏng và gas nền cao H2, biên lợi nhuận mô hình không hấp dẫn người thanh lý. Đây là cơ chế giải thích trong mô hình, không phải bằng chứng về hành vi liquidator thực. Khi không có giao dịch được đưa vào block, `revert_rate=N/A` chứ không phải 0.

**M3 và quỹ:** Dù `alpha=0,40` thu phần thặng dư trước gas về đúng quỹ A/B, `mean Δ net=+0,001537`, `p Holm=0,043842924`; thặng dư trích quỹ làm thay đổi biên lợi nhuận tham gia trong trò chơi. Nợ xấu gộp tăng có thể lớn hơn phần quỹ bù, như H2: gross `0,005999`, net `0,004623`, so với gross/net M0 `0,000013`. Đây là diễn giải cơ chế giả lập, không tách được tác động nhân quả thuế với các tương tác cân bằng bằng một phép đối chứng đơn lẻ.

**Spillover B:** `strict_excess_b_breach_count=0` ở cả 24 scenario cho cả bốn cơ chế. Endpoint primary đếm một ID B nếu tại **cùng block** đường `λ=0,5` đủ điều kiện HF<1 mà đường đối chứng `λ=0` không đủ điều kiện, mỗi ID đếm một lần. `strict_excess` chỉ đếm ID chưa từng HF<1 ở đối chứng trong cả đường. Vì vậy sai khác primary là **discordance theo thời điểm**, có thể gồm chạm ngưỡng sớm hơn *hoặc* kéo dài sau khi đối chứng hồi phục; số 0 strict không tự chứng minh tất cả đều là thanh lý sớm hay đã ngăn được mất an toàn. Khi giá ngoại sinh hồi, trễ oracle tự nó cũng gây discordance. Cần đọc [trace từng block](artifacts/gate2/heldout_block_traces.csv) trước khi gán một sai khác riêng cho bán tháo.

![Fig 3: Đánh đổi theo họ](artifacts/gate2/figures/fig3_heldout_by_family_tradeoff.png)

## 4. Độ nhạy và stress lịch sử (ngoài họ Holm)

Bảng độ nhạy là trung bình trên 6 scenario cố định cho các trục chính, ngoại trừ so sánh `H=2/H=3` chỉ trên 3 scenario và 8 block đầu. Mỗi ô là `net_bad_debt_ratio / causal_b_spillover_count`; một trục đổi tại một lần, không hiệu chỉnh cấu hình theo kết quả. Nguồn: [sensitivity_runs.csv](artifacts/gate2/sensitivity_runs.csv).

| Trục (net / spill) | M0 | M1 | M2 | M3 |
| --- | --- | --- | --- | --- |
| λ=0 | 0.00000 / 0.000 | 0.01736 / 0.000 | 0.00692 / 0.000 | 0.00655 / 0.000 |
| λ=0,25 | 0.00000 / 2.000 | 0.01689 / 0.167 | 0.00691 / 1.000 | 0.00297 / 1.667 |
| λ=0,5 | 0.00000 / 3.333 | 0.01645 / 0.500 | 0.01232 / 2.833 | 0.00296 / 2.833 |
| λ=1 | 0.00000 / 4.500 | 0.01653 / 2.000 | 0.00120 / 3.500 | 0.00000 / 3.500 |
| Order random | 0.00000 / 3.333 | 0.01645 / 0.500 | 0.01232 / 2.833 | 0.00296 / 2.833 |
| Order adversarial | 0.00000 / 3.333 | 0.01646 / 0.667 | 0.01232 / 2.833 | 0.00296 / 2.667 |
| γ=0 | 0.00367 / 2.500 | 0.00565 / 1.000 | 0.00366 / 2.500 | 0.00337 / 2.333 |
| γ=1 | 0.00000 / 3.667 | 0.01834 / 0.667 | 0.00618 / 2.500 | 0.00589 / 2.167 |
| Oracle gated | 0.00000 / 3.833 | 0.01641 / 1.167 | 0.00704 / 2.667 | 0.00668 / 3.167 |
| H=2 (8 block) | 0.00000 / 0.333 | 0.00381 / 0.000 | 0.00303 / 0.667 | 0.00000 / 0.333 |
| H=3 (8 block) | 0.00000 / 0.667 | 0.00381 / 0.000 | 0.00303 / 0.667 | 0.00000 / 0.333 |

`λ=0` làm primary spill bằng 0 theo định nghĩa đối chứng; tăng λ không đơn điệu theo mọi endpoint. Thứ tự order flow ảnh hưởng cả chọn giao dịch và tranh chấp trượt giá; trong lát cắt này số trung bình nhiều ô bằng nhau sau làm tròn. `γ_arb`, oracle gated và `H=3` thay kết quả ở lát cắt nhỏ, không có suy luận p-value. Không gọi H=3 là kiểm tra nghiệm toàn cục.

![Fig 4: Độ nhạy](artifacts/gate2/figures/fig4_sensitivity_ablations.png)

Stress lịch sử chỉ dùng 120 block trong mỗi cửa sổ, từ [historical_stress_runs.csv](artifacts/gate2/historical_stress_runs.csv). Base fee là trung bình gwei, gap là trung bình sai số tuyệt đối. `N/A` nghĩa là không có giao dịch nào làm mẫu số revert. Bảng giữ sáu chữ số.

| Cửa sổ | M | Base quan sát gwei | Base mô phỏng gwei | Gap gwei | Gửi lệnh | Revert | Spill B |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2022-11 | M0 | 158.585706 | 159.339795 | 0.754090 | 0.012500 | 0.000000 | 1 |
| 2022-11 | M1 | 158.585706 | 158.585706 | 0.000000 | 0.000000 | N/A | 0 |
| 2022-11 | M2 | 158.585706 | 158.585706 | 0.000000 | 0.000000 | N/A | 0 |
| 2022-11 | M3 | 158.585706 | 158.585706 | 0.000000 | 0.000000 | N/A | 0 |
| 2024-08 | M0 | 456.192697 | 456.192697 | 0.000000 | 0.000000 | N/A | 1 |
| 2024-08 | M1 | 456.192697 | 456.192697 | 0.000000 | 0.000000 | N/A | 1 |
| 2024-08 | M2 | 456.192697 | 456.192697 | 0.000000 | 0.000000 | N/A | 1 |
| 2024-08 | M3 | 456.192697 | 456.192697 | 0.000000 | 0.000000 | N/A | 1 |

Ở 11/2022, M0 nộp lệnh `0,012500`, base fee quan sát `158,585706` gwei và gap `0,754090` gwei; M1–M3 không nộp. Ở 08/2024, tất cả cơ chế nộp `0,000000` nhưng `spillover B=1` ở cả bốn đường. Đây không thể là bán tháo thanh lý trong mô hình: trace [historical_block_traces.csv](artifacts/gate2/historical_block_traces.csv) cho thấy quỹ đạo giá ngoại sinh có nhịp hồi và oracle `λ=0,5` chậm một block, nên nó có thể thấp hơn oracle tức thời `λ=0`. Đường đối chứng hồi phục khỏi ngưỡng trước đường xử lý; hiện tượng trễ giá cũng có thể đóng góp vào H1 có nhịp hồi. Do đó `causal_b_spillover_count` là attribution của **kênh oracle mô hình**, không thuần hiệu ứng thanh lý. Gap base fee 0 chỉ có nghĩa chuỗi mô phỏng trùng chuỗi quan sát trong nhánh không giao dịch, không chứng minh mô hình dự báo gas.

![Fig 5: Stress lịch sử](artifacts/gate2/figures/fig5_historical_stress_windows.png)

## 5. Bằng chứng thực thi EVM local và gas

[Gas CSV](artifacts/gate3/gas_benchmark.csv) và [tóm tắt JSON](artifacts/gate3/gas_benchmark_summary.json) chứa **188 giao dịch đã mine** trên Hardhat local, `receipt.gasUsed` thực, không dùng `estimateGas`. Bảng là 17 giao dịch so sánh, gồm thành công lần 1/lần 2 trong cùng block, write-off, revert do trượt giá và M1 hết cap. Δ và % lấy theo fixture M0 cùng hành động; `N/A` là không có đối chứng tương ứng.

| M | Hành động | receipt.gasUsed | Δ so M0 | % so M0 |
| --- | --- | --- | --- | --- |
| M0 | success_cold | 161159 | 0 | 0.00 |
| M0 | success_warm | 126971 | 0 | 0.00 |
| M0 | revert_slippage | 92864 | 0 | 0.00 |
| M0 | success_writeoff | 171546 | 0 | 0.00 |
| M1 | success_cold | 231273 | 70114 | 43.51 |
| M1 | success_warm | 139034 | 12063 | 9.50 |
| M1 | revert_slippage | 111678 | 18814 | 20.26 |
| M1 | success_writeoff | 241660 | 70114 | 40.87 |
| M2 | success_cold | 168048 | 6889 | 4.27 |
| M2 | success_warm | 133860 | 6889 | 5.43 |
| M2 | revert_slippage | 99753 | 6889 | 7.42 |
| M2 | success_writeoff | 178435 | 6889 | 4.02 |
| M3 | success_cold | 185992 | 24833 | 15.41 |
| M3 | success_warm | 134704 | 7733 | 6.09 |
| M3 | revert_slippage | 92864 | 0 | 0.00 |
| M3 | success_writeoff | 171557 | 11 | 0.01 |
| M1 | revert_cap_exhausted | 54168 | N/A | N/A |

Để tránh coi gas setup là gas thanh lý, tổng `gasUsed` theo fixture/đối tượng trả từ trường `lifecycle_gas_by_mode_phase_payer` của JSON được tách dưới đây. `success_pair` gồm hai giao dịch thanh lý và các bước dựng fixture; `writeoff` là fixture khác. Chi phí `protocol_admin` không được chia cho hai giao dịch để làm phép so sánh đơn lệnh.

| M | Fixture | Admin gas | Liquidator gas |
| --- | --- | --- | --- |
| M0 | success_pair | 4532554 | 473750 |
| M0 | writeoff | 4363908 | 264302 |
| M1 | success_pair | 4532566 | 574741 |
| M1 | writeoff | 4363920 | 334416 |
| M2 | success_pair | 4532566 | 494417 |
| M2 | writeoff | 4363920 | 271191 |
| M3 | success_pair | 4532566 | 506316 |
| M3 | writeoff | 4363920 | 264313 |
| M1 | cap_exhausted | 4409692 | 378209 |

Tên `success_warm` trong fixture chỉ là nhãn cho **giao dịch thứ hai cùng block**. Theo EIP-2929, access warmth **reset ở mỗi giao dịch**; tiết kiệm gas quan sát được chủ yếu từ `SSTORE` ghi **nonzero-to-nonzero** và đường thực thi khác, không có bộ nhớ warm xuyên giao dịch. `protocol_admin` trả triển khai, mint, setup, cập nhật oracle và tạo vị thế; `liquidator` trả approval và mọi lệnh thanh lý, kể cả revert.

Gate 2 dùng giả định đồng nhất `210000` gas/lệnh thành công và `90000` gas/revert; receipt thành công đầu block M0/M1/M2/M3 lần lượt `161159/231273/168048/185992`, tức M1 cao hơn M0 `43,51%`, M3 cao hơn `15,41%`. Vì thế giả định đồng nhất bỏ qua bất lợi tương đối về chi phí on-chain của M1 và M3 trong bytecode mẫu, dù 210000 cao hơn chi phí tuyệt đối M0. Thay gas đo được vào phép tính **minh họa một vị thế** của Gate 2 cho ngưỡng base fee hòa vốn lần lượt `105,0 / 70,1 / 100,3 / 89,7 gwei` (M0–M3, ETH nghiên cứu 100 USD, tip 10 gwei); đây không phải lợi nhuận thực của 188 giao dịch và không phải mô phỏng lại SPE. Contract mô phỏng một tài sản thế chấp mỗi vị thế, không tái hiện đầy đủ tương tác đa tài sản Gate 2.

## 6. Giới hạn và khả năng tái kiểm chứng

Các nhận định được gắn đúng nguồn và giới hạn trong [ma trận C01–C16](docs/CLAIMS_EVIDENCE_LIMITS.md). [Mô hình tin cậy](docs/TRUST_MODEL.md) mô tả quyền owner, mock token, dữ liệu proxy, biên bảo mật và độ phức tạp. Gate 3 là **nguyên mẫu học thuật kiểm toán cục bộ; KHÔNG sẵn sàng mainnet hoặc tiền thật**. Hash trong [Gate 2 manifest](artifacts/gate2/gate2_manifest.json), [Gate 3 manifest](artifacts/gate3/gate3_manifest.json) và [data manifest](data/manifest.json) cho phép đối chiếu offline với snapshot cục bộ; chứng thực nội dung bên thứ ba tại nguồn là một bước riêng.
