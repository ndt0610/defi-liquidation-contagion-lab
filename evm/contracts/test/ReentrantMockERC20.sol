// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

import {MockERC20} from "../MockERC20.sol";

interface IVaultReentry {
    function liquidate(uint256 id, uint256 coverAmount, uint256 minQuoteOut, address recipient) external
        returns (uint256, uint256, uint256, uint256);
}

/// @notice Test-only malicious token: reenters the vault during transferFrom.
contract ReentrantMockERC20 is MockERC20 {
    address public target;
    bool public armed;

    constructor(string memory name_, string memory symbol_) MockERC20(name_, symbol_) {}

    function arm(address target_) external {
        target = target_;
        armed = true;
    }

    function _update(address from, address to, uint256 value) internal override {
        if (armed && from != address(0) && to == target) {
            armed = false;
            IVaultReentry(target).liquidate(0, 1e18, 0, msg.sender);
        }
        super._update(from, to, value);
    }
}
