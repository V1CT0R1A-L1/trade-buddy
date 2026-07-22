from datetime import datetime
from pathlib import Path
from typing import Dict, Optional

import matplotlib.pyplot as plt
import pandas as pd

from ..core.types import BacktestResult


def _equity_series(result: BacktestResult, normalize: bool) -> pd.Series:
    timestamps = [t for t, _ in result.equity_curve]
    values = [v for _, v in result.equity_curve]
    series = pd.Series(values, index=pd.DatetimeIndex(timestamps), name="value")
    if normalize and result.initial_cash > 0:
        series = series / result.initial_cash
    return series


def plot_strategy_comparison(
    results: Dict[str, BacktestResult],
    title: str = "Strategy comparison",
    normalize: bool = True,
    show_drawdown: bool = True,
    output_path: Optional[Path | str] = None,
    show: bool = True,
) -> plt.Figure:
    """
    Plot equity curves for multiple backtest results on shared axes.

    Args:
        results: mapping of strategy label -> BacktestResult
        normalize: if True, plot growth multiple (1.0 = starting capital)
        show_drawdown: add a second subplot with drawdown %
        output_path: save figure to this path if provided
        show: call plt.show()
    """
    if not results:
        raise ValueError("results must not be empty")

    nrows = 2 if show_drawdown else 1
    fig, axes = plt.subplots(
        nrows,
        1,
        figsize=(12, 7 if show_drawdown else 5),
        sharex=True,
        height_ratios=[2, 1] if show_drawdown else [1],
    )
    if nrows == 1:
        ax_equity = axes
    else:
        ax_equity, ax_dd = axes

    y_label = "Growth (× initial)" if normalize else "Portfolio value ($)"

    for label, result in results.items():
        equity = _equity_series(result, normalize)
        if equity.empty:
            continue

        ret_pct = result.total_return * 100
        legend_label = f"{label} ({ret_pct:+.1f}%)"
        ax_equity.plot(equity.index, equity.values, label=legend_label, linewidth=1.5)

        if show_drawdown:
            running_max = equity.cummax()
            drawdown = (equity - running_max) / running_max
            ax_dd.plot(drawdown.index, drawdown.values * 100, linewidth=1.2, alpha=0.85)

    ax_equity.set_title(title)
    ax_equity.set_ylabel(y_label)
    ax_equity.legend(loc="upper left")
    ax_equity.grid(True, alpha=0.3)

    if show_drawdown:
        ax_dd.set_ylabel("Drawdown (%)")
        ax_dd.set_xlabel("Date")
        ax_dd.grid(True, alpha=0.3)
    else:
        ax_equity.set_xlabel("Date")

    fig.tight_layout()

    if output_path:
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(path, dpi=150, bbox_inches="tight")

    if show:
        plt.show()

    return fig


def print_comparison_table(results: Dict[str, BacktestResult]) -> None:
    rows = []
    for label, r in results.items():
        rows.append({
            "Strategy": label,
            "Final": f"${r.final_value:,.2f}",
            "Return": f"{r.total_return * 100:.2f}%",
            "Ann.": f"{(r.annualized_return or 0) * 100:.2f}%",
            "Max DD": f"{(r.max_drawdown or 0) * 100:.2f}%",
            "Sharpe": f"{(r.sharpe_ratio or 0):.2f}",
            "Trades": len(r.trades),
        })

    df = pd.DataFrame(rows)
    print(df.to_string(index=False))


def plot_symbol_strategy_grid(
    results_by_symbol: Dict[str, Dict[str, BacktestResult]],
    title: str = "Strategy comparison by symbol",
    normalize: bool = True,
    show_drawdown: bool = True,
    output_path: Optional[Path | str] = None,
    show: bool = True,
) -> plt.Figure:
    """
    One row per symbol; each row compares strategies on that symbol.
    results_by_symbol: {symbol: {strategy_label: BacktestResult}}
    """
    symbols = list(results_by_symbol.keys())
    if not symbols:
        raise ValueError("results_by_symbol must not be empty")

    nrows = len(symbols) * (2 if show_drawdown else 1)
    height_ratios = []
    for _ in symbols:
        height_ratios.extend([2, 1] if show_drawdown else [1])

    fig, axes = plt.subplots(
        nrows,
        1,
        figsize=(12, 4 * len(symbols) if show_drawdown else 3.5 * len(symbols)),
        sharex=True,
        height_ratios=height_ratios,
    )
    if nrows == 1:
        axes = [axes]

    y_label = "Growth (× initial)" if normalize else "Portfolio value ($)"
    row = 0

    for symbol in symbols:
        strategies = results_by_symbol[symbol]
        ax_equity = axes[row]
        row += 1
        ax_dd = axes[row] if show_drawdown else None
        if show_drawdown:
            row += 1

        for label, result in strategies.items():
            equity = _equity_series(result, normalize)
            if equity.empty:
                continue
            ret_pct = result.total_return * 100
            ax_equity.plot(
                equity.index,
                equity.values,
                label=f"{label} ({ret_pct:+.1f}%)",
                linewidth=1.5,
            )
            if ax_dd is not None:
                running_max = equity.cummax()
                drawdown = (equity - running_max) / running_max
                ax_dd.plot(drawdown.index, drawdown.values * 100, linewidth=1.2, alpha=0.85)

        ax_equity.set_title(symbol)
        ax_equity.set_ylabel(y_label)
        ax_equity.legend(loc="upper left", fontsize=8)
        ax_equity.grid(True, alpha=0.3)

        if ax_dd is not None:
            ax_dd.set_ylabel("Drawdown (%)")
            ax_dd.grid(True, alpha=0.3)

    axes[-1].set_xlabel("Date")
    fig.suptitle(title, y=1.01)
    fig.tight_layout()

    if output_path:
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(path, dpi=150, bbox_inches="tight")

    if show:
        plt.show()

    return fig
