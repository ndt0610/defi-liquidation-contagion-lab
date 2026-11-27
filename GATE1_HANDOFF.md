# Gate 1 handoff — 27 November 2026

**Result:** Gate 1 implementation and local verification complete. No Dev tuning, held-out evaluation, research outcome report, Solidity contracts or UI was produced.

## Repository and environment

```text
defi-contagion-gate1/
├── docs/GATE0_REVIEW.md, docs/MATH_SPEC.md
├── DATA_CARD.md, README.md, GATE1_HANDOFF.md
├── scripts/fetch_historical_data.py
├── data/manifest.json                 (tracked)
├── data/raw/                         (Git ignored, six fetched raw files)
├── src/defi_contagion/{types,amm,eip1559,oracle,mechanisms,spe_solver,simulator}.py
├── tests/{conftest,test_amm_eip_oracle,test_simulator,test_spe,test_data_manifest}.py
├── pyproject.toml, requirements.txt, requirements-lock.txt, .gitignore
└── .venv/                            (Git ignored)
```

The isolated interpreter is **Python 3.12.10**. Direct and transitive installed Python dependencies are pinned in `requirements-lock.txt`; `python -m pip check` returned **“No broken requirements found.”** Data and environment files under `data/raw/` and `.venv/` are Git ignored.

## Locked historical inputs

The [data card](DATA_CARD.md) and [machine-readable manifest](data/manifest.json) give the full URL, fetch UTC time, bytes and SHA-256 of all six raw files. The four Binance archives matched their publisher `.CHECKSUM` files. The two Ethereum windows have 300 consecutive blocks each. The initial run and re-verification completed without errors; the instrumented re-verification recorded zero retry events.

| Period | Price ZIPs | Ethereum mainnet blocks | Raw block-window SHA-256 |
| --- | --- | --- | --- |
| Nov 2022 | ETHUSDT and BTCUSDT 5m | 15,926,892–15,927,191 | `ccd4f4c637b249a9b3ae64300f849035b20331af2e7d458fa7dbf0c98aab2743` |
| Aug 2024 | ETHUSDT and BTCUSDT 5m | 20,458,888–20,459,187 | `a3f25c5473e894662c01dc94ef60630c420b4cc49b2f6b411bf5a66b1c4e96fb` |

The `BTCUSDT` series proxies a WBTC shock; it is not an observed WBTC or AMM price. Historic gas headers do not supply individual liquidator priority bids or execution gas. The script checks new downloads against the locked manifest before replacing a raw file.

## Verification

`.venv\Scripts\python -m pytest -ra` returned **29 passed in 1.74s** on the final run. The tests cover per-token inventory, per-protocol debt and reserves, revert gas, transaction expiry, CPMM fees and arbitrage, integer base fee, oracle lag, all four mechanisms, terminal write-offs, mixed and degenerate Nash games, off-path subgames, paired cross-protocol spillover, and deterministic replay.

| Witness | Verified result |
| --- | --- |
| Bonus 5% versus 2%, `X=Y=10,000`, repayment 50, gas $1 | Liquidator profit `+1.22581447` versus `-0.25878022`. |
| Oracle feedback | B's HF is `75/70≈1.0714` without feedback; with the lagged $90 oracle it is `67.5/70≈0.9643`. A paired path also records B newly eligible at the next block. |
| Rolling horizon | Two-block choice differs from a three-block finite-game SPE on the hand example. |
| EIP-1559 | Base fee 1 wei and above-target gas yields 2 wei; the recurrence is integer-exact. |
| Tip cap | Bid 100 wei with cap 11 wei and base fee 10 wei gives effective tip 1 wei, below a rival's effective 2 wei. |
| Arbitrage | `X=100, Y=90, phi=.01, P_ext=1, gamma=1` gives post-swap spot `≈0.99046537`, inside `[0.99, 1/0.99]`. |
| Reserves | B's rebate reserve cannot reduce A's gross bad debt. |
| SPE solver | Matching pennies yields the unique 50%/50% mixed equilibrium with zero certified regret. The all-zero bimatrix is flagged `degenerate=True`; no completeness claim is made for its continuum. |

## Limits carried into Gate 2

- The exact SPE certificate concerns a **finite, reduced, two-liquidator game**. `RollingHorizonSPEPolicy` only executes the first action of each short-horizon solution, limiting candidate positions for laptop-scale use. It is not a global equilibrium for a long market path.
- Oracle coupling, pool depth, liquidator costs and fixed success/revert gas are modeled research assumptions, not measured deployment behavior. Terminal forced sale is a stress valuation, not an actual rational liquidation policy.
- Gate 2 must preregister Dev/held-out scenario families, time-align 5-minute candles to block headers, choose parameter ranges and statistical tests, and preserve the frozen Gate 1 data and equations. No held-out outcome has been opened or used here.
