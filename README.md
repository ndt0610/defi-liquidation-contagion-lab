# DeFi Liquidation Contagion Lab

**Mô phỏng lây nhiễm thanh lý giữa hai giao thức lending, kiểm định bốn quy tắc can thiệp và đối chiếu gas bằng hợp đồng EVM cục bộ.**

Khi giá tài sản thế chấp giảm, bot thanh lý bán vào bể AMM có thể đẩy giá xuống thêm; oracle đưa biến động sang giao thức khác. Dự án dùng trò chơi hữu hạn của hai liquidator để hỏi: giới hạn lượng thanh lý mỗi block, đổi thưởng theo health factor hoặc trích quỹ dự phòng có cải thiện kết quả so với thưởng cố định không?

![Giao diện Quant DeFi Dark Terminal: luồng lây nhiễm, bốn cơ chế và kết quả nghiên cứu](docs/images/terminal-overview.jpg)

*Ảnh chụp ứng dụng Streamlit chạy cục bộ. Số liệu trên màn hình là kết quả mô hình và Hardhat local, không phải trạng thái giao thức đang hoạt động.*

Trên **24 kịch bản Held-out** đã khóa thiết kế trước khi chạy, M1/M2/M3 đều giảm sai khác B theo block, drawdown nội sinh và chi phí gas **trong mô hình**, nhưng tăng nợ xấu ròng so với M0. **Không cơ chế nào thắng toàn diện.** Xem [báo cáo đầy đủ](REPORT.md), [ma trận nhận định C01–C16](docs/CLAIMS_EVIDENCE_LIMITS.md) và [mô hình tin cậy](docs/TRUST_MODEL.md).

## Công nghệ và phương pháp

| Lớp | Công nghệ / vai trò |
| --- | --- |
| Mô hình | Python 3.12, NumPy, SciPy; CPMM có phí, oracle trễ, EIP-1559 số nguyên wei, trò chơi hữu hạn và Rolling Horizon SPE. |
| Thực nghiệm | pytest, NumPy/SciPy, Matplotlib; cấu hình Dev được khóa trước Held-out, kiểm định Holm và sensitivity/ablation. |
| Dữ liệu lịch sử | Nến ETHUSDT/BTCUSDT 5 phút từ Binance và hai cửa sổ 300 Ethereum block headers; manifest SHA-256 và căn chỉnh theo nến đã đóng. |
| EVM | Solidity, OpenZeppelin, Hardhat 3, ethers/Mocha; contract mẫu thanh lý và benchmark `receipt.gasUsed` cục bộ. |
| Giao diện | Streamlit, Plotly, CSS và font Inter/JetBrains Mono lưu offline; dashboard tiếng Việt với thử phản thực và hồ sơ bằng chứng. |

Giá Binance là CEX/USDT; BTCUSDT chỉ là proxy cho cú sốc WBTC. Block headers là nền gas quan sát được, không chứa danh mục vay, độ sâu AMM hoặc lệnh thanh lý thật. [Data card](DATA_CARD.md) và [giao thức thực nghiệm](docs/EXPERIMENT_PROTOCOL.md) giải thích nguồn, cách chọn cửa sổ và giới hạn suy luận.

## Bản đồ repo

| Đường dẫn | Nội dung |
| --- | --- |
| [docs/MATH_SPEC.md](docs/MATH_SPEC.md), [src/defi_contagion](src/defi_contagion/) | Gate 1: công thức, bộ giải trò chơi hữu hạn, CPMM, EIP-1559, oracle và mô phỏng. |
| [DATA_CARD.md](DATA_CARD.md), [data/manifest.json](data/manifest.json) | Nguồn, proxy và SHA-256 của dữ liệu thô; `data/raw/` bị loại khỏi Git. |
| [docs/EXPERIMENT_PROTOCOL.md](docs/EXPERIMENT_PROTOCOL.md), [artifacts/gate2](artifacts/gate2/) | Gate 2: tiền đăng ký, cấu hình khóa, 11 ứng viên Dev, 24 Held-out, sensitivity, lịch sử, 5 hình. |
| [evm/README.md](evm/README.md), [evm/contracts](evm/contracts/), [artifacts/gate3](artifacts/gate3/) | Gate 3: contract mẫu và benchmark receipt gas local. |
| [REPORT.md](REPORT.md), [docs/CLAIMS_EVIDENCE_LIMITS.md](docs/CLAIMS_EVIDENCE_LIMITS.md), [docs/TRUST_MODEL.md](docs/TRUST_MODEL.md) | Gate 4: báo cáo, nguồn cho mỗi claim và ranh giới tin cậy. |
| [app.py](app.py), [src/defi_contagion_ui](src/defi_contagion_ui/) | Gate 5: giao diện Plotly tiếng Việt và phiên phản thực cục bộ; không ghi đè bằng chứng khóa. |
| [tests](tests/), [evm/test](evm/test/) | Kiểm thử Python, nhất quán báo cáo và Hardhat. |

## Kết quả chính

Trong [12 phép so sánh Holm](artifacts/gate2/heldout_holm_stats.csv), mean Δ nợ xấu ròng Mk−M0 lần lượt **+0,012610**, **+0,007043**, **+0,001537** cho M1/M2/M3; cả 12 p Holm ≤ **0,045500264**. H2 cho thấy M1 ngừng nộp lệnh (`participation_rate=0,000000`) và nợ xấu ròng `0,033696` so với M0 `0,000013`. [Gas Gate 3](artifacts/gate3/gas_benchmark_summary.json) đo 188 receipt local; thành công đầu block M1 tốn 231273 gas, cao hơn M0 161159 gas **43,51%**. Những số này là kết quả mô hình và bytecode mẫu, không phải dự báo giao thức thật.

## Chạy dashboard và tái kiểm chứng

Yêu cầu Python **3.12**. Từ thư mục gốc repo, cài dependency và mở dashboard:

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m streamlit run app.py
```

Trên macOS/Linux, dùng `.venv/bin/python` thay cho `.\.venv\Scripts\python`. Mở địa chỉ local mà Streamlit in ra, thường là `http://localhost:8501`. Tab thử phản thực chỉ tính trong phiên; nó không thay thế kết quả Held-out đã khóa.

Python 3.12.10 và Node 24.19.0 đã dùng khi khóa mốc; dependencies Python ở [requirements-lock.txt](requirements-lock.txt), Node ở [evm/package-lock.json](evm/package-lock.json). Nếu `.venv/` và `evm/node_modules/` đã có, các lệnh kiểm chứng sau **không cần mạng sống**. Nếu chưa có package, bước cài đặt cần package registry. `fetch_historical_data.py` chỉ cần mạng khi thiếu `data/raw/`; không chạy fetch để kiểm tra artifact đã có.

Khi cài EVM lần đầu, chạy `npm ci` trong `evm/`; bước này cần package registry nếu máy chưa có cache.

```powershell
.\.venv\Scripts\python -m pip check
.\.venv\Scripts\python -m pytest
Push-Location evm
npm test
Pop-Location
```

Kiểm tra hash offline theo [data manifest](data/manifest.json), [Gate 2 manifest](artifacts/gate2/gate2_manifest.json) và [Gate 3 manifest](artifacts/gate3/gate3_manifest.json) nằm trong `tests/test_gate4_report_consistency.py`. Khi `data/raw/` hiện diện, test đối chiếu cả SHA-256 raw; khi vắng, test vẫn đối chiếu toàn bộ file tracked đã khóa và ghi rõ raw chưa được xác minh. Có thể kiểm từng file bằng `Get-FileHash -Algorithm SHA256`. Không chạy `scripts/run_gate2_experiments.py` hoặc `npm run benchmark` để chỉ kiểm tra artifact, vì hai thao tác này sẽ tạo lại kết quả nghiên cứu. [5 hình](artifacts/gate2/figures/) là PNG 300 DPI và được test metadata. Bản kiểm tra gần nhất: **53/53 Python test, 11/11 Hardhat test, `pip check` sạch**.

## Phạm vi và bản quyền

Mã nghiên cứu trong repo tách khỏi dữ liệu của Binance và Ethereum RPC: việc cung cấp hash/link nguồn không cấp lại quyền đối với dữ liệu của họ. Thư viện Python và OpenZeppelin có giấy phép/điều khoản riêng; xem metadata package và [data card](DATA_CARD.md) trước khi phân phối lại. Mô hình A/B chỉ gợi hình Aave v3/Compound v2, không mô phỏng Compound III `absorb`. Contract Gate 3 là **nguyên mẫu học thuật local, không sẵn sàng mainnet hoặc tiền thật**, chưa được audit độc lập. Giao diện Gate 5 không thay đổi bằng chứng khóa; gói thẩm định Gate 6 chưa được thực hiện. Quá trình phát triển có sử dụng AI coding assistant để hỗ trợ triển khai và trình bày; kết quả, chứng cứ và giới hạn được ghi trong tài liệu của repo.
