# Gate 0 — Rà soát thiết kế mô hình rủi ro thanh lý DeFi

Ngày rà soát: 27/11/2026. Trạng thái: **đã hoàn tất khảo sát và phản biện; đặc tả dưới đây là bản đề xuất v1.0 để triển khai Gate 1**. Chưa viết mã mô phỏng, chưa hiệu chỉnh tham số hoặc chạy thực nghiệm.

## 1. Phạm vi đã xác định

Hai văn bản đính kèm là **đề xuất của Gemini** cho quy trình và mô hình, không phải bằng chứng về hành vi thực tế của Aave, Compound, Ethereum hoặc dữ liệu. Tệp thứ nhất nhắc “12 bài học” và “6 giai đoạn” nhưng không cung cấp danh sách 12 bài học; bảng của chính tệp đó lại liệt kê Gate 0 đến Gate 6, tức **7 gate**. Vì thế tài liệu này chỉ xác nhận những gì thực sự có trong tệp, không nhận đã nắm một bộ quy tắc chưa được cung cấp. Chọn mô hình nghiên cứu gồm hai giao thức giả lập cùng chịu cú sốc thị trường, hai tài sản thế chấp ETH/BTC, hai bể CPMM và tập liquidator cạnh tranh. Smart contract Hardhat là tầng đối chứng tùy chọn ở Gate 3; không dùng kết quả của nó để sửa tham số đã khóa trong Gate 2.

Gọi Protocol A là **mô hình lấy cảm hứng từ Aave v3**, Protocol B là **mô hình lấy cảm hứng từ Compound v2**. Không gắn nhãn Protocol B là Compound III: [Compound III thanh lý bằng `absorb` dùng dự trữ của giao thức](https://docs.compound.finance/liquidation/), khác cơ chế liquidator trả nợ và nhận collateral của [Compound v2](https://docs.compound.finance/v2/ctokens/). Những giá trị `LT=0.825/0.75`, bonus `5%/8%`, close factor `50%` trong bản đề xuất là **tham số giả định**; chỉ gọi là tham số lịch sử của một deployment khi có địa chỉ thị trường, block và nguồn cấu hình tương ứng. [Aave hiện mô tả close factor 50% hoặc 100% tùy HF và giá trị vị thế](https://aave.com/help/borrowing/liquidations).

## 2. Kiểm tra môi trường Windows

| Hạng mục | Kết quả quan sát | Kết luận |
| --- | --- | --- |
| Python | `python` 3.12.10; `py` mặc định 3.14.2 | Gate 1 phải gọi đích danh Python 3.12 khi tạo `.venv`. |
| Node, npm, Git | Node 24.19.0; npm 11.17.0; Git 2.52.0.windows.1 | Đáp ứng [điều kiện Node >=22.13 của Hardhat 3](https://hardhat.org/docs/getting-started). |
| Python packages | NumPy 2.4.1, SciPy 1.17.1, Pandas 3.0.2, NetworkX 3.6.1, Pytest 9.1.1, Plotly 6.7.0, Streamlit 1.56.0 | Đã có trên Python hiện tại; `python -m pip check` báo không có dependency hỏng. Chưa có `.venv` riêng cho dự án. |
| npm registry | `npm view hardhat version` trả 3.23.0; OpenZeppelin Contracts 5.6.1 | Truy cập registry được; chưa cài hoặc chạy Hardhat local. |

## 3. Nguồn dữ liệu: kết quả thử thực tế

| Nguồn | Đã kiểm tra | Cách dùng đúng và giới hạn |
| --- | --- | --- |
| [Binance public data](https://github.com/binance/binance-public-data) | Các tệp `ETHUSDT-5m-2021-05.zip`, `ETHUSDT-5m-2022-11.zip`, `ETHUSDT-5m-2024-08.zip` và `BTCUSDT-5m-2022-11.zip` trả HTTP 200. Đã tải mẫu ETH 11/2022, 427.103 byte; SHA-256 `cf149e49a8b0152c9a13635cef7b61bfafa9180a38e47911f6c73e46e096d19d` khớp tệp `.CHECKSUM` của nhà phát hành. `WBTCUSDT-5m-2022-11.zip` trả 404. | ETHUSDT và BTCUSDT là **giá CEX/USDT**, không phải ETH/USDC hoặc WBTC/USDC trên AMM. BTCUSDT chỉ là proxy cho cú sốc WBTC; không dùng để tuyên bố có quan sát giá WBTC. Ghi URL, thời điểm truy xuất, checksum, đơn vị thời gian và điều khoản dữ liệu trong `DATA_CARD.md`. |
| [Ethereum JSON-RPC](https://ethereum.org/developers/docs/apis/json-rpc/) qua [PublicNode](https://ethereum.publicnode.com/) | `eth_getBlockByNumber(0xf42400,false)` trả block 16.000.000, timestamp `2022-11-18T22:51:47Z`, `baseFeePerGas=0x2976ca599`, `gasUsed=0x121cdff`. Truy vấn block 12.000.000 trả lỗi `pruned history unavailable`, earliest 15.500.000. | Lấy `baseFeePerGas`, `gasUsed`, `gasLimit` theo block cho các đợt sau 15,5 triệu nếu endpoint còn đáp ứng. Thử nghiệm này **chưa chứng minh** có thể tải chuỗi dài hoặc lấy lịch sử trước block 15,5 triệu từ endpoint này. Ghi lỗi/rate limit và phương án nguồn thay thế trước khi khóa dữ liệu. |

Không ghép `baseFee` EIP-1559 với cú sốc tháng 5/2021: [EIP-1559](https://eips.ethereum.org/EIPS/eip-1559) chưa có hiệu lực lúc đó. Có thể dùng giá tháng 5/2021 như cú sốc giá độc lập và **mô phỏng** chế độ phí hiện đại, với nhãn phản thực rõ ràng; không gọi đó là phí gas quan sát đồng thời.

## 4. Phản biện bắt buộc đối với thiết kế ban đầu

1. **Giá AMM không tự đổi Health Factor.** HF dùng giá từ oracle của từng giao thức, có quy tắc và độ trễ cập nhật riêng. Bán ETH trên bể giả lập chỉ lan sang Protocol B nếu đặc tả có kênh truyền từ giá giao dịch sang giá oracle hoặc giá thị trường tham chiếu. [Aave định nghĩa HF bằng collateral có trọng số chia cho nợ](https://aave.com/docs/aave-v3/markets/health-factor); [Chainlink mô tả cập nhật theo ngưỡng lệch và heartbeat](https://docs.chain.link/docs/historical-price-data). Phải chạy đối chứng `lambda_oracle=0` để định lượng phần lây nhiễm do kênh này tạo ra. Không dùng trực tiếp spot CPMM một block làm oracle thực của Aave/Compound.
2. **Priority fee không bảo đảm vị trí trong block.** EIP-1559 xác định tiền base fee bị đốt và tip về block producer; thứ tự chọn giao dịch là hành vi của proposer/builder, không phải luật bắt buộc sắp xếp tip giảm dần. [EIP-1559 nói rõ sự phụ thuộc vào cách client sắp xếp](https://eips.ethereum.org/EIPS/eip-1559). Quy tắc tip giảm dần chỉ là giả định của môi trường nghiên cứu; thêm kịch bản thứ tự ngẫu nhiên hoặc đảo thứ tự để kiểm tra độ nhạy.
3. **Lưới bid rời rạc và chi phí bất đối xứng không bảo đảm SPE thuần.** Mỗi nút bid đồng thời cần giải Nash của trò chơi con, có thể là chiến lược hỗn hợp hoặc nhiều nghiệm. Chỉ gọi kết quả là exact SPE nếu kiểm tra mọi trò chơi con và công bố quy tắc chọn nghiệm; nếu solver không tìm được nghiệm được chứng nhận thì gắn nhãn `unsolved`, không gán người thắng tùy ý.
4. **`Slippage guard` không miễn phí.** Giao dịch đã vào block nhưng revert vẫn tiêu thụ gas. Tầng thực thi phải phân biệt `không gửi`, `gửi nhưng không được đưa vào block`, `thành công`, `revert`; xác suất inclusion và chi phí tương ứng nằm trong payoff ex ante.
5. **Không thể lấy lại priority tip bằng một công thức trong protocol.** Tip EIP-1559 trả cho block producer. `M3` phải là **phí/quyền thanh lý bổ sung** trả vào dự trữ giao thức qua cơ chế được thi hành, hoặc một thỏa thuận builder riêng được mô hình hóa tường minh. Phí này có thể làm giảm cạnh tranh liquidator. Báo cáo `tip tới block producer`, `base fee bị đốt`, `rebate về protocol` thành ba dòng riêng.
6. **Đẳng thức bảo toàn USD trong văn bản đính kèm không đúng khi giá ngoại sinh thay đổi.** Kiểm tra bảo toàn từng token trong hệ người vay–liquidator–bể AMM, và đối chiếu sổ nợ `nợ đầu + phát sinh − trả − xóa = nợ cuối`. Đối với giá trị USD phải thêm khoản tái định giá ngoại sinh và dòng tiền ra/vào; không đặt ngưỡng sai số tuyệt đối `1e-10` cho mọi quy mô. Kiểm tra số học bằng dung sai tuyệt đối và tương đối theo đơn vị từng bất biến.
7. **Giấy phép cần đọc theo phiên bản.** [Aave v3 core ghi BUSL-1.1 với ngày chuyển sang MIT 27/01/2023](https://github.com/aave/aave-v3-core/blob/master/LICENSE.md); câu “Aave v3 là BUSL nên cấm sao chép” trong văn bản đính kèm thiếu mốc thời gian. Dự án vẫn nên tự viết lõi để rõ đóng góp và dễ kiểm chứng, đồng thời ghi license của bất kỳ mã nguồn nào dùng thật.
8. **Không có quyết định khối lượng mới sau khi đã vào cùng một block.** Một giao dịch EOA phải mã hóa khối lượng hoặc quy tắc tính khối lượng trước khi được đưa vào block; liquidator không thể quan sát giao dịch đứng trước rồi sửa calldata của giao dịch đã gửi trong chính block đó. Tầng hai trong đề xuất ban đầu chỉ hợp lệ nếu là quy tắc thực thi có điều kiện đã cam kết trước, hoặc là vòng quyết định riêng ở block sau.

## 5. Đặc tả toán học đề xuất cho Gate 1

**Trạng thái đầu block `t`.** Danh sách vị thế `(protocol, collateral quantities, debt)`; dự trữ CPMM `(X_a,Y_a)` theo tài sản `a`; giá ngoại sinh `P_ext,a,t`; giá oracle `P_oracle,p,a,t`; base fee `b_t`; gas nền của mạng; năng lực xử lý `K_t`; chi phí vốn và gas của từng liquidator. HF của vị thế `j` tại protocol `p`: `HF_j,t = sum_a(q_j,a * P_oracle,p,a,t * LT_p,a) / D_j,t`. Xử lý riêng `D=0` là không thanh lý được.

**Thứ tự thời gian trong block.** (i) Cập nhật cú sốc và oracle theo quy tắc đã khóa từ thông tin có sẵn; (ii) mỗi liquidator thấy cùng thông tin công khai rồi đồng thời chọn `wait` hoặc `(mục tiêu, bid tip, maxFee, khối lượng/luật khối lượng có điều kiện, giới hạn slippage)`; (iii) môi trường chọn inclusion và thứ tự theo kịch bản order flow; (iv) giao dịch khớp tuần tự theo tham số đã cam kết, kiểm tra close factor, collateral và cap tại thời điểm thực thi, có thể revert; (v) hạch toán token, nợ, gas kể cả revert; (vi) cập nhật AMM/arbitrage, oracle và base fee cho block kế. Mọi biến được phép quan sát trước khi bid phải khai báo, tránh dùng giá tương lai. Nếu muốn liquidator chọn khối lượng sau khi quan sát thứ tự khớp, đặt vòng đó ở block kế tiếp.

**CPMM.** Với lượng collateral bán `q`, pool fee `phi`, lượng stablecoin nhận `dy = Y*(1-phi)*q/[X+(1-phi)*q]`; dự trữ sau swap `X'=X+q`, `Y'=Y-dy` nếu fee giữ trong bể. Công thức này không cho giá âm; vẫn phải làm tròn theo đơn vị token nếu mô phỏng EVM. **Tiền gas:** giao dịch được đưa vào block với `maxFee>=b_t` có `tip_eff=min(bidTip,maxFee-b_t)` và chi phí USD `gasUsed*(b_t+tip_eff)*1e-9*P_ETH,t` khi `b,tips` tính bằng gwei. Tính base fee block sau bằng công thức số nguyên của [EIP-1559](https://eips.ethereum.org/EIPS/eip-1559), dựa vào tổng gas gồm tải nền và giao dịch mô hình, không chỉ `K`.

**Oracle coupling là giả thuyết, không phải thực tế mặc định.** Đặt `P_oracle,p,a,t+1 = (1-lambda_p,a)*P_ext,a,t+1 + lambda_p,a*P_dex,a,t` trong kịch bản truyền dẫn có độ trễ một block, `lambda in [0,1]`. Chạy `lambda=0` như đối chứng không truyền dẫn trực tiếp, thêm độ nhạy theo độ trễ và `lambda`. Nếu muốn tuyên bố gần với Aave/Compound thực, thay quy tắc này bằng feed và cadence quan sát được.

**Cân bằng.** Tạo trò chơi hữu hạn 2–3 block, 2–3 liquidator, bid/khối lượng rời rạc. Giải ngược từ terminal; tại nút quyết định tuần tự lấy hành động tối ưu, tại nút bid đồng thời giải Nash (hỗn hợp nếu cần). Kiểm tra payoff sai lệch đơn phương tại **mọi** trò chơi con. Nếu nhiều cân bằng, báo cáo tập nghiệm hoặc quy tắc chọn có trước thực nghiệm. Bộ mô phỏng danh mục lớn dùng nghiệm `H` block ở mỗi thời điểm và chỉ gọi là **rolling-horizon H-block SPE policy**, không phải SPE của toàn bộ chuỗi dài.

**Cơ chế.** `M0`: bonus cố định, close factor theo từng protocol giả lập. `M1`: cap tổng collateral bán mỗi block bằng tỷ lệ dự trữ CPMM đầu block, với thứ tự phân bổ được khai báo. `M2`: `b(HF)=clip(b_min + k*max(0,1-HF), b_min,b_max)` và cùng ràng buộc collateral như `M0`. `M3`: phí quyền thanh lý `r` hoặc phần `alpha` của thặng dư *đã thực hiện* trả cho protocol; tip gas vẫn về block producer. Các cơ chế phải có cùng cú sốc, vị thế, seed order flow và điều kiện đầu; chỉ thay luật cơ chế.

**Thước đo.** Báo cáo riêng (a) nợ thiếu tài sản bảo đảm theo giá oracle `sum max(0,D - value(collateral))`, (b) nợ không thu hồi được tại terminal sau một quy tắc bán collateral cố định, (c) nợ sau dùng quỹ dự phòng, (d) tổng borrower equity, (e) phí gas đốt/tip/rebate, (f) số vị thế B mới xuống `HF<1` so với đường chạy phản thực cùng cú sốc nhưng tắt ảnh hưởng giá thanh lý. Tỷ lệ khuếch đại có mẫu số bằng 0 phải ghi `N/A`; chỉ số tổng thanh lý không tự nó chứng minh lây nhiễm nội sinh.

## 6. Phản ví dụ tính tay để khóa giả định

**Bonus thấp có thể làm liquidator rút lui.** Một khoản trả nợ `r=50`, collateral đủ, bể không phí có `(X,Y)=(10.000,10.000)`, gas `$1`. Với bonus `5%`, bán `q=52,5` nhận `10.000*52,5/10.052,5 ≈ 52,2258`, lời `≈1,2258`. Với bonus `2%`, bán `q=51` nhận `10.000*51/10.051 ≈ 50,7412`, lỗ `≈0,2588`. Liquidator lý trí có thể không thanh lý ở mức 2%, khiến nợ chưa được trả. Đây là phản ví dụ đối với tuyên bố thưởng thấp luôn tốt.

**Không có kênh oracle thì không có spillover HF.** Vị thế B có `q=1 ETH`, `D=70`, `LT=0,75`, oracle `$100`: `HF=75/70≈1,071>1`. A bán ETH làm spot AMM xuống `$90` nhưng oracle B vẫn `$100`: HF B **không đổi**. Chỉ khi mô hình cho oracle B cập nhật `$90`, `HF=67,5/70≈0,964<1`. Sự kiện này phụ thuộc vào giả định truyền dẫn, phải được đo bằng đối chứng.

**Rolling horizon không tương đương SPE toàn cục.** Một tác nhân có thể thanh lý tại block 1 và nhận `1`, hoặc chờ: payoff block 2 là `0`, payoff block 3 là `10` nếu vị thế còn nguyên. Tầm nhìn 2 block ở block 1 chọn `1`; tầm nhìn 3 block chọn chờ để nhận `10`. Vì vậy không suy ra chính sách rolling `H=2` là SPE toàn bộ 3 block.

## 7. Điều kiện rời Gate 0

1. Dùng hai protocol **giả lập** Aave v3-like và Compound v2-like, hoặc xây riêng cơ chế `absorb` nếu nhất thiết phải nghiên cứu Compound III. Không trộn hai cơ chế.
2. Khóa quy tắc oracle, thứ tự inclusion, chi phí revert, payoff, cân bằng hỗn hợp và terminal bad debt trước khi code.
3. Chọn chu kỳ dữ liệu sau EIP-1559 cho phân tích gas đồng thời; khóa URL/checksum từng tệp giá và dải block RPC. Tách May 2021 thành kịch bản phản thực nếu dùng.
4. Ghi rõ giá trị `LT`, bonus, close factor là giả định nghiên cứu hay tham số deployment lịch sử; không dùng nhãn “thực tế Aave/Compound” khi chưa có snapshot cấu hình.
5. Sau các mục trên, tạo `docs/MATH_SPEC.md` từ mục 5–6, `DATA_CARD.md` từ mục 3, rồi mới dựng mã Gate 1. Việc khóa Dev/Held-out phải xong trước mọi lần xem kết quả Held-out.
