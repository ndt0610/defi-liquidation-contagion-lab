# Gate 3 local EVM comparison

Run with Node 24.19.0 from `evm/`:

```sh
npm ci
npm test
npm run benchmark
```

Hardhat 3.23.0 and OpenZeppelin Contracts 5.6.1 are pinned in `package-lock.json`; Solidity 0.8.28 is pinned in `hardhat.config.ts`. The benchmark runs only on an isolated Hardhat local chain. It records **mined transaction `receipt.gasUsed`**; no `estimateGas` result is reported. `protocol_admin` pays for deployment, minting, pool setup, oracle updates and position creation; `liquidator` pays for stablecoin approval and successful or reverted `liquidate` calls. The JSON summary totals gas by mode, fixture and payer so one-time setup is visible separately from repeated operation.

## Arithmetic and storage

Collateral token and stablecoin both have **18 decimals**. Stablecoin WAD amounts represent study USD units; oracle prices and health factors are also 18-decimal WAD values. Basis points use denominator 10,000. Integer division rounds down. `SimpleCPMM` retains its 30 bps fee in the pool and floors output; `x'·y' ≥ x·y` is tested. The contracts implement one collateral asset per position; two protocol IDs share a vault but have separate cash, rebate and write-off ledgers. M0–M3 share position storage and CPMM calls. The immutable mode selects the extra cap, dynamic bonus or reserve operation; M0 still pays the common branch checks, so measured deltas isolate only this shared implementation's extra work.

The default Gate 3 settings mirror the frozen Gate 2 choices: M1 cap `25 bps = 0.0025` of first-in-block pool X, M2 `(b_min, slope, b_max)=(300,1000,800) bps`, and M3 `alpha=4000 bps`. Protocol A/B fixed bonuses are 500/800 bps, thresholds 8250/7500 bps and close factor 5000 bps. Admin setters can change these values for a test fixture; the write-off fixture deliberately uses close factor 10000 bps.

`M1` snapshots the pool's collateral reserve at the first liquidation in a block, then tracks used cap in three storage words (`capBlock`, `capStartX`, `capUsed`). A subsequent transaction in the same block can use the remaining amount or revert; the next block resets the cap. The CSV labels these transactions `success_cold` and `success_warm` as requested. **EIP-2929 storage access warmth is reset for every transaction.** The observed difference comes mainly from storage value transitions and execution path, not warm access carrying from the first transaction to the second.

Each `liquidate` executes a bounded number of calculations, token transfers and one CPMM swap: **O(1) time per position**. Position storage is **O(N)** over N created positions; the per-protocol and M1 global counters are O(1). No claim is made that the entire system uses O(1) storage. The benchmark's same-block successful pair uses a 10 WAD cover request so both M1 transactions fit within the 0.25% cap. The write-off fixture uses a 100% close factor to exercise the on-chain write-off branch. Gas comparisons are therefore comparisons of explicit fixtures, not replays of Gate 2 scenarios.

For a descriptive comparison to Gate 2 only, substitute each mode's measured first-in-block success gas into the Gate 2 single-position arithmetic (`gross=$1.86342`, operating cost `$0.01`, ETH study price `$100`, tip `10 gwei`). The implied base-fee break-even points are about **105.0 / 70.1 / 100.3 / 89.7 gwei** for M0/M1/M2/M3. At `20 gwei` all four illustrative margins remain positive; at `80 gwei` M1 turns negative; at `158` and `456 gwei` all are negative. **These are not the benchmark transactions' realized profits**: the measured same-block pair uses a smaller cover, M1 truncates seizure under its cap, and M3 transfers a rebate. The substitution isolates gas sensitivity without rerunning Gate 2 or claiming an EVM replication of its SPE.

## Trust boundaries and limits for Gate 4

- The oracle owner is a single trusted price updater; price integrity and availability are external assumptions. The owner can also create positions and change mechanism parameters. `onlyOwner` prevents ordinary accounts from doing so, but compromise or malicious use of the owner key is outside this mock's protection.
- `MockERC20.mint` is deliberately permissionless for fixtures. These tokens have no real backing. The vault does not implement a lending market, debt issuance, deposits, borrower withdrawals, interest, or cross-asset positions.
- The vault has no reserve-withdrawal or borrower-collateral withdrawal function. Repayment cash and M3 reserves stay inside the vault. This avoids a privileged drain path but is not a deployable fund-management design.
- The pool and oracle are trusted constructor inputs; their addresses cannot be changed. ERC-20 callback reentrancy is covered in tests, but fee-on-transfer and rebasing tokens are outside the model and should not be used.
- Hardhat gas receipts show this bytecode's cost under the pinned compiler, optimizer and local chain. They are not production gas estimates, a security audit, or an on-chain validation of Gate 2's behavioral results. Gate 1–2 data and code are never rewritten from this comparison.

The 08/2024 Gate 2 historical panel has a separate attribution limit: λ=0.5 versus λ=0 can flag B eligibility during an external-price rebound even with zero liquidation submissions, because lagged oracle and lagged AMM price remain lower. Gate 4 must distinguish this from liquidation-induced selling.
