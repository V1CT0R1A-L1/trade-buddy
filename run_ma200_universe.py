"""
MA200 (QQQ signal) vs buy-and-hold on QQQ / QLD / TQQQ.
QLD and TQQQ use QQQ's MA200 — not their own synthetic MA.
"""
from datetime import datetime
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent))

from backtest.core.runner import run_backtest, run_multi_backtest
from backtest.data.qqq_universe import build_universe_csvs
from backtest.data.multi_csv import MultiSymbolCsvDataSource
from backtest.analysis.charts import (
    plot_strategy_comparison,
    plot_symbol_strategy_grid,
    print_comparison_table,
)
from backtest.strategy.examples.ma200_trend import Ma200TrendStrategy, Ma200QqqSignalLegStrategy
from backtest.strategy.examples.buy_and_hold import BuyAndHoldStrategy
from backtest.strategy.examples.qqq_ma200_portfolio import QqqMa200PortfolioStrategy
from backtest.strategy.examples.buy_hold_portfolio import BuyHoldPortfolioStrategy

SYMBOLS = ("QQQ", "QLD", "TQQQ")


def fidelity_commission(order, price):
    if order.is_sell:
        return order.quantity * price * 0.00001
    return 0.0


def ensure_universe_data(root: Path) -> dict[str, Path]:
    processed_dir = root / "data" / "processed"
    expected = {sym: processed_dir / f"{sym}.csv" for sym in SYMBOLS}
    if not all(p.exists() for p in expected.values()):
        print("Building QQQ / synthetic QLD / TQQQ CSVs...")
        expected = build_universe_csvs(
            [
                root / "3.10.1999 to 6.21.2024_QQQ_stock_data.csv",
                root / "6.13.2016 to 6.11.2026_HistoricalData_1781243267699.csv",
            ],
            processed_dir,
        )
    return expected


def main():
    start_date = datetime(2018, 3, 10)
    end_date = datetime(2026, 6, 11)
    initial_cash = 10000.0
    ma_period = 200

    root = Path(__file__).parent
    data_source = MultiSymbolCsvDataSource(ensure_universe_data(root))

    flat_results = {}
    grid_results = {sym: {} for sym in SYMBOLS}

    for sym in SYMBOLS:
        ma_label = f"MA{ma_period} (QQQ sig)"
        bh_label = "Buy & Hold"

        if sym == "QQQ":
            ma_result = run_backtest(
                data_source=data_source,
                strategy=Ma200TrendStrategy(symbol=sym, ma_period=ma_period),
                symbol=sym,
                start=start_date,
                end=end_date,
                initial_cash=initial_cash,
                commission_func=fidelity_commission,
            )
        else:
            ma_result = run_multi_backtest(
                data_source=data_source,
                strategy=Ma200QqqSignalLegStrategy(
                    trade_symbol=sym, ma_period=ma_period
                ),
                symbols=["QQQ", sym],
                start=start_date,
                end=end_date,
                initial_cash=initial_cash,
                commission_func=fidelity_commission,
                ma_period=ma_period,
            )

        bh_result = run_backtest(
            data_source=data_source,
            strategy=BuyAndHoldStrategy(symbol=sym),
            symbol=sym,
            start=start_date,
            end=end_date,
            initial_cash=initial_cash,
            commission_func=fidelity_commission,
        )

        flat_results[f"{sym} {ma_label}"] = ma_result
        flat_results[f"{sym} {bh_label}"] = bh_result
        grid_results[sym][ma_label] = ma_result
        grid_results[sym][bh_label] = bh_result

    # Mixed portfolio example: 50% QQQ / 25% QLD / 25% TQQQ, QQQ MA200 signal
    mix_weights = {"QQQ": 0.5, "QLD": 0.25, "TQQQ": 0.25}
    mix_ma = run_multi_backtest(
        data_source=data_source,
        strategy=QqqMa200PortfolioStrategy(
            symbols=list(SYMBOLS),
            weights=mix_weights,
            ma_period=ma_period,
            rebalance_yearly=True,
        ),
        symbols=list(SYMBOLS),
        start=start_date,
        end=end_date,
        initial_cash=initial_cash,
        commission_func=fidelity_commission,
        ma_period=ma_period,
    )
    mix_bh = run_multi_backtest(
        data_source=data_source,
        strategy=BuyHoldPortfolioStrategy(
            symbols=list(SYMBOLS), weights=mix_weights
        ),
        symbols=list(SYMBOLS),
        start=start_date,
        end=end_date,
        initial_cash=initial_cash,
        commission_func=fidelity_commission,
        ma_period=ma_period,
    )
    flat_results["Mix MA200 (QQQ sig)"] = mix_ma
    flat_results["Mix Buy & Hold"] = mix_bh

    print(
        f"\n=== MA{ma_period} (QQQ signal) vs Buy & Hold  "
        f"{start_date.date()} -> {end_date.date()}  ${initial_cash:,.0f} ==="
    )
    print("QLD/TQQQ MA uses QQQ prices only. QLD/TQQQ bars are synthetic.\n")
    print_comparison_table(flat_results)

    period = f"{start_date.date()} – {end_date.date()}"
    grid_path = root / "output" / "ma200_vs_bh_by_symbol.png"
    plot_symbol_strategy_grid(
        grid_results,
        title=f"MA{ma_period} (QQQ signal) vs B&H ({period})",
        normalize=True,
        show_drawdown=True,
        output_path=grid_path,
        show=True,
    )
    print(f"\nChart (by symbol): {grid_path}")
    print("Run optimize_portfolio.py to search weights on random 10-year windows.")


if __name__ == "__main__":
    main()
