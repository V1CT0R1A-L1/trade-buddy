from typing import Dict, List

import pandas as pd

from ...core.types import Bar, Order, Portfolio, OrderSide
from ...core.interfaces import Strategy
from ...core.multi_asset import MultiAssetStrategy


class Ma200QqqSignalLegStrategy(MultiAssetStrategy):
    """
    Trade one symbol (QLD/TQQQ/QQQ) using QQQ's MA200 as the signal.
    Engine must include QQQ in the symbol list for pricing.
    """

    def __init__(
        self,
        trade_symbol: str,
        ma_period: int = 200,
        signal_symbol: str = "QQQ",
        invest_ratio: float = 1.0,
    ):
        self.trade_symbol = trade_symbol
        self.ma_period = ma_period
        self.signal_symbol = signal_symbol
        self.invest_ratio = invest_ratio
        self._qqq_closes: List[float] = []

    def init(self, portfolio: Portfolio):
        self._qqq_closes = []

    def on_start(self):
        pass

    def on_end(self, portfolio: Portfolio):
        pass

    def on_bars(self, bars: Dict[str, Bar], portfolio: Portfolio) -> List[Order]:
        signal_bar = bars[self.signal_symbol]
        trade_bar = bars[self.trade_symbol]

        self._qqq_closes.append(signal_bar.close)
        if len(self._qqq_closes) < self.ma_period:
            return []

        ma = pd.Series(self._qqq_closes).rolling(self.ma_period).mean().iloc[-1]
        above_ma = signal_bar.close > ma

        pos = portfolio.get_position(self.trade_symbol)
        in_position = pos is not None and pos.quantity > 0

        if above_ma and not in_position:
            cash_to_use = portfolio.cash * self.invest_ratio * 0.99
            quantity = int(cash_to_use / trade_bar.close)
            if quantity > 0:
                return [Order(
                    symbol=self.trade_symbol,
                    side=OrderSide.BUY,
                    quantity=quantity,
                    timestamp=trade_bar.timestamp,
                )]

        if not above_ma and in_position:
            return [Order(
                symbol=self.trade_symbol,
                side=OrderSide.SELL,
                quantity=pos.quantity,
                timestamp=trade_bar.timestamp,
            )]

        return []


class Ma200TrendStrategy(Strategy):
    """
    All-in when close is above MA; all-out when below.
    Set use_qqq_signal=True for QLD/TQQQ — feed QQQ closes via feed_qqq_close().
    """

    def __init__(
        self,
        symbol: str,
        ma_period: int = 200,
        invest_ratio: float = 1.0,
        use_qqq_signal: bool = False,
    ):
        self.symbol = symbol
        self.ma_period = ma_period
        self.invest_ratio = invest_ratio
        self.use_qqq_signal = use_qqq_signal
        self.closes: List[float] = []
        self._qqq_closes: List[float] = []

    def init(self, portfolio: Portfolio):
        self.closes = []
        self._qqq_closes = []

    def on_start(self):
        pass

    def on_end(self, portfolio: Portfolio):
        pass

    def feed_qqq_close(self, close: float):
        if self.use_qqq_signal:
            self._qqq_closes.append(close)

    def on_bar(self, bar: Bar, portfolio: Portfolio) -> List[Order]:
        if self.use_qqq_signal:
            closes_for_ma = self._qqq_closes
            if len(closes_for_ma) < self.ma_period:
                return []
            ma = pd.Series(closes_for_ma).rolling(self.ma_period).mean().iloc[-1]
            above_ma = closes_for_ma[-1] > ma
        else:
            self.closes.append(bar.close)
            if len(self.closes) < self.ma_period:
                return []
            ma = pd.Series(self.closes).rolling(self.ma_period).mean().iloc[-1]
            above_ma = bar.close > ma

        pos = portfolio.get_position(self.symbol)
        in_position = pos is not None and pos.quantity > 0

        if above_ma and not in_position:
            cash_to_use = portfolio.cash * self.invest_ratio * 0.99
            quantity = int(cash_to_use / bar.close)
            if quantity > 0:
                return [Order(
                    symbol=self.symbol,
                    side=OrderSide.BUY,
                    quantity=quantity,
                    timestamp=bar.timestamp,
                )]

        if not above_ma and in_position:
            return [Order(
                symbol=self.symbol,
                side=OrderSide.SELL,
                quantity=pos.quantity,
                timestamp=bar.timestamp,
            )]

        return []
