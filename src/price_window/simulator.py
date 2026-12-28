"""Run the first rule-based trader on hourly BTC and ETH opening prices."""

import argparse
import csv
import hashlib
import json
from collections import deque
from datetime import UTC, datetime
from math import isfinite
from pathlib import Path
from statistics import fmean, pstdev

from price_window.coinbase import HOUR, utc_hour
from price_window.protocol import InsufficientReserves, Protocol, Trader


def hourly_prices(snapshot, year=None, field="open", skip_hour=None):
    path = Path(snapshot["path"])
    if hashlib.sha256(path.read_bytes()).hexdigest() != snapshot["sha256"]:
        raise ValueError(f"Snapshot checksum mismatch for {path}")

    if year is not None and year < 2018:
        raise ValueError("The simulation starts in 2018")
    start = int(datetime(year or 2018, 1, 1, tzinfo=UTC).timestamp())
    end = int(datetime(year + 1, 1, 1, tzinfo=UTC).timestamp()) if year else None
    with path.open(newline="", encoding="utf-8") as file:
        for row in csv.DictReader(file):
            timestamp = int(row["timestamp"])
            if end is not None and timestamp >= end:
                break
            if timestamp == skip_hour:
                continue
            if timestamp >= start:
                yield timestamp, float(row[field])


def signals(prices, deviations=None, lookback=24):
    """Use the preceding consecutive hours, excluding the current price."""
    if lookback < 2:
        raise ValueError("The lookback must be at least two hours")
    recent = deque(maxlen=lookback)
    previous = None
    for timestamp, price in prices:
        if not isfinite(price) or price <= 0:
            raise ValueError("Expected a positive, finite price")
        if previous is not None:
            if timestamp <= previous:
                raise ValueError("Prices must be in chronological order")
            if timestamp - previous != HOUR:
                recent.clear()

        mint = redeem = False
        if deviations is None:
            mint = bool(recent) and price > recent[-1]
        elif len(recent) == lookback:
            mean = fmean(recent)
            mint = price > mean + deviations * pstdev(recent)
            redeem = price <= mean
        yield timestamp, price, mint, redeem
        recent.append(price)
        previous = timestamp


def simulate(prices, reserve=100, capital=1, epsilon=0.01, deviations=None, external_fee=0, lookback=24):
    return run(signals(prices, deviations, lookback), reserve, capital, epsilon, deviations, external_fee)


def run(observations, reserve, capital, epsilon, deviations, external_fee):
    if not 0 <= external_fee < 1:
        raise ValueError("External fee must be in [0, 1)")
    if capital <= 0:
        raise ValueError("Starting capital must be positive")
    protocol = Protocol(reserve, epsilon)
    trader = Trader(capital)
    history = []
    spent = 0.0

    for timestamp, price, mint, redeem in observations:
        action = "wait"
        shortfall = fee = 0.0
        if trader.stablecoins:
            payout = protocol.redemption_value(trader.stablecoins, price)
            if deviations is None:
                redeem = payout * (1 - external_fee) > spent
            if redeem:
                try:
                    protocol.redeem(trader, trader.stablecoins, price)
                    action = "redeem"
                except InsufficientReserves as failure:
                    action = "failed_redemption"
                    shortfall = failure.shortfall
                    protocol.settle_failed_redemption(trader, price)
                fee = trader.backing * external_fee
                trader.backing -= fee
        elif mint:
            spent = trader.backing
            fee = spent * external_fee
            trader.backing -= fee
            protocol.mint(trader, trader.backing, price)
            action = "mint"

        value = trader.backing + protocol.redemption_value(trader.stablecoins, price) * (1 - external_fee)
        history.append({
            "timestamp": timestamp,
            "price": price,
            "action": action,
            "backing": trader.backing,
            "stablecoins": trader.stablecoins,
            "value_at_quote": value,
            "reserve": protocol.reserve,
            "shortfall": shortfall,
            "fee": fee,
        })
        if shortfall:
            break

    if not history:
        raise ValueError("No prices for the requested period")
    return history


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--year", type=int, help="Run a single UTC year")
    parser.add_argument("--bands", type=int, choices=[1, 2], help="Bollinger entry in standard deviations")
    parser.add_argument("--lookback", type=int, default=24, help="Hours used for Bollinger bands")
    parser.add_argument("--close", action="store_true", help="Use closing prices instead of opens")
    parser.add_argument("--skip-hour", type=utc_hour, help="Exclude one UTC hour (YYYY-MM-DDTHH:MMZ)")
    args = parser.parse_args()
    snapshot = json.loads(Path("data/coinbase.json").read_text(encoding="utf-8"))
    output = Path("results")
    output.mkdir(exist_ok=True)
    field = "close" if args.close else "open"
    skip = int(args.skip_hour.timestamp()) if args.skip_hour else None
    period = args.year if args.year is not None else "since_2018"
    suffix = "_close" if args.close else ""
    if args.bands:
        suffix += f"_band_{args.bands}_{args.lookback}h"
    if skip is not None:
        suffix += f"_skip_{skip}"

    for product, data in snapshot["products"].items():
        history = simulate(hourly_prices(data, args.year, field, skip), deviations=args.bands, lookback=args.lookback)
        path = output / f"{product}_{period}{suffix}.csv"
        with path.open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=history[0].keys())
            writer.writeheader()
            writer.writerows(history)

        last = history[-1]
        trades = sum(row["action"] == "redeem" for row in history)
        minimum = min(row["reserve"] for row in history)
        print(f"{product}: {trades} round trips, minimum reserve {minimum:.4f}")
        print(f"Final reserve {last['reserve']:.4f}, shortfall {last['shortfall']:.4f}")
        if last["shortfall"]:
            failure_time = datetime.fromtimestamp(last["timestamp"], UTC)
            print(f"Failed redemption at {failure_time}. Trader received {last['backing']:.4f} backing coins.")
        else:
            print(f"Trader value at redemption quote: {last['value_at_quote']:.6g} backing coins")
        print(path)


if __name__ == "__main__":
    main()
