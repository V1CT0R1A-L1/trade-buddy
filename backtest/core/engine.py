from datetime import datetime
from typing import List, Dict, Type
import pandas as pd

from .interfaces import DataSource, Strategy, Broker
from .types import Bar, Order, BacktestResult, Fill


class BacktestEngine:
    '''
    Backtest engine - control the overall flow
    '''

    def __init__(
        self,
        data_source: DataSource,
        broker: Broker,
        strategy: Strategy
    ):
        self.data_source = data_source
        self.broker = broker
        self.strategy = strategy

        self.equity_curve: List[tuple[datetime, float]] = []
        self.all_orders: List[Order] = []
        self.all_fills: List[Fill] = []

    def run(
        self,
        symbol: str,
        start: datetime,
        end: datetime,
        interval: str = "1d"
    ) -> BacktestResult:

        # 1. Get data
        df = self.data_source.get_bars(symbol, start, end, interval)
        if df.empty:
            raise ValueError(f"No data for {symbol}")

        # 2. Initialize strategy
        initial_portfolio = self.broker.get_portfolio()
        self.strategy.init(initial_portfolio)
        self.strategy.on_start()

        # 3. Backtest each bar
        pending_orders: List[Order] = []

        for idx, row in df.iterrows():
            timestamp = row['timestamp']

            # Build Bar object
            bar = Bar(
                symbol=symbol,
                timestamp=timestamp,
                open=float(row['open']),
                high=float(row['high']),
                low=float(row['low']),
                close=float(row['close']),
                volume=int(row['volume'])
            )

            # Fill orders queued on the previous bar at this bar's open
            for order in pending_orders:
                fill = self.broker.submit_order_with_price(
                    order, bar.open, timestamp
                )
                if fill:
                    self.all_fills.append(fill)
            pending_orders = []

            # Mark to market at bar close for portfolio valuation
            self.broker.update_market_price(symbol, bar.close, timestamp)

            # Get current portfolio (for strategy)
            current_portfolio = self.broker.get_portfolio_at_time(timestamp)

            # Call strategy at bar close; orders fill on next bar's open
            orders = self.strategy.on_bar(bar, current_portfolio)
            self.all_orders.extend(orders)
            pending_orders.extend(orders)

            # Record equity curve at bar close
            updated_portfolio = self.broker.get_portfolio_at_time(timestamp)
            self.equity_curve.append((timestamp, updated_portfolio.total_value))

        # 4. Backtest end
        self.strategy.on_end(self.broker.get_portfolio())

        # 5. Calculate performance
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
            equity_curve=self.equity_curve
        )
        result.calculate_metrics()

        return result
