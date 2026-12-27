# Adaptive Arbitrage and Reserve Sustainability in Price-Window Stablecoins

**Antoine Divet · Final-year project · Electronics & Information Engineering · Imperial College London**

When do adaptive traders outperform simple trading rules, and how does their behaviour affect a stablecoin protocol's ability to honour redemptions?

This project builds on Katherine Molinet and Aris Filos-Ratsikas's *A Theoretical Approach to Stablecoin Design via Price Windows*. It uses historical BTC and ETH prices to study the trade-off between keeping a stablecoin close to its peg and preserving the volatile assets backing it.

**Current status**: The Python package and hourly Coinbase data downloader are available. The next milestone is to implement and test minting and redemption. The three stages below describe the planned experiments.

## Research plan

### A. Rule-based agents

First, reproduce the paper's worked example under controlled price draws. Then run each trader separately against the same protocol on historical BTC and ETH prices.

| Trader | Decision rule to investigate |
| --- | --- |
| Naïve arbitrageur | Trade when the available prices indicate a profitable opportunity after costs. |
| Fixed-threshold trader | Trade when a price deviation exceeds a fixed threshold. |
| Momentum trader | Use recent price movements to decide when to mint or redeem. |
| Volatility-aware trader | Adjust the trading threshold as recent volatility changes. |

The initial model will use the protocol's mint and redemption quotes and the backing coin's market price. The Coinbase data contains no stablecoin market quote. A strategy based on a stablecoin's deviation from its peg would require a separate market price series or a model of the secondary market.

Vary the price-window width, volatility, transaction costs, initial reserves and trader capital. Compare each strategy's returns with the minimum reserve balance, time to the first failed redemption and the redemption shortfall.

### B. Adaptive learning agents

Use the fixed-threshold trader as a baseline for two learning approaches. An adaptive threshold trader updates its rule using past profitability. A reinforcement learning agent learns when to mint, redeem or wait from the observed market and portfolio state.

Compare out-of-sample profit and loss, Sharpe ratio, maximum drawdown, reserve depletion and the frequency of failed redemptions. Track learning speed, convergence and regret against a specified benchmark.

### C. Multi-agent simulations

Let several traders compete for opportunities against a shared reserve. Examine whether their strategies converge, how competition changes individual returns and whether more traders accelerate reserve depletion. Compare runs with fixed total trader capital to runs with fixed capital per trader to distinguish competition from the effect of additional funds.

## Evaluation principles

- **Information available at decision time.** At an hourly open, a trader can use that opening price and previous completed candles. The current hour's high, low, close and volume become available later.
- **Comparable runs.** Use the same price path, starting balances, costs and execution rules across strategies. Keep calibration and evaluation periods in chronological order.
- **Hindsight benchmark.** Use a trader with access to the full price path to estimate what a trader could achieve with future information. Report its results separately from those of strategies that use only current and past information.
- **Reserve risk.** Record the first redemption the protocol cannot pay in full, even when its balance remains positive. Estimate failure frequency across repeated runs of equal duration.

## Getting started

Use Python 3.11 or newer. Run these PowerShell commands from the repository root.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe -m price_window.coinbase --help
```

### Download hourly BTC and ETH data

The [Coinbase downloader](src/price_window/coinbase.py) retrieves hourly BTC-USD and ETH-USD candles from [Coinbase Exchange](https://docs.cdp.coinbase.com/api-reference/exchange-api/rest-api/products/get-product-candles). To request the date range in the [recorded snapshot](data/coinbase.json), run

```powershell
.\.venv\Scripts\python.exe -m price_window.coinbase --end 2026-12-27T18:00Z
```

The default start is 1 January 2017 at 00:00 UTC. The end is exclusive. Omit `--end` to include the latest completed hour, or supply `--start` and `--end` to request a shorter range.

| Product | Hourly candles | Missing hours |
| --- | ---: | ---: |
| BTC-USD | 87,497 | 49 |
| ETH-USD | 87,512 | 34 |

The snapshot covers 87,493 hours shared by both assets. Each download writes two CSV files and a JSON manifest to `data/raw/`. Timestamps are Unix seconds at the start of each hour. The downloader validates candle values, checks for conflicting duplicates and records missing hours without filling them.

Raw data stays local. Compare the SHA-256 hashes in the new manifest with [data/coinbase.json](data/coinbase.json) before reproducing an experiment. Over the 8,759 hours shared with Molinet's earlier dataset, the opening prices differ at two BTC and seven ETH timestamps.

Run the offline tests with

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

## Repository layout

| Path | Purpose |
| --- | --- |
| [src/price_window/](src/price_window/) | Python package, currently containing the data downloader |
| [data/coinbase.json](data/coinbase.json) | Snapshot dates, row counts, missing hours and file hashes |
| `data/raw/` | Local downloads, excluded from Git |
| [pyproject.toml](pyproject.toml) | Package metadata and dependencies |

Tests, experiment scripts and configurations will be added alongside the features they exercise. Generated results will be stored locally in `results/`.

## Acknowledgements

Katherine Molinet shared the research repositories `reserve_coin_volatility` and `stablecoin-code`. They provide reference implementations for the paper's speculator and the hindsight benchmark respectively.
