"""Minting and redemption for a stablecoin pegged at one US dollar."""

from dataclasses import dataclass
from math import isfinite


@dataclass
class Trader:
    backing: float
    stablecoins: float = 0.0

    def __post_init__(self):
        for balance in (self.backing, self.stablecoins):
            if not isfinite(balance) or balance < 0:
                raise ValueError("Balances must be finite and non-negative")


class InsufficientReserves(Exception):
    def __init__(self, payout: float, reserve: float):
        self.shortfall = payout - reserve
        super().__init__(f"Redemption shortfall of {self.shortfall} backing coins")


@dataclass
class Protocol:
    reserve: float
    epsilon: float

    def __post_init__(self):
        if not isfinite(self.reserve) or self.reserve < 0:
            raise ValueError("Reserve must be finite and non-negative")
        if not 0 <= self.epsilon < 1:
            raise ValueError("Window half-width must be in [0, 1)")

    def mint(self, trader: Trader, backing: float, price: float) -> float:
        """Spend backing coins at the current USD price and return stablecoins minted."""
        if not 0 < backing <= trader.backing:
            raise ValueError("Invalid amount of backing coins")
        if not isfinite(price) or price <= 0:
            raise ValueError("Price must be finite and positive")

        minted = backing * price / (1 + self.epsilon)
        trader.backing -= backing
        trader.stablecoins += minted
        self.reserve += backing
        return minted

    def redemption_value(self, stablecoins: float, price: float) -> float:
        """Quote a redemption in backing coins before checking reserve capacity."""
        if not isfinite(price) or price <= 0:
            raise ValueError("Price must be finite and positive")
        return stablecoins * (1 - self.epsilon) / price

    def redeem(self, trader: Trader, stablecoins: float, price: float) -> float:
        """Redeem stablecoins at the current USD price and return backing coins paid."""
        if not 0 < stablecoins <= trader.stablecoins:
            raise ValueError("Invalid amount of stablecoins")
        payout = self.redemption_value(stablecoins, price)
        if payout > self.reserve:
            raise InsufficientReserves(payout, self.reserve)

        trader.stablecoins -= stablecoins
        trader.backing += payout
        self.reserve -= payout
        return payout

    def settle_failed_redemption(self, trader: Trader, price: float) -> None:
        """Pay the remaining reserve against the trader's outstanding stablecoins."""
        owed = self.redemption_value(trader.stablecoins, price)
        if owed <= self.reserve:
            raise ValueError("The reserve can cover this redemption")
        trader.stablecoins *= 1 - self.reserve / owed
        trader.backing += self.reserve
        self.reserve = 0.0
