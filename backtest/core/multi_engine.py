from datetime import datetime, timedelta
from typing import Dict, List, Optional

import pandas as pd

from .interfaces import DataSource, Broker, CommissionFunc
from .multi_asset import MultiAssetStrategy
from .types import Bar, Order, BacktestResult, Fill


def _warmup_start(start: datetime, ma_period: int) -> datetime:
    """Pull extra history so MA can be ready near `start`."""
    return start - timedelta(days=int(ma_period * 2.5))


def align_bars(
    data_source: DataSource,
    symbols: List[str],
    start: datetime,
    end: datetime,
    warmup_start: Optional[datetime] = None,
) -> pd.DataFrame:
    """Inner-join daily bars across symbols on timestamp."""
    load_start = warmup_start or start
    frames = []
    for sym in symbols:
        df = data_source.get_bars(sym, load_start, end)
        if df.empty:
            raise ValueError(f"No data for {sym}")
        df = df.set_index("timestamp")
        renamed = df[["open", "high", "low", "close", "volume"]].rename(
            columns=lambda c: f"{sym}_{c}"
        )
        frames.append(renamed)

    merged = pd.concat(frames, axis=1, join="inner").sort_index()
    if merged.empty:
        raise ValueError("No overlapping dates across symbols")
    return merged


class MultiAssetBacktestEngine:
    def __init__(
        self,
        data_source: DataSource,
        broker: Broker,
        strategy: MultiAssetStrategy,
        symbols: List[str],
        signal_symbol: str = "QQQ",
        ma_period: int = 200,
    ):
        self.data_source = data_source
        self.broker = broker
        self.strategy = strategy
        self.symbols = symbols
        self.signal_symbol = signal_symbol
        self.ma_period = ma_period

        self.equity_curve: List[tuple[datetime, float]] = []
        self.all_orders: List[Order] = []
        self.all_fills: List[Fill] = []

    def _row_to_bars(self, timestamp: datetime, row: pd.Series) -> Dict[str, Bar]:
        bars: Dict[str, Bar] = {}
        for sym in self.symbols:
            bars[sym] = Bar(
                symbol=sym,
                timestamp=timestamp,
                open=float(row[f"{sym}_open"]),
                high=float(row[f"{sym}_high"]),
                low=float(row[f"{sym}_low"]),
                close=float(row[f"{sym}_close"]),
                volume=int(row[f"{sym}_volume"]),
            )
        return bars

    def run(
        self,
        start: datetime,
        end: datetime,
        record_from: Optional[datetime] = None,
    ) -> BacktestResult:
        warmup_start = _warmup_start(start, self.ma_period)
        merged = align_bars(
            self.data_source,
            self.symbols,
            start,
            end,
            warmup_start=warmup_start,
        )

        record_from = record_from or start

        initial_portfolio = self.broker.get_portfolio()
        self.strategy.init(initial_portfolio)
        self.strategy.on_start()

        pending_orders: List[Order] = []

        for timestamp, row in merged.iterrows():
            ts = timestamp.to_pydatetime() if hasattr(timestamp, "to_pydatetime") else timestamp
            bars = self._row_to_bars(ts, row)

            for order in pending_orders:
                sym = order.symbol
                fill_price = float(row[f"{sym}_open"])
                fill = self.broker.submit_order_with_price(order, fill_price, ts)
                if fill:
                    self.all_fills.append(fill)
            pending_orders = []

            for sym in self.symbols:
                self.broker.update_market_price(sym, float(row[f"{sym}_close"]), ts)

            portfolio = self.broker.get_portfolio_at_time(ts)
            orders = self.strategy.on_bars(bars, portfolio)
            self.all_orders.extend(orders)
            pending_orders.extend(orders)

            if ts >= record_from:
                updated = self.broker.get_portfolio_at_time(ts)
                self.equity_curve.append((ts, updated.total_value))

        self.strategy.on_end(self.broker.get_portfolio())

        final_portfolio = self.broker.get_portfolio()
        initial_value = self.broker.initial_cash
        final_value = final_portfolio.total_value
        total_return = (final_value - initial_value) / initial_value

        result = BacktestResult(
            initial_cash=initial_value,
            final_cash=final_portfolio.cash,
            final_value=final_value,
            total_return=total_return,
            trades=self.all_fills,
            equity_curve=self.equity_curve,
        )
        result.calculate_metrics()
        return result
