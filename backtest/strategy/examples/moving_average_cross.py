from typing import List
import pandas as pd

from ...core.types import Bar, Order, Portfolio, OrderSide
from ...core.interfaces import Strategy


class MovingAverageCrossStrategy(Strategy):
    '''
    Buy on golden cross, sell on death cross
    '''

    def __init__(
        self,
        symbol: str,
        fast_period: int = 10,
        slow_period: int = 30
    ):
        self.symbol = symbol
        self.fast_period = fast_period
        self.slow_period = slow_period
        self.bars: List[Bar] = []
        self.position = 0
        self._in_position = False

    def init(self, portfolio: Portfolio):
        self.bars = []
        self._in_position = False
        pos = portfolio.get_position(self.symbol)
        if pos:
            self.position = pos.quantity
            self._in_position = self.position > 0

    def on_start(self):
        pass

    def on_end(self, portfolio: Portfolio):
        pass

    def on_bar(self, bar: Bar, portfolio: Portfolio) -> List[Order]:
        self.bars.append(bar)

        pos = portfolio.get_position(self.symbol)
        in_position = pos is not None and pos.quantity > 0
        self._in_position = in_position
        self.position = pos.quantity if pos else 0

        if len(self.bars) < self.slow_period:
            return []

        closes = [b.close for b in self.bars]
        fast_ma = pd.Series(closes).rolling(self.fast_period).mean().iloc[-1]
        slow_ma = pd.Series(closes).rolling(self.slow_period).mean().iloc[-1]
        prev_fast_ma = pd.Series(closes[:-1]).rolling(self.fast_period).mean().iloc[-1]
        prev_slow_ma = pd.Series(closes[:-1]).rolling(self.slow_period).mean().iloc[-1]

        orders = []

        if prev_fast_ma <= prev_slow_ma and fast_ma > slow_ma:
            if not in_position:
                max_shares = int(portfolio.cash / bar.close / 100) * 100
                # Step down lots if next-bar open may exceed available cash
                while max_shares > 0 and max_shares * bar.close * 1.01 > portfolio.cash:
                    max_shares -= 100
                if max_shares > 0:
                    orders.append(Order(
                        symbol=self.symbol,
                        side=OrderSide.BUY,
                        quantity=max_shares,
                        timestamp=bar.timestamp
                    ))

        elif prev_fast_ma >= prev_slow_ma and fast_ma < slow_ma:
            if in_position and pos.quantity > 0:
                orders.append(Order(
                    symbol=self.symbol,
                    side=OrderSide.SELL,
                    quantity=pos.quantity,
                    timestamp=bar.timestamp
                ))

        return orders
