# Mô hình tin cậy và biên bảo mật

## 1. Tầng mô phỏng và dữ liệu (Gate 1–2)

| Thành phần | Điều được tin cậy | Giới hạn/rủi ro |
| --- | --- | --- |
| Binance CEX/USDT | Bốn ZIP ETHUSDT/BTCUSDT 5 phút có SHA-256 và, với ZIP, publisher CHECKSUM trong [manifest](../data/manifest.json). | BTCUSDT chỉ là proxy cho WBTC; nến CEX không đo AMM/lending on-chain. Giá đóng chỉ dùng khi nến đã hoàn tất ở timestamp block, không look-ahead. |
| Ethereum RPC | Hai cửa sổ liên tiếp 300 block sau EIP-1559 được lưu snapshot và khóa hash; stress dùng 120 block giữa mỗi cửa sổ. | Block headers/gasUsed là nền gas, không chứa trạng thái Aave/Compound của mô hình. Nhà cung cấp RPC là nguồn nhập liệu ban đầu, không cần API sống để tái kiểm chứng artifact cục bộ. |
| Mô hình thị trường | Độ sâu CPMM, phí swap, arbitrage hữu hạn, danh mục 12 vị thế, tài sản ví và chi phí hai liquidator, oracle trễ tuyến tính `λ=0,5` là giả định [đặc tả](MATH_SPEC.md) và [giao thức](EXPERIMENT_PROTOCOL.md). | Không hiệu chỉnh để dự báo mức nợ xấu thực. Oracle có thể còn thấp sau nhịp hồi ngoại sinh: ở **08/2024** cả bốn mode có spill B=1 dù không có lệnh thanh lý. `λ=0` là đối chứng mô hình, không bóc tách thuần bán tháo trong mọi đường. |
| Solver | Trò chơi hữu hạn `M=2`, payoff chuẩn hóa, chứng nhận `ε_NE=10⁻¹⁰`, ghi `unsolved_rate` và `degenerate_rate`. | Chính sách Rolling Horizon `H=2` không phải SPE toàn cục 20 block; nhánh cân bằng suy biến có thể nhạy với quy tắc chọn. |
| Tính toàn vẹn | [data/manifest.json](../data/manifest.json), [Gate 2 manifest](../artifacts/gate2/gate2_manifest.json), [Gate 3 manifest](../artifacts/gate3/gate3_manifest.json) khóa SHA-256 của đầu vào, cấu hình, CSV/JSON/PNG. | SHA-256 chứng minh snapshot cục bộ khớp mốc khóa, không tự chứng minh publisher hay tính đại diện thị trường. Nếu `data/raw/` không có, chỉ xác minh được manifest và artifact tracked; không xác minh byte raw vắng mặt. |

`strict_excess_b_breach_count = 0` trong Held-out chỉ cho biết không ID B nào bị mất an toàn trên đường xử lý mà chưa từng mất an toàn trên đường đối chứng. Primary `causal_b_spillover_count` là sai khác điều kiện HF<1 tại cùng block, có thể gồm chạm ngưỡng sớm **và** còn dưới ngưỡng sau khi đối chứng hồi phục. Không gán toàn bộ cho bán tháo; xem [báo cáo](../REPORT.md) và [ma trận claim](CLAIMS_EVIDENCE_LIMITS.md).

## 2. Contract mẫu local (Gate 3)

| Tác nhân | Quyền/khả năng | Biên tin cậy |
| --- | --- | --- |
| `onlyOwner` / protocol admin | Tạo vị thế, cập nhật giá `MockOracle`, chỉnh tham số có bounds, setup/mint/approval trong fixture. | Một owner là điểm tập trung; mất khóa hoặc giá sai có thể làm sai HF/thanh lý. Bounds chỉ chặn giá trị ngoài miền cho phép, không chứng thực giá đúng. |
| Liquidator | Gửi `liquidate`, chọn mức trả nợ và `minOut`, trả gas cả giao dịch thành công lẫn revert. | Phụ thuộc stablecoin/ETH mock và thứ tự giao dịch; revert do slippage/cap vẫn tốn gas. Không có bảo đảm lợi nhuận. |
| Borrower | Được biểu diễn bằng vị thế do owner tạo, có tài sản/nợ trong vault. | Không có hệ vay/rút vốn thực, không có workflow gửi/rút thế chấp của borrower; mỗi vị thế chỉ có một tài sản thế chấp. |
| Block producer | Xếp giao dịch theo cơ chế chain local, nhận priority tip. | EIP-1559 base fee bị đốt, không phải rent của proposer. Không mô phỏng mempool/MEV thực. |

`MockERC20.mint` cố ý **mở quyền** cho fixture và token không có bảo chứng. `MockOracle` dùng một owner. Vault không có quản trị rút `rebateReserve`, không có cơ chế cấp khoản vay, rút vốn, lãi suất hay vị thế đa tài sản. M3 giữ quỹ A/B riêng; điều này ngăn bù chéo trong phép đo nhưng chưa phải chính sách quản trị ngân quỹ. Pool/oracle là địa chỉ constructor tin cậy; không chứng minh an toàn trước token fee-on-transfer hoặc rebasing. Chưa có audit độc lập.

| Kiểm soát đã có | Bằng chứng và phạm vi |
| --- | --- |
| `ReentrancyGuard`, `SafeERC20` | [Contract](../evm/contracts/) và [Hardhat tests](../evm/test/) kiểm thử callback/revert và chuyển token; chỉ trên fixture local. |
| Chặn `address(0)` và `onlyOwner` bounds | Constructor/setter và test chặn địa chỉ/giá trị sai trong miền đã lập trình; không loại rủi ro owner ác ý. |
| Atomic rollback do slippage | Revert khôi phục trạng thái khi `minOut` không đạt; receipt vẫn tiêu gas. |
| Cô lập quỹ A/B và write-off | Test và sổ riêng theo protocol; không dùng quỹ A bù nợ B. |

Mỗi lệnh thanh lý một vị thế có số phép tính/transfer/swap chặn trên: **O(1) thời gian** với kích thước fixture cố định. Lưu trữ on-chain của N vị thế là **O(N)**, cộng các bộ đếm O(1). Solver off-chain phụ thuộc số nhánh của lưới hành động hai người và tầm nhìn `H`; **không** gọi toàn hệ thống là O(1). Receipt gas đo bytecode Hardhat local, không suy ra gas hoặc bảo mật mainnet. Giao dịch thứ hai cùng block có thể rẻ hơn vì `SSTORE` chuyển nonzero-to-nonzero; theo EIP-2929, access warmth reset **mỗi giao dịch**, không chuyển warm state qua ranh giới transaction.

**Trạng thái: nguyên mẫu học thuật kiểm toán cục bộ — KHÔNG sẵn sàng triển khai mainnet hoặc phân phối tiền thật.** Compound III `absorb` không được mô phỏng; hành vi Aave v3-like/Compound v2-like là đơn giản hóa, không là khẳng định về giao thức triển khai.
