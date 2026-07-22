"""
Grid-search QQQ/QLD/TQQQ weights for MA200 (QQQ signal) vs buy-and-hold mix.
Scores many random 10-year windows: favor high return + low worst-case drawdown.
"""
from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent))

from backtest.core.runner import run_multi_backtest
from backtest.data.qqq_universe import build_universe_csvs
from backtest.data.multi_csv import MultiSymbolCsvDataSource
from backtest.strategy.examples.qqq_ma200_portfolio import QqqMa200PortfolioStrategy
from backtest.strategy.examples.buy_hold_portfolio import BuyHoldPortfolioStrategy

SYMBOLS = ("QQQ", "QLD", "TQQQ")
MA_PERIOD = 200
WINDOW_DAYS = 3650  # ~10 years
NUM_RANDOM_WINDOWS = 20
WEIGHT_STEP = 0.2
INITIAL_CASH = 10000.0
DATA_END = datetime(2026, 6, 11)
EARLIEST_START = datetime(2000, 1, 1)


def fidelity_commission(order, price):
    if order.is_sell:
        return order.quantity * price * 0.00001
    return 0.0


def ensure_universe_data(root: Path) -> dict[str, Path]:
    processed_dir = root / "data" / "processed"
    expected = {sym: processed_dir / f"{sym}.csv" for sym in SYMBOLS}
    if not all(p.exists() for p in expected.values()):
        print("Building processed CSVs...")
        expected = build_universe_csvs(
            [
                root / "3.10.1999 to 6.21.2024_QQQ_stock_data.csv",
                root / "6.13.2016 to 6.11.2026_HistoricalData_1781243267699.csv",
            ],
            processed_dir,
        )
    return expected


def make_weights(w_qld: float, w_tqqq: float) -> dict[str, float]:
    w_qqq = 1.0 - w_qld - w_tqqq
    if w_qqq < 0:
        return {}
    return {"QQQ": w_qqq, "QLD": w_qld, "TQQQ": w_tqqq}


def random_windows(
    earliest: datetime,
    latest_start: datetime,
    count: int,
    window_days: int,
) -> list[tuple[datetime, datetime]]:
    windows: list[tuple[datetime, datetime]] = []
    span = (latest_start - earliest).days
    if span <= 0:
        raise ValueError("Not enough history for random windows")
    for _ in range(count):
        offset = random.randint(0, span)
        start = earliest + timedelta(days=offset)
        end = start + timedelta(days=window_days)
        windows.append((start, end))
    return windows


@dataclass
class CandidateResult:
    w_qld: float
    w_tqqq: float
    w_qqq: float
    rebalance_yearly: bool
    strategy: str
    mean_return: float
    worst_max_dd: float
    mean_max_dd: float
    score: float


def evaluate_candidate(
    data_source: MultiSymbolCsvDataSource,
    weights: dict[str, float],
    rebalance_yearly: bool,
    windows: list[tuple[datetime, datetime]],
    strategy_kind: str,
) -> CandidateResult:
    returns: list[float] = []
    max_dds: list[float] = []

    for start, end in windows:
        if strategy_kind == "ma200":
            strategy = QqqMa200PortfolioStrategy(
                symbols=list(SYMBOLS),
                weights=weights,
                ma_period=MA_PERIOD,
                rebalance_yearly=rebalance_yearly,
            )
        else:
            strategy = BuyHoldPortfolioStrategy(symbols=list(SYMBOLS), weights=weights)

        result = run_multi_backtest(
            data_source=data_source,
            strategy=strategy,
            symbols=list(SYMBOLS),
            start=start,
            end=end,
            initial_cash=INITIAL_CASH,
            commission_func=fidelity_commission,
            ma_period=MA_PERIOD,
        )
        returns.append(result.total_return)
        max_dds.append(result.max_drawdown or 0.0)

    mean_ret = sum(returns) / len(returns)
    worst_dd = max(max_dds)
    mean_dd = sum(max_dds) / len(max_dds)
    calmar = mean_ret / (mean_dd + 0.05)
    # High return, penalize worst drawdown across windows
    score = mean_ret + 0.35 * calmar - 1.8 * worst_dd

    return CandidateResult(
        w_qld=weights["QLD"],
        w_tqqq=weights["TQQQ"],
        w_qqq=weights["QQQ"],
        rebalance_yearly=rebalance_yearly,
        strategy=strategy_kind,
        mean_return=mean_ret,
        worst_max_dd=worst_dd,
        mean_max_dd=mean_dd,
        score=score,
    )


def main():
    root = Path(__file__).parent
    data_source = MultiSymbolCsvDataSource(ensure_universe_data(root))

    latest_start = DATA_END - timedelta(days=WINDOW_DAYS)
    windows = random_windows(EARLIEST_START, latest_start, NUM_RANDOM_WINDOWS, WINDOW_DAYS)
    print(
        f"Optimizing on {len(windows)} random ~10-year windows "
        f"({EARLIEST_START.date()} – {DATA_END.date()})"
    )
    print("MA signal: QQQ MA200 only (QLD/TQQQ use QQQ signal, not their own prices).\n")

    candidates: list[CandidateResult] = []
    steps = [round(x * WEIGHT_STEP, 2) for x in range(int(1 / WEIGHT_STEP) + 1)]

    for w_qld in steps:
        for w_tqqq in steps:
            weights = make_weights(w_qld, w_tqqq)
            if not weights:
                continue
            for rebalance in (False, True):
                for kind in ("ma200", "buy_hold"):
                    candidates.append(
                        evaluate_candidate(
                            data_source, weights, rebalance, windows, kind
                        )
                    )

    ranked = sorted(candidates, key=lambda c: c.score, reverse=True)

    print("=== Top 15 configurations (score = return + Calmar bonus − drawdown penalty) ===\n")
    for i, c in enumerate(ranked[:15], 1):
        rb = "yearly rebalance" if c.rebalance_yearly else "no rebalance"
        print(
            f"{i:2}. [{c.strategy}] QQQ={c.w_qqq:.0%} QLD={c.w_qld:.0%} "
            f"TQQQ={c.w_tqqq:.0%} ({rb}) | "
            f"mean ret={c.mean_return*100:.1f}% worst DD={c.worst_max_dd*100:.1f}% "
            f"score={c.score:.3f}"
        )

    best = ranked[0]
    print("\n=== Best overall ===")
    print(
        f"Strategy: {best.strategy} | QQQ {best.w_qqq:.0%} / QLD {best.w_qld:.0%} / "
        f"TQQQ {best.w_tqqq:.0%} | rebalance_yearly={best.rebalance_yearly}"
    )
    print(
        f"Across windows: mean return {best.mean_return*100:.1f}%, "
        f"worst max DD {best.worst_max_dd*100:.1f}%"
    )

    # Full-period run for best MA200 config
    best_weights = make_weights(best.w_qld, best.w_tqqq)
    if best.strategy == "ma200":
        full_strategy = QqqMa200PortfolioStrategy(
            symbols=list(SYMBOLS),
            weights=best_weights,
            ma_period=MA_PERIOD,
            rebalance_yearly=best.rebalance_yearly,
        )
    else:
        full_strategy = BuyHoldPortfolioStrategy(
            symbols=list(SYMBOLS), weights=best_weights
        )

    full = run_multi_backtest(
        data_source=data_source,
        strategy=full_strategy,
        symbols=list(SYMBOLS),
        start=EARLIEST_START,
        end=DATA_END,
        initial_cash=INITIAL_CASH,
        commission_func=fidelity_commission,
        ma_period=MA_PERIOD,
    )
    print(
        f"\nFull period {EARLIEST_START.date()}–{DATA_END.date()}: "
        f"return {full.total_return*100:.1f}%, max DD {(full.max_drawdown or 0)*100:.1f}%, "
        f"final ${full.final_value:,.2f}"
    )


if __name__ == "__main__":
    main()
