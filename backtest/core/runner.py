from datetime import datetime
from typing import Callable, Dict, List, Optional

from .engine import BacktestEngine
from .multi_engine import MultiAssetBacktestEngine
from .interfaces import DataSource, Strategy, CommissionFunc
from .multi_asset import MultiAssetStrategy
from .types import BacktestResult
from ..broker.simple_broker import SimpleBroker


def run_backtest(
    data_source: DataSource,
    strategy: Strategy,
    symbol: str,
    start: datetime,
    end: datetime,
    initial_cash: float,
    commission_func: Optional[CommissionFunc] = None,
) -> BacktestResult:
    """Run a single backtest with a fresh broker instance."""
    broker = SimpleBroker(initial_cash=initial_cash, commission_func=commission_func)
    engine = BacktestEngine(data_source, broker, strategy)
    return engine.run(symbol, start, end)


def run_strategy_comparison(
    data_source: DataSource,
    strategies: Dict[str, Strategy],
    symbol: str,
    start: datetime,
    end: datetime,
    initial_cash: float,
    commission_func: Optional[CommissionFunc] = None,
) -> Dict[str, BacktestResult]:
    """Run the same period for each strategy and return labeled results."""
    results: Dict[str, BacktestResult] = {}
    for label, strategy in strategies.items():
        results[label] = run_backtest(
            data_source=data_source,
            strategy=strategy,
            symbol=symbol,
            start=start,
            end=end,
            initial_cash=initial_cash,
            commission_func=commission_func,
        )
    return results


def run_multi_backtest(
    data_source: DataSource,
    strategy: MultiAssetStrategy,
    symbols: List[str],
    start: datetime,
    end: datetime,
    initial_cash: float,
    commission_func: Optional[CommissionFunc] = None,
    ma_period: int = 200,
    signal_symbol: str = "QQQ",
) -> BacktestResult:
    broker = SimpleBroker(initial_cash=initial_cash, commission_func=commission_func)
    engine = MultiAssetBacktestEngine(
        data_source,
        broker,
        strategy,
        symbols=symbols,
        signal_symbol=signal_symbol,
        ma_period=ma_period,
    )
    return engine.run(start, end, record_from=start)
