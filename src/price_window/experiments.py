"""Compare trading rules on the same historical prices, with and without annual resets."""

import csv
import json
from datetime import UTC, datetime
from itertools import groupby
from math import isclose
from pathlib import Path

from price_window.simulator import hourly_prices, run, signals

RATIOS = (0.25, 0.5, 1, 2, 5, 10, 100)
RATES = (0, 1, 2, 3)
STRATEGIES = {"Naive": None, "Bollinger 1": 1, "Bollinger 2": 2}
OUTPUT = Path("results/part_a")


def summary(history, reserve):
    peak = 1.0
    drawdown = fees = 0.0
    for row in history:
        fees += row["fee"]
        total = row["backing"] + row["reserve"] + fees
        if not isclose(total, reserve + 1, abs_tol=1e-10, rel_tol=1e-10):
            raise ArithmeticError("Backing coin accounting failed")
        value = row["value_at_quote"]
        peak = max(peak, value)
        drawdown = max(drawdown, 1 - value / peak)

    last = history[-1]
    failed = last["action"] == "failed_redemption"
    return {
        "hours_observed": len(history),
        "last_utc": datetime.fromtimestamp(last["timestamp"], UTC).isoformat(),
        "round_trips": sum(row["action"] == "redeem" for row in history),
        "failed": int(failed),
        "shortfall": last["shortfall"],
        "min_reserve": min(reserve, min(row["reserve"] for row in history)),
        "end_reserve": last["reserve"],
        "end_value": None if failed else last["value_at_quote"],
        "end_backing": last["backing"],
        "end_stablecoins": last["stablecoins"],
        "external_fees_paid": fees,
        "return_pct": None if failed else 100 * (last["value_at_quote"] - 1),
        "max_drawdown_pct": None if failed else 100 * drawdown,
    }


def samples():
    snapshot = json.loads(Path("data/coinbase.json").read_text(encoding="utf-8"))
    for product, data in snapshot["products"].items():
        prices = list(hourly_prices(data))
        years = groupby(prices, key=lambda row: datetime.fromtimestamp(row[0], UTC).year)
        periods = [("full", prices)] + [(str(year), list(rows)) for year, rows in years]
        for period, sample in periods:
            yield product.split("-")[0], period, sample


def experiments():
    for asset, period, sample in samples():
        print(asset, period, flush=True)
        for name, deviations in STRATEGIES.items():
            observations = list(signals(sample, deviations))
            for ratio in RATIOS:
                for rate in RATES:
                    # The zero-fee case is common to both comparisons.
                    cases = [(rate, 0)]
                    if rate:
                        cases.append((0, rate))
                    for window, external in cases:
                        history = run(observations, ratio, 1, window / 100, deviations, external / 100)
                        yield {
                            "asset": asset,
                            "period": period,
                            "strategy": name,
                            "reserve_to_capital": ratio,
                            "window_pct": window,
                            "external_pct": external,
                            **summary(history, ratio),
                        }


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    results = list(experiments())
    with (OUTPUT / "summary.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=results[0].keys())
        writer.writeheader()
        writer.writerows(results)
    print(f"{len(results)} runs")


if __name__ == "__main__":
    main()
