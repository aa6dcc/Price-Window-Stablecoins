"""Compare lookbacks with holding one backing coin over the same dates."""

import csv

from price_window.experiments import OUTPUT, STRATEGIES, samples, summary
from price_window.simulator import run, signals

LOOKBACKS = (12, 20, 24, 48, 72, 168)


def comparisons():
    for asset, period, sample in samples():
        print(asset, period, flush=True)
        start, finish = sample[0][1], sample[-1][1]
        for name, deviations in STRATEGIES.items():
            for hours in (LOOKBACKS if deviations else (0,)):
                observations = list(signals(sample, deviations, hours or 24))
                for fee in (0, 1):
                    history = run(observations, 100, 1, fee / 100, deviations, 0)
                    stats = summary(history, 100)
                    if stats["failed"]:
                        raise ValueError("Cannot compare a failed run with buy-and-hold")
                    yield {
                        "asset": asset,
                        "period": period,
                        "strategy": name,
                        "lookback_hours": hours,
                        "window_pct": fee,
                        "start_usd": start,
                        "end_usd": finish,
                        "hold_return_pct": 0.0,
                        "hold_usd_return_pct": 100 * (finish / start - 1),
                        "trader_usd_return_pct": 100 * (stats["end_value"] * finish / start - 1),
                        "required_reserve": max(0, max(row["backing"] for row in history) - 1),
                        **stats,
                    }


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    results = list(comparisons())
    with (OUTPUT / "lookbacks.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=results[0].keys())
        writer.writeheader()
        writer.writerows(results)
    print(f"{len(results)} comparisons")


if __name__ == "__main__":
    main()
