from typing import List

from ...core.types import Bar, Order, Portfolio, OrderSide
from ...core.interfaces import Strategy


class BuyAndHoldStrategy(Strategy):

    def __init__(self, symbol: str, invest_ratio: float = 1.0):
        self.symbol = symbol
        self.invest_ratio = invest_ratio

    def init(self, portfolio: Portfolio):
        pass

    def on_start(self):
        pass

    def on_end(self, portfolio: Portfolio):
        pass

    def on_bar(self, bar: Bar, portfolio: Portfolio) -> List[Order]:
        pos = portfolio.get_position(self.symbol)
        if pos and pos.quantity > 0:
            return []

        cash_to_use = portfolio.cash * self.invest_ratio * 0.99
        max_shares = int(cash_to_use / bar.close)
        while max_shares > 0 and max_shares * bar.close * 1.01 > portfolio.cash:
            max_shares -= 1
        if max_shares > 0:
            return [Order(
                symbol=self.symbol,
                side=OrderSide.BUY,
                quantity=max_shares,
                timestamp=bar.timestamp,
            )]
        return []
