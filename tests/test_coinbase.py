"""Offline checks for Coinbase candle boundaries and missing observations."""

import csv
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from price_window import coinbase


def candle(hour):
    # Coinbase returns timestamp, low, high, open, close and volume.
    return [hour * coinbase.HOUR, 90, 120, 100, 110, 5]


class CoinbaseTests(unittest.TestCase):
    def setUp(self):
        self.session = Mock()
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        raw = patch.object(coinbase, "RAW", Path(self.directory.name))
        raw.start()
        self.addCleanup(raw.stop)

    def test_start_inclusive_end_exclusive_across_batches(self):
        boundary = coinbase.BATCH_HOURS
        first, second = Mock(), Mock()
        first.json.return_value = [candle(boundary), candle(1), candle(0)]
        second.json.return_value = [candle(boundary + 1), candle(boundary)]
        self.session.get.side_effect = [first, second]

        rows = coinbase.download(
            self.session, "BTC-USD", 0, (boundary + 1) * coinbase.HOUR
        )

        self.assertEqual(set(rows), {0, coinbase.HOUR, boundary * coinbase.HOUR})
        self.assertEqual(rows[0], (100, 120, 90, 110, 5))
        self.assertEqual(self.session.get.call_count, 2)

    def test_missing_hour_is_reported_without_filling_it(self):
        self.session.get.return_value.json.return_value = [candle(2), candle(0)]
        end = 3 * coinbase.HOUR
        rows = coinbase.download(self.session, "ETH-USD", 0, end)
        summary = coinbase.save("ETH-USD", rows, 0, end)

        self.assertEqual(summary["missing_hours"], ["1970-01-01T01:00:00+00:00"])
        self.assertEqual(summary["rows"], 2)
        with Path(summary["path"]).open(newline="", encoding="utf-8") as file:
            timestamps = [int(row["timestamp"]) for row in csv.DictReader(file)]
        self.assertEqual(timestamps, [0, 2 * coinbase.HOUR])

    def test_missing_endpoint_rejects_incomplete_range(self):
        for hour in (0, 1):
            with self.subTest(hour=hour), self.assertRaisesRegex(ValueError, "endpoints"):
                rows = {hour * coinbase.HOUR: (100, 120, 90, 110, 5)}
                coinbase.save("BTC-USD", rows, 0, 2 * coinbase.HOUR)

    def test_invalid_candle_is_rejected(self):
        invalid = candle(0)
        invalid[3] = 121
        self.session.get.return_value.json.return_value = [invalid]
        with self.assertRaisesRegex(ValueError, "Invalid BTC-USD candle"):
            coinbase.download(self.session, "BTC-USD", 0, coinbase.HOUR)

    def test_conflicting_duplicate_is_rejected(self):
        duplicate = candle(0)
        duplicate[3] = 101
        self.session.get.return_value.json.return_value = [candle(0), duplicate]
        with self.assertRaisesRegex(ValueError, "Conflicting"):
            coinbase.download(self.session, "BTC-USD", 0, coinbase.HOUR)


if __name__ == "__main__":
    unittest.main()
