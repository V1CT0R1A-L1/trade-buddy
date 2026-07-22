# examples/run_backtest.py
"""
最小可运行的回测示例
"""
from datetime import datetime
import sys
from pathlib import Path

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from backtest.core.engine import BacktestEngine
from backtest.data.csv_file import CsvDataSource
from backtest.broker.simple_broker import SimpleBroker
from backtest.strategy.examples.buy_and_hold import BuyAndHoldStrategy
from backtest.strategy.examples.moving_average_cross import MovingAverageCrossStrategy


def main():
    symbol = "QQQ"
    start_date = datetime(1999, 3, 10)
    end_date = datetime(2026, 6, 11)
    initial_cash = 10000.0

    def fidelity_commission(order, price):
        if order.is_sell:
            return order.quantity * price * 0.00001
        return 0.0
    
    root = Path(__file__).parent
    # Long history (1999–2024); newer export (2016–2026) listed last so overlaps use it
    data_source = CsvDataSource(
        files=[
            root / "3.10.1999 to 6.21.2024_QQQ_stock_data.csv",
            root / "6.13.2016 to 6.11.2026_HistoricalData_1781243267699.csv",
        ],
        default_symbol="QQQ",
    )
    broker = SimpleBroker(
        initial_cash=initial_cash,
        commission_func=fidelity_commission
    )
    strategy = BuyAndHoldStrategy(symbol=symbol, invest_ratio=1.0)
    # strategy = MovingAverageCrossStrategy(symbol=symbol, fast_period=10, slow_period=30)

    engine = BacktestEngine(data_source, broker, strategy)
    result = engine.run(symbol, start_date, end_date)

    # 打印结果
    print(f"=== 回测结果 ===")
    print(f"标的: {symbol}")
    print(f"回测期间: {start_date.date()} -> {end_date.date()}")
    print(f"初始资金: ${initial_cash:,.2f}")
    print(f"最终价值: ${result.final_value:,.2f}")
    print(f"总收益率: {result.total_return*100:.2f}%")
    print(f"交易次数: {len(result.trades)}")

    # 显示前5笔交易
    if result.trades:
        print("\n前5笔交易:")
        for trade in result.trades[:5]:
            print(f"  {trade.timestamp.date()} {trade.order.side.value} "
                  f"{trade.quantity} shares @ ${trade.price:.2f} "
                  f"佣金: ${trade.commission:.2f}")


if __name__ == "__main__":
    main()
