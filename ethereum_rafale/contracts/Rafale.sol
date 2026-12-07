// SPDX-License-Identifier: MIT
pragma solidity 0.8.39;

import {ERC20} from "@openzeppelin/contracts/token/ERC20/ERC20.sol";

/// @notice Fixed-supply token with atomic payments to multiple recipients.
contract Rafale is ERC20 {
    uint256 public constant INITIAL_SUPPLY = 1_000_000 * 10 ** 18;
    uint256 public constant MAX_BATCH_SIZE = 200;

    error InvalidBatchSize(uint256 size);
    error BatchLengthMismatch(uint256 recipients, uint256 amounts);

    constructor(address initialHolder) ERC20("Rafale", "RFL") {
        _mint(initialHolder, INITIAL_SUPPLY);
    }

    /// @notice Transfer tokens from the caller to each recipient in order.
    /// @dev Amounts use base units. Any failed transfer reverts the entire batch.
    function transferBatch(address[] calldata recipients, uint256[] calldata amounts)
        external
        returns (bool)
    {
        uint256 count = recipients.length;
        if (count == 0 || count > MAX_BATCH_SIZE) revert InvalidBatchSize(count);
        if (count != amounts.length) revert BatchLengthMismatch(count, amounts.length);

        address sender = _msgSender();
        for (uint256 index; index < count; ++index) {
            _transfer(sender, recipients[index], amounts[index]);
        }
        return true;
    }
}
