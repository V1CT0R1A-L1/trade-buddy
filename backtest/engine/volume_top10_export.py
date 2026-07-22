"""Export volume top-10 backtest records to CSV for cross-checking."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from ..data.crsp import CrspCache
from .volume_top10 import VolumeTop10Result


def export_backtest_records(
    result: VolumeTop10Result,
    cache: CrspCache,
    label: str,
    out_dir: Path | str,
) -> dict[str, Path]:
    """
    Write trades, positions, daily equity, tax, and rebalance summaries to CSV.

    Returns mapping of record type -> file path.
    """
    out_dir = Path(out_dir) / label
    out_dir.mkdir(parents=True, exist_ok=True)
    paths: dict[str, Path] = {}

    def _write(df: pd.DataFrame, name: str) -> Path:
        path = out_dir / name
        df.to_csv(path, index=False)
        paths[name] = path
        return path

    if result.trade_log:
        trades = pd.DataFrame(result.trade_log)
        trades["ticker"] = trades["permno"].map(
            lambda p: cache.permno_label(int(p)).split("(")[0]
        )
        cols = [
            "date", "side", "permno", "ticker", "shares", "price", "amount",
            "st_gain", "lt_gain", "reason",
        ]
        _write(trades[cols], "trades.csv")

    if result.position_log:
        positions = pd.DataFrame(result.position_log)
        _write(positions, "positions_at_rebalance.csv")

    if result.daily_log:
        daily = pd.DataFrame(result.daily_log)
        _write(daily, "equity_daily.csv")

    if result.tax_log:
        tax = pd.DataFrame(result.tax_log)
        _write(tax, "tax_annual.csv")

    if result.rebalance_log:
        rebal = pd.DataFrame(result.rebalance_log)
        _write(rebal, "rebalances.csv")

    if result.lot_log:
        lots = pd.DataFrame(result.lot_log)
        _write(lots, "lots_at_rebalance.csv")

    if result.split_log:
        splits = pd.DataFrame(result.split_log)
        _write(splits, "splits.csv")

    summary = pd.DataFrame([{
        "label": label,
        "initial_cash": result.initial_cash,
        "final_value": result.final_value,
        "total_return": result.total_return,
        "total_taxes_paid": result.total_taxes_paid,
        "num_trades": len(result.trade_log),
        "num_rebalances": len(result.rebalance_log),
    }])
    _write(summary, "summary.csv")

    return paths
