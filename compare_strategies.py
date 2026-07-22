"""
Run multiple strategies on the same symbol/period and plot equity curves.
"""
from datetime import datetime
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent))

from backtest.core.runner import run_strategy_comparison
from backtest.data.csv_file import CsvDataSource
from backtest.analysis.charts import plot_strategy_comparison, print_comparison_table
from backtest.strategy.examples.buy_and_hold import BuyAndHoldStrategy
from backtest.strategy.examples.moving_average_cross import MovingAverageCrossStrategy


def fidelity_commission(order, price):
    if order.is_sell:
        return order.quantity * price * 0.00001
    return 0.0


def main():
    symbol = "QQQ"
    start_date = datetime(2010, 1, 1)
    end_date = datetime(2026, 6, 11)
    initial_cash = 10000.0

    root = Path(__file__).parent
    data_source = CsvDataSource(
        files=[
            root / "3.10.1999 to 6.21.2024_QQQ_stock_data.csv",
            root / "6.13.2016 to 6.11.2026_HistoricalData_1781243267699.csv",
        ],
        default_symbol="QQQ",
    )

    strategies = {
        "Buy & Hold": BuyAndHoldStrategy(symbol=symbol),
        "MA Cross (10/30)": MovingAverageCrossStrategy(symbol=symbol, fast_period=10, slow_period=30),
        "MA Cross (20/50)": MovingAverageCrossStrategy(symbol=symbol, fast_period=20, slow_period=50),
    }

    results = run_strategy_comparison(
        data_source=data_source,
        strategies=strategies,
        symbol=symbol,
        start=start_date,
        end=end_date,
        initial_cash=initial_cash,
        commission_func=fidelity_commission,
    )

    print(f"\n=== {symbol}  {start_date.date()} -> {end_date.date()}  ${initial_cash:,.0f} ===\n")
    print_comparison_table(results)

    output = root / "output" / f"{symbol}_strategy_comparison.png"
    plot_strategy_comparison(
        results,
        title=f"{symbol} strategy comparison ({start_date.date()} – {end_date.date()})",
        normalize=True,
        show_drawdown=True,
        output_path=output,
        show=True,
    )
    print(f"\nChart saved to {output}")


if __name__ == "__main__":
    main()
