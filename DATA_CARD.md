# Data card — Gate 1 historical shock inputs

Data was fetched on **27 November 2026 UTC** with `scripts/fetch_historical_data.py`. The machine-readable [manifest](data/manifest.json) is tracked; `data/raw/` is ignored by Git. The script verifies Binance's `.CHECKSUM` before using each ZIP and SHA-256-hashes each serialized Ethereum block window. The recorded run had **zero fetch or checksum errors**. A future rerun may produce different archive hashes if the publisher replaces files; that is a data change to investigate, not a reason to silently overwrite this record.

## Source and meaning

| Input | Source | Meaning and limits |
| --- | --- | --- |
| ETHUSDT and BTCUSDT 5-minute spot candles | [Binance public data](https://github.com/binance/binance-public-data), monthly `spot/klines` ZIPs, published `.CHECKSUM` | CEX prices in **USDT**, with millisecond UTC open timestamps for these periods. Not ETH/USDC or WBTC/USDC AMM quotes. BTCUSDT is only a **proxy** for a WBTC shock. The separate `WBTCUSDT` 11/2022 archive was probed at Gate 0 and returned 404. |
| Ethereum mainnet block headers | [Ethereum JSON-RPC `eth_getBlockByNumber`](https://ethereum.org/developers/docs/apis/json-rpc/) via [PublicNode](https://ethereum.publicnode.com/) | `blockNumber`, UTC timestamp, `baseFeePerGas` in wei, `gasUsed`, `gasLimit` for 300 consecutive blocks in each window. These are observed network conditions, not observed liquidator bids, gas costs or AMM depth. The provider rejected block 12,000,000 as pruned during Gate 0; these two later windows succeeded. |

The [Binance repository license](https://github.com/binance/binance-public-data) applies to that repository's code. It is **not** treated here as a license grant for downloaded market data. Review Binance's dataset terms before redistribution. Raw files are not included in the Git commit.

## Deterministic window selection

For each calendar month, the script takes the earliest minimum close-to-close return across 12 adjacent 5-minute ETHUSDT candles (a one-hour decline). It locates the first Ethereum block at or after the ending candle timestamp by binary search, then downloads 300 consecutive block headers centered on that block. Selection uses only observed ETHUSDT prices, before model execution or outcome comparison. The price series is 5-minute CEX data; block series is roughly 12-second on-chain data, so the two sampling clocks are **not** identical. Time alignment for experiments must be specified in the Gate 2 protocol.

| Period | ETH one-hour decline end (UTC) | Return | Block window | Block window SHA-256 |
| --- | --- | ---: | --- | --- |
| Nov 2022 | 2022-11-08 18:15 | -10.3613% | 15,926,892–15,927,191 | `ccd4f4c637b249a9b3ae64300f849035b20331af2e7d458fa7dbf0c98aab2743` |
| Aug 2024 | 2024-08-05 01:20 | -13.2457% | 20,458,888–20,459,187 | `a3f25c5473e894662c01dc94ef60630c420b4cc49b2f6b411bf5a66b1c4e96fb` |

## Downloaded price archive checksums

| Archive | SHA-256, matching publisher `.CHECKSUM` |
| --- | --- |
| `ETHUSDT-5m-2022-11.zip` | `cf149e49a8b0152c9a13635cef7b61bfafa9180a38e47911f6c73e46e096d19d` |
| `BTCUSDT-5m-2022-11.zip` | `928433fc8313bc1616a2c5ca79b78525bb09ea2ca84a81c66500cdfb6bcccc40` |
| `ETHUSDT-5m-2024-08.zip` | `8a95cb8a0ed49c9ad09c07d51512edd8449473ef04af6018cf389ee085679ba4` |
| `BTCUSDT-5m-2024-08.zip` | `4ead243e5f862df551e12815d8ddc4c67da711fda253325c36f83a1ff3ef36d7` |

The [manifest](data/manifest.json) additionally records each URL, size, UTC fetch time and provider. `baseFeePerGas` was introduced after May 2021, so a May 2021 price shock cannot be paired with simultaneous observed EIP-1559 base fees. Historical price and fee paths supply stress backgrounds; they do not identify true loan portfolios, liquidator private costs, oracle feeds, or causal treatment effects.
