# Adaptive Arbitrage and Reserve Sustainability in Price-Window Stablecoins

**Antoine Divet · Final-year project · Electronics & Information Engineering · Imperial College London**

When do adaptive traders outperform simple trading rules, and how does their behaviour affect a stablecoin protocol's ability to honour redemptions?

This project builds on Katherine Molinet and Aris Filos-Ratsikas's *A Theoretical Approach to Stablecoin Design via Price Windows*. It uses historical BTC and ETH prices to study the trade-off between keeping a stablecoin close to its peg and preserving the volatile assets backing it.

The simulator compares the naive trader and two Bollinger rules on hourly BTC and ETH prices.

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
- **Reserve risk.** Record the first redemption the protocol cannot pay in full and the resulting shortfall. Estimate failure frequency across repeated runs of equal duration.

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
.\.venv\Scripts\python.exe -m price_window.coinbase --end 2026-12-28T15:00Z
```

The default start is 1 January 2017 at 00:00 UTC. The end is exclusive. Omit `--end` to include the latest completed hour, or supply `--start` and `--end` to request a shorter range.

| Product | Hourly candles | Missing hours |
| --- | ---: | ---: |
| BTC-USD | 87,518 | 49 |
| ETH-USD | 87,533 | 34 |

The snapshot covers 87,514 hours shared by both assets. Each download writes two CSV files and a JSON manifest to `data/raw/`. Timestamps are Unix seconds at the start of each hour. The downloader validates candle values, checks for conflicting duplicates and records missing hours without filling them.

Raw data stays local. Compare the SHA-256 hashes in the new manifest with [data/coinbase.json](data/coinbase.json) before reproducing an experiment. Over the 8,759 hours shared with Molinet's earlier dataset, the opening prices differ at two BTC and seven ETH timestamps.

Run the offline tests with

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

### Run the first simulation

With the snapshot files in `data/raw/`, run

```powershell
.\.venv\Scripts\python.exe -m price_window.simulator
```

The [simulator](src/price_window/simulator.py) runs each asset separately from January 2018 through the last completed hour in the snapshot. The trader starts with one backing coin and the protocol holds 100. The window half-width is 1% and there are no external fees.

The trader mints with its entire balance after an increase between consecutive hourly opens. It redeems when the payout exceeds the amount spent on that mint. A missing hour breaks the entry signal. If the reserve cannot cover a redemption, the protocol pays out what remains and the run stops. Otherwise the run ends at the last observation.

Use `--year 2025` to run one calendar year. Use `--bands 1` or `--bands 2` for the Bollinger rules. The default lookback is 24 hours. For example, `--bands 2 --lookback 72` uses the preceding three days.

The CSVs in `results/` record the action and balances after each observation. `value_at_quote` includes any open stablecoin position at the current redemption price, in backing coins. After a failed redemption, this value includes the unpaid claim. The backing balance shows what the trader actually received.

### Compare strategies, reserves and fees

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[plots]"
.\.venv\Scripts\python.exe -m price_window.experiments
.\.venv\Scripts\python.exe -m price_window.lookbacks
.\.venv\Scripts\python.exe -m price_window.plots
```

The [experiments](src/price_window/experiments.py) use hourly opens from January 2018 to 28 December 2026 at 14:00 UTC. Each asset has one continuous run and nine separate annual starts per setting. Each annual run resets capital, reserves and price history. The final year is partial.

The Bollinger traders mint when the current open exceeds the mean of the previous 24 hourly opens by more than one or two population standard deviations. They redeem at or below the mean, including at a loss. A missing hour resets the lookback. All traders invest their full balance at each mint.

The trader starts with one backing coin. Initial reserves range from 0.25 to 100 backing coins. The two fee experiments share the zero-cost baseline.

- **Protocol window**. Mint at `1 + epsilon` USD and redeem at `1 - epsilon` USD, with a half-width of 0%, 1%, 2% or 3%.
- **External fees**. Use a $1 mint and redemption price. Deduct 1%, 2% or 3% from the backing coins spent on minting and received on redemption. These fees leave the system.

The summary in `results/part_a/summary.csv` records balances, shortfalls, return and maximum drawdown. Returns are in backing coins and include open positions at the net redemption quote. For a failed redemption, the return and drawdown fields are blank because the remaining claim has no specified recovery value. The [lookback comparison](src/price_window/lookbacks.py) uses 12, 20, 24, 48, 72 and 168 hours at 0% and 1% protocol fees, with a 100:1 reserve ratio. Buy-and-hold keeps one backing coin and pays no protocol fees. Its return is zero in backing coins. In USD its return is the change in the backing price over the same dates. Both measures are in `results/part_a/lookbacks.csv`.

The plots are in `results/part_a/comparison.pdf`. The reserve requirement is the largest cumulative net payout to the trader on the continuous path. With no external fees and one coin of capital it equals the highest backing balance minus one, floored at zero. The annual failure graph counts runs with an unpaid redemption out of nine starts per setting. Each run stops at the first failure.

## Repository layout

| Path | Purpose |
| --- | --- |
| [src/price_window/](src/price_window/) | Coinbase downloader, protocol, simulator and experiments |
| [data/coinbase.json](data/coinbase.json) | Snapshot dates, row counts, missing hours and file hashes |
| `data/raw/` | Local downloads, excluded from Git |
| [pyproject.toml](pyproject.toml) | Package metadata and dependencies |

The [tests](tests/) run offline. Git ignores the generated CSVs in `results/`.

## Acknowledgements

Katherine Molinet shared the research repositories `reserve_coin_volatility` and `stablecoin-code`. They provide reference implementations for the paper's speculator and the hindsight benchmark respectively.
