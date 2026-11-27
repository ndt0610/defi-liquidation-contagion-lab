# GATE 2B — Giao thức thực nghiệm v1.0 (FROZEN)

**Trạng thái: v1.0 (FROZEN), đã duyệt trước khi chạy Gate 2B.** Soạn ngày 27/11/2026 từ mốc Gate 1 `c237f5a`. Tài liệu này tiền đăng ký thiết kế; **chưa chạy Dev, Held-out hay stress lịch sử, chưa có `frozen_config.json` và chưa có kết luận thực nghiệm**. Hai tệp Gate 1 `docs/MATH_SPEC.md` và `data/manifest.json` không được sửa để tối ưu kết quả. [Benchmark Gate 2A-rev](../scripts/benchmark_gate2arev_result.json) chỉ dùng toy tổng hợp để xét tính khả thi, không phải kết quả khoa học.

## 1. Câu hỏi, giả thuyết và phạm vi khẳng định

Câu hỏi: dưới cú sốc giá, giới hạn thanh khoản CPMM và gas nền, các cơ chế `M1` (cap), `M2` (bonus theo HF), `M3` (phí quyền thanh lý trả về quỹ riêng) dịch chuyển quan hệ giữa nợ xấu ròng, số vị thế Protocol B mới mất an toàn qua kênh oracle, tác động giá do thanh lý và chi phí gas như thế nào so với `M0` (bonus cố định)? Dấu tác động **không được giả định trước**. Với mỗi `Mk`, xét hai phía `H0: phân phối sai khác ghép cặp Mk−M0 có vị trí 0` và `H1: khác 0` cho từng thước đo chính. Giá trị thấp hơn là thuận lợi ở cả bốn thước đo, nhưng bất kỳ lợi ích đơn lẻ nào cũng phải đặt cạnh các thước đo còn lại. Nếu phương án thay thế thua `M0` hoặc chỉ đổi một loại rủi ro lấy loại khác, giữ nguyên cấu hình khóa và báo cáo đầy đủ kết quả âm tính. Không chọn lại tham số sau khi mở Held-out.

Đây là suy luận **bên trong mô hình giả lập**. Đối chứng `λ=0` xác định đóng góp của kênh oracle trong mô hình, không chứng minh nhân quả ngoài đời. Dữ liệu CEX/USDT và block headers chỉ là nền cú sốc; độ sâu CPMM, ví liquidator, danh mục vay và oracle là giả định nghiên cứu.

## 2. Đơn vị kịch bản và đường đi sinh dữ liệu

Một *scenario instance* là một danh mục vay, hai bể, quỹ đạo giá/gas và seed order-flow cố định. Mọi cơ chế và đối chứng `λ=0` được chạy ghép cặp trên cùng instance. Một instance là **một** đơn vị thống kê; các block của nó không phải các quan sát độc lập. Các instance khác nhau dùng seed độc lập từ 64 bit đầu SHA-256 của chuỗi UTF-8 `gate2-v1|<split>|<family>|<index>`; bộ sinh ngẫu nhiên `numpy.random.Generator(PCG64(seed))`, NumPy đúng bản khóa Gate 1. Chỉ danh mục và các nhiễu quy định dưới đây dùng RNG; không đổi thứ tự lấy số ngẫu nhiên sau khi xem kết quả. Các seed được sinh từ nhãn và chỉ số, không phải đổi seed để tạo “họ Held-out”.

**Quy mô và đơn vị cố định:** `T=20` block tổng hợp, 12 vị thế (6 A, 6 B). Trong mỗi giao thức, ba vị thế ETH có `q=1 ETH`, ba vị thế WBTC_PROXY có `q=0.5 WBTC_PROXY`; gán luân phiên theo `position_id` tăng dần. Giá đầu kỳ nghiên cứu `P_ETH,0=100`, `P_WBTC_PROXY,0=200`, nợ từng vị thế bằng `q*P_asset,0*LT_protocol / HF_target`. Theo thứ tự ID, `HF_target_A=(.93,.97,1.01,1.03,1.06,1.10)` và `HF_target_B=(.98,1.005,1.015,1.03,1.06,1.10)`. Các giá trị HF có thể bị cú sốc đầu tiên thay đổi; chúng là HF tại giá khởi tạo. Stablecoin người thanh lý `100000` mỗi ví, ETH để trả gas `10` mỗi ví; chi phí hoạt động giả định `0.01` và `0.02 USD` cho hai người. Cấu hình giao thức, CPMM, thanh lý và write-off theo `MATH_SPEC.md`.

Bể cơ sở `ETH: (X,Y)=(100,10000)`, `WBTC_PROXY: (50,10000)`, `phi=.003`. Khởi tạo `base_fee_0=20 gwei`, `gas_limit=30,000,000`, `K=2`, `gas_success=210000`, `gas_revert=90000`, `λ_A,ETH=λ_A,WBTC=λ_B,ETH=λ_B,WBTC=.5`, `γ_arb=.5`, `theta_dev=0`, `heartbeat=1`, order `tip_desc`, `H=2`, `candidate_limit=1`, bid tiers `(10,40) gwei`. Với mọi hành động gửi giao dịch, `max_fee_wei = base_fee_t + bid_tip_wei` theo base fee quan sát lúc chọn hành động; tip hiệu dụng sau đó vẫn tuân quy tắc Gate 1. Hai liquidator có thể cùng được đưa vào block khi còn gas: mức tip xác định thứ tự, giao dịch thứ hai chịu trượt giá tuần tự hoặc revert có tốn gas. Khi gas nền chiếm gần gas limit, sức chứa thực tự co còn một hoặc không có giao dịch. Không tự ý tăng action grid sau khi mở Held-out.

**Kiểm tra số học trước Dev:** Với một vị thế A, `q=1 ETH`, `HF_target=.93`, `P_ETH=100`, nợ `D=100×.825/.93=88.70967742`; close factor `.5` cho `repay=44.35483871`, bonus `.05` cho `seized=.46572581 ETH`. Bể ETH cơ sở với phí `.003` trả `quote=46.21825830`, lãi gộp `1.86341959 USD`. Gas thành công `210000×(20+10) gwei×100/1e9=.63 USD` ở bid thấp, hoặc `1.26 USD` ở bid cao; sau chi phí hoạt động L1 `.01 USD`, lãi đơn lẻ tương ứng `1.22341959` và `.59341959 USD`, đều dương. Khi base fee lên khoảng `80 gwei`, bid thấp tốn `1.89 USD` và lãi đơn lẻ trước chi phí hoạt động chuyển âm; quỹ đạo H2 với tải nền cao vì vậy có thể tạo áp lực rút lui. Đây là phép tính một giao dịch trước cạnh tranh và biến động giá, không phải kết quả Dev.

### 2.1. Dev — 12 instance, một họ đơn pha

`N_dev=12`, `i=0..11`; giá `P_ETH,t=100*(1-d_i*t/19)` với `d_i∈(.08,.12,.16)` tuần hoàn theo `i mod 3`. `P_WBTC,t=200*(1-.7*d_i*t/19)`. Tải gas nền cố định trong từng instance là `14,000,000 + 500,000*(i mod 3)`, giữ dưới `gas_limit`. Bể dùng quy mô cơ sở. Với mỗi protocol, RNG tạo **một hoán vị sáu giá trị HF_target** rồi gán lần lượt cho sáu `position_id` tăng dần; asset của từng ID vẫn luân phiên như trên. Không dùng dữ liệu lịch sử hoặc họ Held-out để chọn cấu hình.

### 2.2. Held-out tổng hợp — 24 instance, ba họ khác Dev

`N_heldout=24`, mỗi họ tám instance `i=0..7`. Tất cả có `T=20`, cùng quy mô danh mục, chỉ khác họ đường đi. Tham số biến thiên theo `i` đã được xác định trước; không chọn lại sau Dev.

| Họ | Giá và thanh khoản | Gas nền |
| --- | --- | --- |
| H1 — sập, hồi giả, sập tiếp | Đặt `s_i=.8+.4*(i+.5)/8`. Tỷ lệ giảm ETH đi qua các mốc `(t,drop)=(0,0),(6,.14s_i),(9,.08s_i),(19,.26s_i)`, nội suy **chỉ trong khâu sinh quỹ đạo tổng hợp** giữa các mốc; BTC_PROXY dùng `0.8*drop`. Với mỗi asset, `P_t=P_base,t*exp(Σ_{k=1}^t clip(.002η_k,-.02,.02))`, `η_k` là mẫu Student-t bậc tự do 3 độc lập từ RNG của instance, lấy các mẫu ETH trước BTC_PROXY; tại `t=0` nhiễu bằng 0. Đây là nhiễu đuôi dày đã giới hạn để bảo đảm giá dương. Bể cơ sở. | `15,000,000 + 250,000*(i mod 4)`. |
| H2 — rút thanh khoản và nghẽn | Giá đơn pha giảm ETH `12%`, BTC_PROXY `9%` trong 20 block. Nhân **cả X lẫn Y** của hai bể với `.25` nếu i chẵn, `.40` nếu i lẻ, giữ nguyên spot khởi tạo. | `27,000,000 + 500,000*(i mod 3)`; gas mô hình cộng thêm nhưng không quá gas limit. |
| H3 — sốc chéo tài sản lệch pha | ETH giảm `15%` từ block 3 tới 19; BTC_PROXY giảm `18%` từ block 5 tới 19 nếu i chẵn, từ block 3 nếu i lẻ. Trước mốc bắt đầu, giá giữ nguyên; sau đó giảm tuyến tính. Bể cơ sở. | `15,000,000 + 250,000*(i mod 4)`. |

Ánh xạ mốc tổng hợp được tính trước toàn bộ đường giá; việc mô phỏng block `t` chỉ nhận giá `t`, không nhìn tương lai. Định nghĩa “độc lập” ở đây là seed tạo instance độc lập, **không** có nghĩa 24 đường đi thuộc một phân phối thị trường thật.

### 2.3. Stress nền lịch sử — mô tả, không chọn tham số

Hai tháng trong `data/manifest.json` là **nhánh Held-out**, chỉ dùng sau khi khóa `frozen_config.json`. Bản benchmark hiện tại loại trừ việc chạy cả 300 block như một lựa chọn trong ngân sách 5–15 phút. Tiền đăng ký **120 block liên tiếp**, từ `center_block−60` đến `center_block+59`, của mỗi cửa sổ 300 block đã khóa. Không chọn lại cửa sổ theo nợ xấu hay đường giá mô hình. Chỉ báo cáo đây là lát cắt khoảng 24 phút của cửa sổ gốc, không gọi là “replay toàn bộ cú sốc”. Chạy bốn cơ chế đã khóa, `H=2`, và đường `λ=0` tương ứng để tính spillover trong mô hình; panel này chỉ phân tích mô tả, không thêm p-value vào họ Holm.

Với mỗi block timestamp `s` (giây UTC), giá CEX của tài sản `a` là `close` của cây nến 5 phút cuối cùng thỏa `close_time_ms <= 1000*s`. Đây là hàm bậc thang nhân quả; **không** dùng close của nến đang mở hay nội suy hai phía. Nếu không có nến đã đóng, hoặc nến gần nhất cách quá 300 giây, ghi thiếu và dừng panel đó, không lấp bằng nến tương lai. Dùng giá tương đối `P_model,a,t=P_model,a,0*(CEX_close_a,t/CEX_close_a,0)` để BTC/ETH CEX/USDT chỉ đóng vai quỹ đạo cú sốc trên đơn vị nghiên cứu. `base_fee` quan sát của block đầu là giá khởi tạo; các block sau dùng công thức nội sinh Gate 1. Tải gas nền dùng `min(gasUsed_observed, gasLimit_observed)`; đây là **proxy sức ép mạng**, có thể bao hàm giao dịch thanh lý thật ngoài dữ liệu và không tái hiện chính xác phí của block lịch sử. `K=2` là trần số giao dịch mô hình, không phải hai suất được bảo đảm: nếu `gasLimit_observed−background_gas` hẹp thì sức chứa tự co còn 1 hoặc 0 theo quy tắc kiểm tra gas Gate 1. Ghi sai khác giữa base fee mô phỏng và quan sát, không sửa công thức để khớp.

## 3. Lưới cơ chế và chọn cấu hình Dev

`M0` cố định theo Gate 1, không hiệu chỉnh. Lưới nhỏ, không mở rộng sau khi xem Dev:

| Cơ chế | Ứng viên theo thứ tự ID tăng dần | Số |
| --- | --- | ---: |
| M1 | `cap_fraction ∈ {0.0025,0.005,0.01}` của X đầu block cho từng asset | 3 |
| M2 | `(b_min,k,b_max) ∈ {(.02,.10,.08),(.02,.20,.10),(.03,.10,.08),(.03,.20,.10)}` | 4 |
| M3 | `alpha ∈ {.10,.25,.40}` của thặng dư trước gas, trả quỹ đúng protocol | 3 |

Tổng `11` cấu hình gồm `M0`; mỗi cấu hình chạy trên **cùng 12 instance Dev**, cùng seed. Với mỗi scenario và candidate, tính `d=realizable_bad_debt_net_total / total_initial_debt` và `s=causal_b_spillover_count / 6`. `s` yêu cầu một đường đối chứng cùng cơ chế với `λ=0`; chỉ đếm B mới eligible **trước thực thi** trong đường có λ baseline mà đường `λ=0` không eligible tại cùng block; mỗi vị thế B chỉ đếm **một lần đầu** trong cả scenario. Endpoint này gồm B mới mất an toàn hoặc bị đẩy mất an toàn **sớm hơn** so với đối chứng, không chỉ các ca phát sinh thuần trên toàn đường. Điểm duy nhất tiền cam kết `J(c)=.5*mean_dev(d)+.5*mean_dev(s)`. Trong từng cơ chế, chọn `argmin J`. Nếu chênh lệch `<=1e−12`, chọn candidate có ID nhỏ nhất; không chọn lại vì kết quả Held-out. Cơ chế thay thế vẫn được giữ và báo cáo dù Dev thua M0. Không tính score khi bất kỳ instance Dev cần thiết nào `unsolved`; khi đó Gate 2B dừng, sửa lỗi/hiệu năng có kiểm toán riêng trước khi chạy tiếp.

Xuất **mọi** điểm Dev (`M0` và toàn lưới), kể cả điểm bị trội, trên đồ thị và CSV hai trục `(mean d, mean s)`. Một điểm thuộc Pareto frontier khi không có điểm khác thấp hơn hoặc bằng ở cả hai trục và thấp hơn nghiêm ngặt (`>1e−12`) ở ít nhất một trục. Cấu hình được chọn bằng `J`, **không** chọn bằng cách nhìn hình. Khóa `artifacts/frozen_config.json` chứa candidate ID và toàn tham số M1–M3, seed thuật toán, phiên bản code, hash MATH_SPEC/manifest và hash nội dung JSON; SHA-256 được lưu trong tệp sidecar `frozen_config.json.sha256` để tránh tự tham chiếu.

## 4. Thước đo, ablation và chẩn đoán

### 4.1. Bốn primary endpoints, chiều thuận lợi là giảm

1. `net_bad_debt_ratio`: `realizable_bad_debt_net_total / total_initial_debt`, theo Gate 1, không bù quỹ A qua B.
2. `causal_b_spillover_count`: số **ID B riêng biệt** mới có `HF<1` ở đường λ baseline nhưng không ở đường λ=0 của cùng cơ chế/instance tại **cùng block**, so trước thực thi; gắn nhãn **model-attributable**, không khẳng định nhân quả thực tế. Nếu cùng ID xuất hiện nhiều block chỉ đếm một. Chỉ số này bao gồm B **mới hoặc bị đẩy sớm** sang `HF<1`; B sau đó cũng mất an toàn trên đường đối chứng vẫn thuộc primary. Vì hai đường có thể diễn tiến khác nhau sau thanh lý, nhãn “bị đẩy sớm” chỉ áp dụng khi đối chứng thực sự mất an toàn ở block muộn hơn; các lệch thời điểm khác cũng được primary đếm và phải diễn giải theo vết block.
3. `peak_endogenous_drawdown`: `max_{t,a} max(0,1−P_post_liq[a,t]/P_pre_liq[a,t])`, trong đó `P_pre_liq` là spot của bể ngay trước giao dịch thanh lý đầu tiên ở block `t`, `P_post_liq` là spot Gate 1 trước arbitrage. Như vậy giá ngoại sinh/arbitrage không bị nhầm thành sụt giá *trong block do thanh lý*. Thước đo này không bắt toàn bộ tác động tích lũy nhiều block, nên đường giá tích lũy là chẩn đoán phụ.
4. `proposer_tip_plus_burned_usd`: tổng theo block `(Δpriority_tip_proposer_wei+Δbase_fee_burned_wei)*P_ext,ETH,t/1e18`. Báo cáo hai thành phần riêng và `protocol_rebate[p]` riêng; **base fee bị đốt là chi phí gas, không phải rent chảy sang proposer**. Endpoint USD này không trừ rebate.

### 4.2. Secondary/diagnostic, không đưa vào họ p-value chính

`gross_bad_debt_ratio`, `oracle_shortfall_ratio`, `borrower_residual_equity_ratio` (mark-to-market cuối kỳ `Σ_j max(0,Σ_a qP_oracle−D)/initial_collateral_value`, không phải tiền mặt đã thực hiện), `cascade_amplification` (`N/A` nếu mẫu số 0), `revert_rate` (reverts / included), `unsolved_rate` (unsolved policy calls / attempted calls), `degenerate_rate` (subgame certificates flagged / all certificates), `strict_excess_b_breach_count` (số ID B từng có `HF<1` ở ít nhất một block của đường λ baseline nhưng **chưa bao giờ** có `HF<1` trong toàn đường λ=0 ghép cặp), gas burned, tip, rebate A/B, tổng số block và số vị thế B eligible theo từng block. **Mọi CSV scenario×mechanism**, kể cả thất bại, phải có `unsolved_rate` và `degenerate_rate`, không lọc bỏ dòng thất bại. Tỷ lệ 0/0 được ghi `N/A`, không ghi 0.

Nếu bất kỳ đường confirmatory Held-out nào `unsolved`, giữ toàn bộ bản ghi lỗi và **không đưa ra suy luận Holm confirmatory** từ tập completers; chỉ báo cáo mô tả và yêu cầu kiểm toán solver. Degenerate không tự động vô hiệu hóa kết quả, nhưng kết luận phải nêu độ nhạy với quy tắc chọn nghiệm nếu tỷ lệ >0. Không dùng một khối 300 block làm 300 mẫu độc lập.

### 4.3. Ma trận độ nhạy tiền định, mô tả ngoài họ Holm

Chỉ sau khi khóa M1–M3, dùng lát cắt cố định của Held-out tổng hợp: `i∈{0,4}` trong mỗi họ (6 scenario). Chạy đủ bốn cơ chế trên cùng instance với `λ∈{0,.25,.5,1}` (baseline `.5`), `order_flow∈{tip_desc,random,adversarial}`, `γ_arb∈{0,.5,1}`, và một nhánh oracle gated `theta_dev=.02, heartbeat=5`. Thay **một trục mỗi lần**, không tạo tích Descartes của toàn ma trận. `H=3` chỉ trên `i=0` của mỗi họ, **8 block đầu** và cùng 4 cơ chế; so với H=2 trên cùng lát cắt. Không dùng kết quả sensitivity để sửa cấu hình chính hay mở thêm primary tests.

## 5. Suy luận thống kê tiền đăng ký

Confirmatory inference chỉ trên **24 scenario Held-out tổng hợp gộp ba họ**, không trên Dev, từng họ con, historical panel hay sensitivity. Có `3` so sánh (`M1−M0`, `M2−M0`, `M3−M0`) × `4` primary endpoints = **`m=12` giả thuyết** trong một họ Holm-Bonferroni, hai phía, `α=.05`. Mọi khác biệt được ghép theo scenario ID. Wilcoxon signed-rank dùng `zero_method="pratt"`, `alternative="two-sided"`; cố định phiên bản SciPy của Gate 1. Nếu cả 24 hiệu số đều bằng 0, định nghĩa `p=1`, hiệu số 0 và ghi nhãn all-zero. Các ties/zero khác được giữ theo Pratt; không bỏ scenario vì hiệu số 0. Sắp p tăng dần, nhân lần lượt với `12,11,…,1`, lấy cực đại tích lũy và chặn ở 1 để có adjusted p. Không thực hiện kiểm định primary nếu điều kiện hoàn chỉnh solver ở §4.2 thất bại.

Báo cáo hiệu ứng là **trung bình sai khác ghép cặp** và CI 95% paired percentile bootstrap, **phân tầng theo H1/H2/H3** để giữ 8 instance mỗi họ trong mỗi lần lấy mẫu (2000 lần, cùng chỉ số resample cho mọi cơ chế ở endpoint đó), seed 64 bit đầu SHA-256 của `gate2-v1|bootstrap|<endpoint>`. Wilcoxon kiểm định vị trí của sai khác theo signed ranks, còn CI bootstrap diễn tả **trung bình**; chúng không có cùng estimand và không dùng CI này để thay kết luận Holm. Báo cáo thêm median sai khác và tỷ lệ scenario tốt hơn/xấu hơn/hòa. Không coi p-value nhỏ là bằng chứng thống trị Pareto; đánh giá hai trục nợ xấu/spillover cùng hiệu ứng và CI.

## 6. Micro-benchmark toy 12 vị thế và cổng hiệu năng

[Script Gate 2A-rev](../scripts/benchmark_gate2arev.py) và [JSON số đo](../scripts/benchmark_gate2arev_result.json) chỉ sinh toy, không đọc giá/block lịch sử hoặc các instance Dev/Held-out. Máy Windows, Python 3.12.10, 8 CPU logic. Toy có 12 vị thế, bể cơ sở, `K=2`, `base_fee_0=20 gwei`, hai bid `(10,40) gwei`, `candidate_limit=1`. Mỗi ô hoàn thành toàn bộ T block; `degenerate_rate` tính trên subgame certificate và `unsolved_rate` trên policy call. Ba ô đo tuần tự một tiến trình:

| H | T | Giây đo | Giây/block | Nodes/call TB | Degenerate / unsolved |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 2 | 20 | .185 | .00923 | 6.95 | 0 / 0 |
| 2 | 120 | .345 | .00287 | 2.83 | 0 / 0 |
| 3 | 8 | .925 | .11557 | 80.13 | 0 / 0 |

Lô toy khác gồm 8 scenario độc lập, mỗi scenario H=2, T=20 và seed riêng: 1 worker mất `2.568 s`; 4 worker mất `1.736 s`, speedup quan sát `1.48×` kể cả chi phí khởi tạo tiến trình Windows. Các trường kết quả và SHA-256 của toàn dấu vết hành động, receipt, payoff, nợ và gas **trùng từng bit** giữa hai cách chạy; thứ tự trả về theo scenario ID. Thời gian chạy tất nhiên không phải trường cần trùng bit.

Kế hoạch Gate 2B có `(12×11+24×4)×20×2=9,120` block H=2 cho Dev + Held-out và đối chứng; sensitivity `6×4×20×8=3,840`; panel lịch sử `2×4×120×2=1,920`; lát cắt H=3 có `3×4×8=96`. Tổng **14,880 block H=2 + 96 block H=3**. Dùng tốc độ toy H=2 T20 (chậm hơn trung bình T120) và H=3 T8 cho mọi block, ngoại suy tuần tự `14,880×.00923 + 96×.11557 ≈ 148 s` (2.5 phút). Dùng cổng bảo thủ đã định trước H=2 `.04 s/block` và H=3 `.5 s/block` cho `643.2 s` (10.7 phút), vẫn dưới 15 phút. Song song có thể giảm wall time, nhưng không dùng speedup `1.48×` để bảo đảm thời hạn: cấu hình M1–M3, họ Held-out và gas lịch sử có thể đổi số node/call. Báo thời gian thực mỗi nhánh Gate 2B và dừng để kiểm toán nếu một nhánh vượt ngân sách thay vì cắt scenario hoặc kiểm định.

**Cổng trước Gate 2B:** Benchmark và đối chiếu nghiệm Gate 1 đã đạt điều kiện kỹ thuật trên toy; bản `v1.0-rc` này vẫn cần được duyệt thành `v1.0` trước khi chạy Dev, khóa cấu hình hoặc mở Held-out. Nếu thời gian thực Gate 2B vượt 15 phút, xin duyệt thay đổi phạm vi bằng một bản sửa giao thức riêng; không tự giảm số mẫu hay bỏ kết quả.

## 7. Phản biện và điều kiện khóa bản thảo

1. Primary “drawdown nội sinh” phải dùng **spot trước/sau thanh lý cùng block**; lấy `P_dex/P_ext` sẽ trộn cú sốc ngoài, arbitrage trễ và bán tháo. Có thể tính từ trạng thái ngay trước và `post_liq_spot` ngay sau bằng harness Gate 2B, không sửa lõi Gate 1.
2. Base fee lịch sử không được ép giống đường mô phỏng sau block đầu; `gasUsed` quan sát chỉ làm proxy background. Giá nến `5m` có độ trễ quan sát thực, và cửa sổ 120 block không đại diện toàn bộ cú sốc 300 block.
3. Đối chứng `λ=0` làm tăng số lần chạy khoảng gấp đôi cho endpoint spillover. `unsolved` không được xóa khỏi CSV để giữ hình thức ghép cặp; có `unsolved` thì kết luận confirmatory bị hoãn.
4. `M3` trực tiếp cộng quỹ reserve giảm nợ xấu ròng theo định nghĩa; cần cùng lúc trình bày **gross debt, tỷ lệ tham gia, gas và rebate** để người đọc thấy nguồn lợi ích và chi phí. Không suy diễn M3 “xử lý hết rủi ro”.
5. H=3 và các nhánh sensitivity vẫn là rủi ro thời gian do số node phụ thuộc trạng thái; §6 cho thấy toy đã qua cổng, chưa bảo đảm cận trên cho mọi scenario. Chỉ khi bản thảo này được duyệt mới chạy Dev, tạo `frozen_config.json`, rồi mở Held-out một lần.
