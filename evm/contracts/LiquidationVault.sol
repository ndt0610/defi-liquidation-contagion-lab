// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

import {IERC20} from "@openzeppelin/contracts/token/ERC20/IERC20.sol";
import {SafeERC20} from "@openzeppelin/contracts/token/ERC20/utils/SafeERC20.sol";
import {ReentrancyGuard} from "@openzeppelin/contracts/utils/ReentrancyGuard.sol";
import {Ownable} from "@openzeppelin/contracts/access/Ownable.sol";
import {Math} from "@openzeppelin/contracts/utils/math/Math.sol";
import {MockOracle} from "./MockOracle.sol";
import {SimpleCPMM} from "./SimpleCPMM.sol";

/// @notice Research-only one-collateral-per-position liquidation ledger.
/// @dev All token amounts are 18 decimals. Prices and HF use 18-decimal WAD.
contract LiquidationVault is Ownable, ReentrancyGuard {
    using SafeERC20 for IERC20;

    enum Mode { M0_FIXED, M1_BLOCK_CAP, M2_DYNAMIC_HF, M3_PROTOCOL_REBATE }
    struct Position { address borrower; uint8 protocolId; uint256 debt; uint256 collateralAmount; }

    IERC20 public immutable collateralToken;
    IERC20 public immutable stableToken;
    MockOracle public immutable oracle;
    SimpleCPMM public immutable pool;
    Mode public immutable mode;
    mapping(uint256 => Position) public positions;
    uint256 public nextPositionId;
    mapping(uint8 => uint256) public protocolCash;
    mapping(uint8 => uint256) public rebateReserve;
    mapping(uint8 => uint256) public writtenOffDebt;

    uint256 public closeFactorBps = 5000;
    uint256 public capBps = 25;
    uint256 public bMinBps = 300;
    uint256 public bSlopeBps = 1000;
    uint256 public bMaxBps = 800;
    uint256 public alphaBps = 4000;

    // M1 snapshot: the first liquidation in a block records pool X_start.
    uint256 public capBlock;
    uint256 public capStartX;
    uint256 public capUsed;

    event PositionCreated(uint256 indexed id, address indexed borrower, uint8 protocolId, uint256 debt, uint256 collateralAmount);
    event Liquidated(uint256 indexed id, address indexed liquidator, uint256 repay, uint256 seized, uint256 quoteOut, uint256 rebate);
    event DebtWrittenOff(uint8 indexed protocolId, uint256 indexed id, uint256 amount);

    constructor(address collateral_, address stable_, address oracle_, address pool_, Mode mode_, address initialOwner)
        Ownable(initialOwner)
    {
        require(collateral_ != address(0) && stable_ != address(0) && oracle_ != address(0) &&
                pool_ != address(0) && initialOwner != address(0), "zero address");
        require(collateral_ != stable_, "same token");
        require(address(SimpleCPMM(pool_).collateral()) == collateral_ &&
                address(SimpleCPMM(pool_).stable()) == stable_, "pool pair mismatch");
        collateralToken = IERC20(collateral_);
        stableToken = IERC20(stable_);
        oracle = MockOracle(oracle_);
        pool = SimpleCPMM(pool_);
        mode = mode_;
        collateralToken.forceApprove(pool_, type(uint256).max);
    }

    function setParameters(uint256 close_, uint256 cap_, uint256 min_, uint256 slope_, uint256 max_, uint256 alpha_)
        external onlyOwner
    {
        require(close_ > 0 && close_ <= 10000 && cap_ <= 10000 && min_ <= max_ &&
                max_ <= 10000 && slope_ <= 10000 && alpha_ <= 10000, "invalid parameters");
        closeFactorBps = close_;
        capBps = cap_;
        bMinBps = min_;
        bSlopeBps = slope_;
        bMaxBps = max_;
        alphaBps = alpha_;
    }

    function createPosition(address borrower, uint8 protocolId, uint256 debt, uint256 amount)
        external onlyOwner nonReentrant returns (uint256 id)
    {
        require(borrower != address(0), "zero borrower");
        require(protocolId < 2 && debt > 0 && amount > 0, "invalid position");
        id = nextPositionId++;
        positions[id] = Position(borrower, protocolId, debt, amount);
        collateralToken.safeTransferFrom(msg.sender, address(this), amount);
        emit PositionCreated(id, borrower, protocolId, debt, amount);
    }

    function thresholdBps(uint8 protocolId) public pure returns (uint256) {
        require(protocolId < 2, "invalid protocol");
        return protocolId == 0 ? 8250 : 7500;
    }

    function fixedBonusBps(uint8 protocolId) public pure returns (uint256) {
        require(protocolId < 2, "invalid protocol");
        return protocolId == 0 ? 500 : 800;
    }

    function healthFactorWad(uint256 id) public view returns (uint256) {
        Position storage position = positions[id];
        if (position.debt == 0) return type(uint256).max;
        uint256 price = oracle.priceWad(address(collateralToken));
        require(price > 0, "no price");
        uint256 marked = Math.mulDiv(position.collateralAmount, price, 1e18);
        return Math.mulDiv(Math.mulDiv(marked, thresholdBps(position.protocolId), 10000), 1e18, position.debt);
    }

    function bonusBps(uint8 protocolId, uint256 hfWad) public view returns (uint256) {
        if (mode != Mode.M2_DYNAMIC_HF) return fixedBonusBps(protocolId);
        uint256 deficit = hfWad < 1e18 ? 1e18 - hfWad : 0;
        uint256 dynamicBonus = bMinBps + Math.mulDiv(bSlopeBps, deficit, 1e18);
        return Math.min(bMaxBps, Math.max(bMinBps, dynamicBonus));
    }

    function netWrittenOff(uint8 protocolId) external view returns (uint256) {
        require(protocolId < 2, "invalid protocol");
        uint256 gross = writtenOffDebt[protocolId];
        uint256 reserve = rebateReserve[protocolId];
        return gross > reserve ? gross - reserve : 0;
    }

    function liquidate(uint256 id, uint256 coverAmount, uint256 minQuoteOut, address recipient)
        external nonReentrant returns (uint256 repay, uint256 seized, uint256 quoteOut, uint256 rebate)
    {
        require(recipient != address(0), "zero recipient");
        require(coverAmount > 0, "zero cover");
        Position storage position = positions[id];
        require(position.borrower != address(0) && position.debt > 0, "no debt");
        uint256 hf = healthFactorWad(id);
        require(hf < 1e18, "healthy");
        uint256 price = oracle.priceWad(address(collateralToken));
        uint256 bonus = bonusBps(position.protocolId, hf);
        uint256 request = Math.min(coverAmount, Math.mulDiv(position.debt, closeFactorBps, 10000));
        seized = Math.min(position.collateralAmount,
                          Math.mulDiv(Math.mulDiv(request, 10000 + bonus, 10000), 1e18, price));
        if (mode == Mode.M1_BLOCK_CAP) {
            if (capBlock != block.number) {
                capBlock = block.number;
                capStartX = pool.reserveX();
                capUsed = 0;
            }
            uint256 cap = Math.mulDiv(capStartX, capBps, 10000);
            require(capUsed < cap, "cap exhausted");
            seized = Math.min(seized, cap - capUsed);
            capUsed += seized;
        }
        require(seized > 0, "zero seize");
        repay = Math.min(request, Math.mulDiv(Math.mulDiv(seized, price, 1e18), 10000, 10000 + bonus));
        require(repay > 0, "zero repay");

        // Effects precede external token calls; any failure rolls back all state.
        position.collateralAmount -= seized;
        position.debt -= repay;
        protocolCash[position.protocolId] += repay;
        if (position.collateralAmount == 0 && position.debt > 0) {
            writtenOffDebt[position.protocolId] += position.debt;
            emit DebtWrittenOff(position.protocolId, id, position.debt);
            position.debt = 0;
        }

        stableToken.safeTransferFrom(msg.sender, address(this), repay);
        quoteOut = pool.sellCollateral(seized, minQuoteOut, address(this));
        if (mode == Mode.M3_PROTOCOL_REBATE && quoteOut > repay) {
            rebate = Math.mulDiv(quoteOut - repay, alphaBps, 10000);
            rebateReserve[position.protocolId] += rebate;
        }
        require(quoteOut >= rebate, "rebate exceeds quote");
        stableToken.safeTransfer(recipient, quoteOut - rebate);
        emit Liquidated(id, msg.sender, repay, seized, quoteOut, rebate);
    }
}
