// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

import {Ownable} from "@openzeppelin/contracts/access/Ownable.sol";

/// @notice Trusted owner supplies positive USD prices as 18-decimal WAD values.
contract MockOracle is Ownable {
    mapping(address => uint256) public priceWad;
    event PriceUpdated(address indexed asset, uint256 priceWad);

    constructor(address initialOwner) Ownable(initialOwner) {
        require(initialOwner != address(0), "zero owner");
    }

    function setPrice(address asset, uint256 value) external onlyOwner {
        require(asset != address(0), "zero asset");
        require(value > 0, "zero price");
        priceWad[asset] = value;
        emit PriceUpdated(asset, value);
    }
}
