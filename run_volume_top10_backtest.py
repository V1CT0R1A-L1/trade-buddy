"""
Monthly volume-weighted top-10 vs top-5 vs QQQ buy-and-hold.

First run preprocesses the 28 GB CRSP file into parquet caches under
data/processed/crsp/. Re-run with --force-preprocess after cache schema changes.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent))

import pandas as pd

from backtest.analysis.charts import plot_strategy_comparison, print_comparison_table
from backtest.core.types import BacktestResult
from backtest.data.crsp import (
    CrspCache,
    cache_dir,
    cache_is_valid,
    patch_daily_facpr,
    preprocess_crsp,
)
from backtest.engine.volume_top10 import run_qqq_buy_and_hold, run_volume_top10_backtest
from backtest.engine.volume_top10_export import export_backtest_records


def _export_qqq_records(result, out_dir: Path) -> None:
    label_dir = out_dir / "qqq_buy_hold"
    label_dir.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(result.daily_log or [
        {"date": dt.date().isoformat(), "total_value": val}
        for dt, val in result.equity_curve
    ]).to_csv(label_dir / "equity_daily.csv", index=False)
    if result.trade_log:
        trades = pd.DataFrame(result.trade_log)
        trades["ticker"] = "QQQ"
        trades.to_csv(label_dir / "trades.csv", index=False)
    pd.DataFrame([{
        "label": "qqq_buy_hold",
        "initial_cash": result.initial_cash,
        "final_value": result.final_value,
        "total_return": result.total_return,
    }]).to_csv(label_dir / "summary.csv", index=False)


def _to_backtest_result(result, initial_cash: float) -> BacktestResult:
    bt = BacktestResult(
        initial_cash=initial_cash,
        final_cash=result.final_value,
        final_value=result.final_value,
        total_return=result.total_return,
        equity_curve=result.equity_curve,
    )
    bt.calculate_metrics()
    return bt


def ensure_cache(root: Path, force: bool = False) -> CrspCache:
    out = cache_dir(root)
    csv_path = root / "data" / "crsp0025.csv"
    if force or not cache_is_valid(out):
        if not csv_path.exists():
            raise FileNotFoundError(f"CRSP file not found: {csv_path}")
        preprocess_crsp(csv_path, out_dir=out)
    else:
        daily_path = out / "daily_prices.parquet"
        if daily_path.exists() and csv_path.exists():
            import pyarrow.parquet as pq
            if "facpr" not in pq.read_schema(daily_path).names:
                patch_daily_facpr(csv_path, out)
    return CrspCache(out)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Monthly volume top-10 vs top-5 vs QQQ buy-and-hold"
    )
    parser.add_argument("--force-preprocess", action="store_true", help="Rebuild CRSP cache")
    parser.add_argument("--no-show", action="store_true", help="Skip interactive chart")
    parser.add_argument("--start", default="2005-01-01", help="Backtest start date (YYYY-MM-DD)")
    parser.add_argument("--end", default="2025-12-31", help="Backtest end date (YYYY-MM-DD)")
    parser.add_argument(
        "--cash", type=float, default=10_000.0, help="Initial cash (default: 10000)"
    )
    args = parser.parse_args()

    root = Path(__file__).parent
    start = args.start
    end = args.end
    initial_cash = args.cash
    period_label = f"{start}_to_{end}"

    print("Loading CRSP cache...")
    cache = ensure_cache(root, force=args.force_preprocess)

    print(f"Running monthly top-10 strategy ({start} -> {end})...")
    top10_result = run_volume_top10_backtest(
        cache,
        start=start,
        end=end,
        initial_cash=initial_cash,
        top_n=10,
        rebalance_frequency="monthly",
    )

    print(f"Running monthly top-5 strategy ({start} -> {end})...")
    top5_result = run_volume_top10_backtest(
        cache,
        start=start,
        end=end,
        initial_cash=initial_cash,
        top_n=5,
        rebalance_frequency="monthly",
    )

    print("Running QQQ buy-and-hold benchmark...")
    qqq_path = root / "data" / "processed" / "QQQ.csv"
    qqq_result = run_qqq_buy_and_hold(
        qqq_path,
        start=start,
        end=end,
        initial_cash=initial_cash,
    )

    results = {
        "Top-10 Monthly (after tax)": _to_backtest_result(top10_result, initial_cash),
        "Top-5 Monthly (after tax)": _to_backtest_result(top5_result, initial_cash),
        "QQQ Buy & Hold": _to_backtest_result(qqq_result, initial_cash),
    }

    records_dir = root / "output" / "volume_top10_records" / period_label

    print(f"\n=== Top-10 vs Top-5 vs QQQ  {start} -> {end}  ${initial_cash:,.0f} ===")
    print(f"Taxes paid — top-10: ${top10_result.total_taxes_paid:,.2f}  "
          f"top-5: ${top5_result.total_taxes_paid:,.2f}\n")
    print_comparison_table(results)

    print("\nExporting records for cross-check...")
    export_backtest_records(top10_result, cache, "monthly_top10", records_dir)
    export_backtest_records(top5_result, cache, "monthly_top5", records_dir)
    _export_qqq_records(qqq_result, records_dir)
    print(f"  top-10: {records_dir / 'monthly_top10'}")
    print(f"  top-5:  {records_dir / 'monthly_top5'}")
    print(f"  qqq:    {records_dir / 'qqq_buy_hold'}")
    print("  Files per strategy: trades.csv, splits.csv, positions_at_rebalance.csv,")
    print("    lots_at_rebalance.csv, equity_daily.csv, tax_annual.csv,")
    print("    rebalances.csv, summary.csv")

    for label, vol_result in (
        ("Top-10", top10_result),
        ("Top-5", top5_result),
    ):
        if not vol_result.tax_log:
            continue
        tax_df = pd.DataFrame(vol_result.tax_log)
        print(f"\n{label} — year-end tax summary:")
        print(
            tax_df[["year", "st_gain", "lt_gain", "tax"]].to_string(
                index=False,
                formatters={
                    "st_gain": "${:,.0f}".format,
                    "lt_gain": "${:,.0f}".format,
                    "tax": "${:,.0f}".format,
                },
            )
        )

    out_path = root / "output" / f"volume_top10_top5_vs_qqq_{period_label}.png"
    plot_strategy_comparison(
        results,
        title=f"Monthly Volume Top-10 vs Top-5 vs QQQ ({start} – {end})",
        normalize=True,
        show_drawdown=True,
        output_path=out_path,
        show=not args.no_show,
    )
    print(f"\nChart saved: {out_path}")


if __name__ == "__main__":
    main()
