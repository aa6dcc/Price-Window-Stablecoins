"""Download completed hourly USD candles from Coinbase Exchange."""

import argparse
import csv
import hashlib
import json
import math
from datetime import UTC, datetime
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter, Retry

HOUR = 3600
BATCH_HOURS = 288
Candle = tuple[float, float, float, float, float]
PRODUCTS = ("BTC-USD", "ETH-USD")
START = datetime(2017, 1, 1, tzinfo=UTC)
RAW = Path("data/raw")


def utc_hour(value: str) -> datetime:
    return datetime.strptime(value, "%Y-%m-%dT%H:%MZ").replace(tzinfo=UTC)


def download(session: requests.Session, product: str, start: int, end: int) -> dict[int, Candle]:
    """Collect candles in [start, end), keyed by their opening timestamps."""
    url = f"https://api.exchange.coinbase.com/products/{product}/candles"
    candles = {}
    # Leave room for the inclusive endpoint and filter it out locally.
    span = BATCH_HOURS * HOUR
    for left in range(start, end, span):
        right = min(left + span, end)
        response = session.get(
            url,
            params={
                "start": datetime.fromtimestamp(left, UTC).isoformat(),
                "end": datetime.fromtimestamp(right, UTC).isoformat(),
                "granularity": HOUR,
            },
            timeout=30,
        )
        response.raise_for_status()
        for timestamp, low, high, opening, close, volume in response.json():
            if not isinstance(timestamp, int):
                raise ValueError(f"Invalid {product} timestamp: {timestamp}")
            if not left <= timestamp < right:
                continue
            values = (opening, high, low, close, volume)
            if (
                timestamp % HOUR
                or not all(map(math.isfinite, values))
                or not 0 < low <= min(opening, close)
                or max(opening, close) > high
                or volume < 0
            ):
                raise ValueError(f"Invalid {product} candle at {timestamp}")
            if timestamp in candles and candles[timestamp] != values:
                raise ValueError(f"Conflicting {product} candles at {timestamp}")
            candles[timestamp] = values
    return candles


def save(product: str, candles: dict[int, Candle], start: int, end: int) -> dict:
    missing = [t for t in range(start, end, HOUR) if t not in candles]
    if not candles or start in missing or end - HOUR in missing:
        raise ValueError(f"{product} does not cover the requested endpoints")
    RAW.mkdir(parents=True, exist_ok=True)
    path = RAW / f"{product}_{start}_{end}.csv"
    temporary = path.with_suffix(".tmp")
    with temporary.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["timestamp", "open", "high", "low", "close", "volume"])
        for timestamp in sorted(candles):
            writer.writerow([timestamp, *candles[timestamp]])
    temporary.replace(path)
    return {
        "path": path.as_posix(),
        "rows": len(candles),
        "missing_hours": [datetime.fromtimestamp(t, UTC).isoformat() for t in missing],
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }


def main() -> None:
    latest = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", type=utc_hour, default=START, help="Inclusive UTC start (YYYY-MM-DDTHH:MMZ)")
    parser.add_argument("--end", type=utc_hour, default=latest, help="Exclusive UTC end (YYYY-MM-DDTHH:MMZ)")
    args = parser.parse_args()
    if not args.start < args.end <= latest or args.start.minute or args.end.minute:
        parser.error("Use whole UTC hours with start < end <= current hour")

    start, end = int(args.start.timestamp()), int(args.end.timestamp())
    manifest = {
        "source": "https://api.exchange.coinbase.com/products/{product_id}/candles",
        "start_inclusive": args.start.isoformat(),
        "end_exclusive": args.end.isoformat(),
        "interval_seconds": HOUR,
        "products": {},
    }
    retry = Retry(
        total=5, backoff_factor=1, status_forcelist=[429, 500, 502, 503, 504]
    )
    with requests.Session() as session:
        session.mount("https://", HTTPAdapter(max_retries=retry))
        for product in PRODUCTS:
            print(f"Fetching {product} from {args.start} to {args.end}", flush=True)
            candles = download(session, product, start, end)
            summary = save(product, candles, start, end)
            manifest["products"][product] = summary
            print(f"{product}: {len(candles)} rows, {len(summary['missing_hours'])} gaps")
    output = RAW / f"coinbase_{start}_{end}.json"
    output.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(output)


if __name__ == "__main__":
    main()
