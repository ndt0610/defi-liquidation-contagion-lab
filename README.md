# DeFi liquidation contagion — Gate 1 core

This repository implements the [frozen mathematical contract](docs/MATH_SPEC.md) for a stylized two-protocol liquidation model. It includes a finite two-player equilibrium solver, CPMM swaps and arbitrage, EIP-1559 fee accounting, an oracle lag, four liquidation mechanisms, a rolling-horizon policy, per-protocol shortfall measures, and checksum-verified historical shock inputs. Gate 1 contains **no** Dev/held-out optimization, research conclusions, Solidity contracts or Streamlit UI.

## Reproduce on Windows

Use Python **3.12** explicitly; `py` without a version selector may start another interpreter.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m pip check
.\.venv\Scripts\python scripts\fetch_historical_data.py
.\.venv\Scripts\python -m pytest
```

The fetch script records full raw inputs under `data/raw/`, which `.gitignore` excludes. If the raw files already exist and their hashes match [the manifest](data/manifest.json), data need not be fetched again. The script selects fixed, documented 300-block windows; it does not download arbitrary-length chain history.

## Main APIs

- `amm.py`: fee-retaining CPMM swaps and external arbitrage.
- `eip1559.py`: exact integer base-fee recurrence, effective tips and assumed order-flow policies.
- `oracle.py`: lagged, gated stylized oracle and health factor.
- `mechanisms.py`: `M0` fixed, `M1` per-block cap, `M2` HF-scaled bonus, `M3` protocol-specific rebate.
- `simulator.py`: atomic block transition, token/debt audits, terminal stress measures, `RollingHorizonSPEPolicy`, multi-block simulation and paired `lambda=0` spillover control.
- `spe_solver.py`: finite public-history game backward induction with mixed Nash, degeneracy flag and unilateral-regret certificates.

The numeric parameters are research assumptions, **not** historic Aave/Compound deployment settings. See [the data card](DATA_CARD.md) for observed versus proxy inputs. The finite-game solver's `ε` certificate does not imply a global SPE for a long simulation.
