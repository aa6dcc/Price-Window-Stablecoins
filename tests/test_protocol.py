import unittest

from price_window.protocol import InsufficientReserves, Protocol, Trader


class ProtocolTests(unittest.TestCase):
    def test_round_trip(self):
        protocol = Protocol(reserve=100, epsilon=0.01)
        trader = Trader(backing=1)

        minted = protocol.mint(trader, backing=1, price=101)
        self.assertAlmostEqual(minted, 100)
        self.assertEqual(trader.backing, 0)
        self.assertEqual(protocol.reserve, 101)

        paid = protocol.redeem(trader, stablecoins=minted, price=90)
        self.assertAlmostEqual(paid, 1.1)
        self.assertAlmostEqual(trader.backing, 1.1)
        self.assertEqual(trader.stablecoins, 0)
        self.assertAlmostEqual(protocol.reserve, 99.9)

    def test_failed_redemption_leaves_balances_unchanged(self):
        protocol = Protocol(reserve=0, epsilon=0.01)
        trader = Trader(backing=1)
        minted = protocol.mint(trader, backing=1, price=101)

        with self.assertRaises(InsufficientReserves) as failure:
            protocol.redeem(trader, stablecoins=minted, price=90)

        self.assertAlmostEqual(failure.exception.shortfall, 0.1)
        self.assertEqual(protocol.reserve, 1)
        self.assertEqual(trader.backing, 0)
        self.assertEqual(trader.stablecoins, minted)

    def test_exact_reserve_can_be_redeemed(self):
        protocol = Protocol(reserve=1, epsilon=0)
        trader = Trader(backing=0, stablecoins=100)
        protocol.redeem(trader, stablecoins=100, price=100)
        self.assertEqual(protocol.reserve, 0)
        self.assertEqual(trader.backing, 1)

    def test_invalid_trades_leave_balances_unchanged(self):
        protocol = Protocol(reserve=10, epsilon=0.01)
        trader = Trader(backing=1, stablecoins=10)
        with self.assertRaises(ValueError):
            protocol.mint(trader, backing=2, price=100)
        with self.assertRaises(ValueError):
            protocol.redeem(trader, stablecoins=11, price=100)
        with self.assertRaises(ValueError):
            protocol.mint(trader, backing=1, price=0)
        self.assertEqual(trader, Trader(backing=1, stablecoins=10))
        self.assertEqual(protocol.reserve, 10)
