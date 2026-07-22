from typing import Dict, List

from ...core.types import Bar, Order, Portfolio, OrderSide
from ...core.multi_asset import MultiAssetStrategy


class BuyHoldPortfolioStrategy(MultiAssetStrategy):
    """Buy fixed weights on first bar and hold (no MA filter)."""

    def __init__(self, symbols: List[str], weights: Dict[str, float]):
        self.symbols = symbols
        self.weights = weights

    def init(self, portfolio: Portfolio):
        pass

    def on_start(self):
        pass

    def on_end(self, portfolio: Portfolio):
        pass

    def _allocation_orders(
        self, bars: Dict[str, Bar], portfolio: Portfolio
    ) -> List[Order]:
        orders: List[Order] = []
        total_value = portfolio.total_value * 0.99
        for sym in self.symbols:
            bar = bars[sym]
            target_value = total_value * self.weights.get(sym, 0.0)
            quantity = int(target_value / bar.close)
            while quantity > 0 and quantity * bar.close * 1.01 > target_value:
                quantity -= 1
            if quantity > 0:
                orders.append(Order(
                    symbol=sym,
                    side=OrderSide.BUY,
                    quantity=quantity,
                    timestamp=bar.timestamp,
                ))
        return orders

    def on_bars(self, bars: Dict[str, Bar], portfolio: Portfolio) -> List[Order]:
        if any(
            portfolio.get_position(sym) and portfolio.get_position(sym).quantity > 0
            for sym in self.symbols
        ):
            return []
        return self._allocation_orders(bars, portfolio)
