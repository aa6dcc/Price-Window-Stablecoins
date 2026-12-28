import unittest

from price_window.simulator import simulate


class SimulatorTests(unittest.TestCase):
    def test_round_trip_and_open_position(self):
        prices = [(0, 100), (3600, 101), (7200, 100), (10800, 90), (14400, 91)]
        history = simulate(prices)
        self.assertEqual(
            [row["action"] for row in history],
            ["wait", "mint", "wait", "redeem", "mint"],
        )
        self.assertAlmostEqual(history[2]["value_at_quote"], 0.99)
        self.assertAlmostEqual(history[3]["backing"], 1.1)
        self.assertAlmostEqual(history[3]["reserve"], 99.9)
        for row in history:
            self.assertAlmostEqual(row["backing"] + row["reserve"], 101)

    def test_missing_hour_does_not_trigger_mint(self):
        history = simulate([(0, 100), (7200, 101), (10800, 102)])
        self.assertEqual([row["action"] for row in history], ["wait", "wait", "mint"])

    def test_failed_redemption_stops_run(self):
        history = simulate([(0, 100), (3600, 101), (7200, 90), (10800, 80)], reserve=0)
        self.assertEqual(len(history), 3)
        self.assertEqual(history[-1]["action"], "failed_redemption")
        self.assertAlmostEqual(history[-1]["shortfall"], 0.1)
        self.assertEqual(history[-1]["reserve"], 0)
        self.assertEqual(history[-1]["backing"], 1)
        self.assertAlmostEqual(history[-1]["stablecoins"], 100 - 90 / 0.99)
        self.assertAlmostEqual(history[-1]["value_at_quote"], 1.1)

    def test_future_prices_do_not_change_earlier_decisions(self):
        prices = [(0, 100), (3600, 101), (7200, 90)]
        self.assertEqual(simulate(prices[:2]), simulate(prices)[:2])

    def test_bands_exclude_current_price_and_allow_losing_exit(self):
        prices = [(i * 3600, 99 if i % 2 else 101) for i in range(24)]
        prices.extend([(86400, 101.5), (90000, 100)])
        narrow = simulate(prices, deviations=1, epsilon=0.01)
        wide = simulate(prices, deviations=2, epsilon=0.01)
        self.assertEqual([r["action"] for r in narrow[-2:]], ["mint", "redeem"])
        self.assertEqual(wide[-2]["action"], "wait")
        self.assertAlmostEqual(narrow[-1]["backing"], 101.5 * 0.99 / 101)
        self.assertLess(narrow[-1]["backing"], 1)

    def test_gap_restarts_band_lookback(self):
        prices = [(i * 3600, 100) for i in range(24)]
        prices.append((25 * 3600, 110))
        self.assertEqual(simulate(prices, deviations=1)[-1]["action"], "wait")

    def test_external_fees_leave_the_system(self):
        prices = [(0, 100), (3600, 101), (7200, 90)]
        history = simulate(prices, reserve=1, epsilon=0, external_fee=0.02)
        payout = 0.98 * 101 / 90
        self.assertAlmostEqual(history[-1]["backing"], payout * 0.98)
        self.assertAlmostEqual(history[-1]["reserve"], 1.98 - payout)
        self.assertAlmostEqual(sum(r["fee"] for r in history), 0.02 + payout * 0.02)

    def test_shorter_lookback_uses_only_prior_prices(self):
        prices = [(0, 90), (3600, 100), (7200, 101)]
        short = simulate(prices, deviations=1, lookback=2)
        self.assertEqual(short[-1]["action"], "mint")
        self.assertEqual(simulate(prices, deviations=1)[-1]["action"], "wait")
        with self.assertRaises(ValueError):
            simulate(prices, deviations=1, lookback=1)
