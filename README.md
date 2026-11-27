# Lan truyền rủi ro thanh lý DeFi — Gate 1–5

Repo này nghiên cứu trong mô hình giả lập hai giao thức lending khi giá giảm, bể CPMM mỏng đi và gas tăng. Bốn quy tắc thanh lý `M0` (bonus cố định), `M1` (cap), `M2` (bonus theo HF), `M3` (trích quỹ) được so sánh bằng mô phỏng đã tiền đăng ký và một contract mẫu Hardhat local; [giao diện Gate 5](app.py) cho phép đọc kết quả khóa và thử phản thực cục bộ. Trên 24 kịch bản Held-out, M1/M2/M3 đều giảm sai khác B theo block, drawdown nội sinh và chi phí gas mô hình, nhưng tăng nợ xấu ròng so với M0; không quy tắc nào thống trị toàn diện. Xem [báo cáo đầy đủ](REPORT.md), [ma trận nhận định](docs/CLAIMS_EVIDENCE_LIMITS.md) và [mô hình tin cậy](docs/TRUST_MODEL.md).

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

## Tái kiểm chứng offline trên Windows

Mở giao diện demo: `.\.venv\Scripts\streamlit run app.py` (chạy tại thư mục gốc repo).

Python 3.12.10 và Node 24.19.0 đã dùng khi khóa mốc; dependencies Python ở [requirements-lock.txt](requirements-lock.txt), Node ở [evm/package-lock.json](evm/package-lock.json). Nếu `.venv/` và `evm/node_modules/` đã có, các lệnh kiểm chứng sau **không cần mạng sống**. Nếu chưa có package, bước cài đặt cần package registry. `fetch_historical_data.py` chỉ cần mạng khi thiếu `data/raw/`; không chạy fetch để kiểm tra artifact đã có.

```powershell
.\.venv\Scripts\python -m pip check
.\.venv\Scripts\python -m pytest
Push-Location evm
npm test
Pop-Location
```

Kiểm tra hash offline theo [data manifest](data/manifest.json), [Gate 2 manifest](artifacts/gate2/gate2_manifest.json) và [Gate 3 manifest](artifacts/gate3/gate3_manifest.json) nằm trong `tests/test_gate4_report_consistency.py`. Khi `data/raw/` hiện diện, test đối chiếu cả SHA-256 raw; khi vắng, test vẫn đối chiếu toàn bộ file tracked đã khóa và ghi rõ raw chưa được xác minh. Có thể kiểm từng file bằng `Get-FileHash -Algorithm SHA256`. Không chạy `scripts/run_gate2_experiments.py` hoặc `npm run benchmark` để kiểm tra Gate 4, vì hai thao tác này sẽ tạo lại artifact nghiên cứu đã khóa. [5 hình](artifacts/gate2/figures/) là PNG 300 DPI và được test metadata.

## Phạm vi và bản quyền

Mã nghiên cứu tự viết trong repo tách khỏi dữ liệu của Binance và Ethereum RPC: việc cung cấp hash/link nguồn không cấp lại quyền đối với dữ liệu của họ. Thư viện Python và OpenZeppelin có giấy phép/điều khoản riêng; xem metadata package và [data card](DATA_CARD.md) trước khi phân phối lại. Contract Gate 3 chỉ là **nguyên mẫu học thuật local, không sẵn sàng mainnet hoặc tiền thật**. Giao diện Gate 5 không thay đổi bằng chứng khóa; gói thẩm định Gate 6 chưa được thực hiện.
