// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

import {IERC20} from "@openzeppelin/contracts/token/ERC20/IERC20.sol";
import {SafeERC20} from "@openzeppelin/contracts/token/ERC20/utils/SafeERC20.sol";
import {ReentrancyGuard} from "@openzeppelin/contracts/utils/ReentrancyGuard.sol";
import {Ownable} from "@openzeppelin/contracts/access/Ownable.sol";
import {Math} from "@openzeppelin/contracts/utils/math/Math.sol";

/// @notice One-pair CPMM; collateral and stablecoin both have 18 decimals.
contract SimpleCPMM is Ownable, ReentrancyGuard {
    using SafeERC20 for IERC20;
    IERC20 public immutable collateral;
    IERC20 public immutable stable;
    uint256 public immutable feeBps;
    uint256 public reserveX;
    uint256 public reserveY;

    constructor(address collateral_, address stable_, uint256 feeBps_, address initialOwner) Ownable(initialOwner) {
        require(collateral_ != address(0) && stable_ != address(0) && collateral_ != stable_, "bad token");
        require(initialOwner != address(0), "zero owner");
        require(feeBps_ < 10000, "bad fee");
        collateral = IERC20(collateral_);
        stable = IERC20(stable_);
        feeBps = feeBps_;
    }

    function seedLiquidity(uint256 x, uint256 y) external onlyOwner nonReentrant {
        require(reserveX == 0 && reserveY == 0 && x > 0 && y > 0, "bad seed");
        reserveX = x;
        reserveY = y;
        collateral.safeTransferFrom(msg.sender, address(this), x);
        stable.safeTransferFrom(msg.sender, address(this), y);
    }

    function quoteSell(uint256 amount) public view returns (uint256) {
        require(reserveX > 0 && reserveY > 0, "empty pool");
        uint256 effective = Math.mulDiv(amount, 10000 - feeBps, 10000);
        return Math.mulDiv(reserveY, effective, reserveX + effective);
    }

    function spotWad() external view returns (uint256) {
        return Math.mulDiv(reserveY, 1e18, reserveX);
    }

    function sellCollateral(uint256 amount, uint256 minAmountOut, address recipient)
        external nonReentrant returns (uint256 out)
    {
        require(recipient != address(0), "zero recipient");
        require(amount > 0, "zero amount");
        out = quoteSell(amount);
        require(out >= minAmountOut && out > 0, "slippage");
        reserveX += amount;
        reserveY -= out;
        collateral.safeTransferFrom(msg.sender, address(this), amount);
        stable.safeTransfer(recipient, out);
    }
}
