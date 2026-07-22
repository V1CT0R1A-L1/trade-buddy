from typing import Dict, List

import pandas as pd

from ...core.types import Bar, Order, Portfolio, OrderSide
from ...core.multi_asset import MultiAssetStrategy


class QqqMa200PortfolioStrategy(MultiAssetStrategy):
    """
    QQQ MA200 signal for all legs. When above MA: hold a fixed weight mix of
    QQQ / QLD / TQQQ. When below: all cash. Optional yearly rebalance while invested.
    """

    def __init__(
        self,
        symbols: List[str],
        weights: Dict[str, float],
        ma_period: int = 200,
        signal_symbol: str = "QQQ",
        rebalance_yearly: bool = False,
        invest_ratio: float = 1.0,
    ):
        self.symbols = symbols
        self.weights = weights
        self.ma_period = ma_period
        self.signal_symbol = signal_symbol
        self.rebalance_yearly = rebalance_yearly
        self.invest_ratio = invest_ratio

        self._qqq_closes: List[float] = []
        self._was_above_ma = False
        self._last_rebalance_year: int | None = None

    def init(self, portfolio: Portfolio):
        self._qqq_closes = []
        self._was_above_ma = False
        self._last_rebalance_year = None

    def on_start(self):
        pass

    def on_end(self, portfolio: Portfolio):
        pass

    def _above_ma(self, signal_bar: Bar) -> bool:
        self._qqq_closes.append(signal_bar.close)
        if len(self._qqq_closes) < self.ma_period:
            return False
        ma = pd.Series(self._qqq_closes).rolling(self.ma_period).mean().iloc[-1]
        return signal_bar.close > ma

    def _in_market(self, portfolio: Portfolio) -> bool:
        return any(
            portfolio.get_position(sym) and portfolio.get_position(sym).quantity > 0
            for sym in self.symbols
        )

    def _sell_all_orders(self, portfolio: Portfolio, bars: Dict[str, Bar]) -> List[Order]:
        orders: List[Order] = []
        for sym in self.symbols:
            pos = portfolio.get_position(sym)
            if pos and pos.quantity > 0:
                orders.append(Order(
                    symbol=sym,
                    side=OrderSide.SELL,
                    quantity=pos.quantity,
                    timestamp=bars[sym].timestamp,
                ))
        return orders

    def _allocation_orders(
        self,
        bars: Dict[str, Bar],
        portfolio: Portfolio,
        target_invest_fraction: float,
    ) -> List[Order]:
        """Rebalance toward target weights using total portfolio value."""
        orders: List[Order] = []
        total_value = portfolio.total_value * target_invest_fraction * 0.99

        # Sell overweight first to free cash
        for sym in self.symbols:
            bar = bars[sym]
            pos = portfolio.get_position(sym)
            current_qty = pos.quantity if pos else 0
            target_value = total_value * self.weights.get(sym, 0.0)
            current_value = current_qty * bar.close
            diff_value = target_value - current_value

            if diff_value < -bar.close and current_qty > 0:
                sell_qty = min(current_qty, int((-diff_value) / bar.close))
                if sell_qty > 0:
                    orders.append(Order(
                        symbol=sym,
                        side=OrderSide.SELL,
                        quantity=sell_qty,
                        timestamp=bar.timestamp,
                    ))

        # Buys after sells (engine fills same next open; we approximate with closes)
        for sym in self.symbols:
            bar = bars[sym]
            pos = portfolio.get_position(sym)
            current_qty = pos.quantity if pos else 0
            target_value = total_value * self.weights.get(sym, 0.0)
            current_value = current_qty * bar.close
            diff_value = target_value - current_value

            if diff_value > bar.close:
                buy_qty = int(diff_value / bar.close)
                if buy_qty > 0:
                    orders.append(Order(
                        symbol=sym,
                        side=OrderSide.BUY,
                        quantity=buy_qty,
                        timestamp=bar.timestamp,
                    ))

        return orders

    def on_bars(self, bars: Dict[str, Bar], portfolio: Portfolio) -> List[Order]:
        signal_bar = bars[self.signal_symbol]
        above_ma = self._above_ma(signal_bar)
        in_market = self._in_market(portfolio)
        year = signal_bar.timestamp.year

        if not above_ma:
            self._was_above_ma = False
            if in_market:
                return self._sell_all_orders(portfolio, bars)
            return []

        if not in_market:
            self._was_above_ma = True
            self._last_rebalance_year = year
            return self._allocation_orders(bars, portfolio, self.invest_ratio)

        if (
            self.rebalance_yearly
            and self._last_rebalance_year is not None
            and year > self._last_rebalance_year
        ):
            self._last_rebalance_year = year
            return self._allocation_orders(bars, portfolio, self.invest_ratio)

        self._was_above_ma = True
        return []
