"""
Top-10 volume-weighted rebalance backtest with year-end capital gains tax.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from math import ceil
from pathlib import Path
from typing import Dict, List, Literal, Tuple

import pandas as pd

from ..data.crsp import CrspCache
from ..portfolio.fifo import FifoPortfolio
from ..tax.capital_gains import compute_annual_tax

RebalanceFrequency = Literal["monthly", "weekly"]


@dataclass
class VolumeTop10Result:
    initial_cash: float
    final_value: float
    total_return: float
    total_taxes_paid: float
    equity_curve: List[Tuple[datetime, float]] = field(default_factory=list)
    tax_log: List[dict] = field(default_factory=list)
    rebalance_log: List[dict] = field(default_factory=list)
    trade_log: List[dict] = field(default_factory=list)
    position_log: List[dict] = field(default_factory=list)
    daily_log: List[dict] = field(default_factory=list)
    lot_log: List[dict] = field(default_factory=list)
    split_log: List[dict] = field(default_factory=list)


def _target_shares_from_value(
    portfolio_value: float,
    targets: Dict[int, float],
    prices: Dict[int, float],
) -> Dict[int, int]:
    """Target whole-share counts from total portfolio value and volume weights."""
    if portfolio_value <= 0 or not targets:
        return {}

    total_w = sum(targets.values())
    if total_w <= 0:
        return {}

    raw: Dict[int, float] = {}
    for permno, weight in targets.items():
        px = prices.get(permno)
        if px is None or px <= 0:
            continue
        raw[permno] = portfolio_value * (weight / total_w) / px

    shares = {p: int(v) for p, v in raw.items()}
    spent = sum(shares[p] * prices[p] for p in shares)
    leftover = portfolio_value - spent

    ranked = sorted(
        raw.keys(),
        key=lambda p: (raw[p] - shares[p], targets.get(p, 0)),
        reverse=True,
    )
    for permno in ranked:
        px = prices[permno]
        if leftover >= px:
            shares[permno] += 1
            leftover -= px

    return {p: q for p, q in shares.items() if q > 0}


def _buy_up_to(
    portfolio: FifoPortfolio,
    permno: int,
    shares: int,
    price: float,
    when: date,
    reason: str = "",
) -> int:
    """Buy shares up to available cash; returns shares bought."""
    if shares <= 0 or price <= 0:
        return 0
    affordable = int(portfolio.cash / price)
    qty = min(shares, affordable)
    if qty > 0:
        portfolio.buy(permno, qty, price, when, reason=reason)
    return qty


def _week_start(ts: pd.Timestamp | pd.Series) -> pd.Timestamp | pd.Series:
    if isinstance(ts, pd.Series):
        return ts.dt.normalize() - pd.to_timedelta(ts.dt.dayofweek, unit="D")
    normalized = pd.Timestamp(ts).normalize()
    return normalized - pd.Timedelta(days=normalized.dayofweek)


def _first_trading_day_per_month(calendar: pd.DatetimeIndex) -> set[pd.Timestamp]:
    df = pd.DataFrame({"date": calendar})
    df["year_month"] = df["date"].dt.to_period("M").astype(str)
    first = df.groupby("year_month")["date"].min()
    return {pd.Timestamp(ts) for ts in first}


def _first_trading_day_per_week(calendar: pd.DatetimeIndex) -> set[pd.Timestamp]:
    df = pd.DataFrame({"date": calendar})
    df["week_start"] = _week_start(df["date"])
    first = df.groupby("week_start")["date"].min()
    return {pd.Timestamp(ts) for ts in first}


def _rebalance_days(calendar: pd.DatetimeIndex, frequency: RebalanceFrequency) -> set[pd.Timestamp]:
    if frequency == "weekly":
        return _first_trading_day_per_week(calendar)
    return _first_trading_day_per_month(calendar)


def _last_trading_day_per_year(calendar: pd.DatetimeIndex) -> set[pd.Timestamp]:
    df = pd.DataFrame({"date": calendar})
    df["year"] = df["date"].dt.year
    last = df.groupby("year")["date"].max()
    return {pd.Timestamp(ts) for ts in last}


def _pay_tax(
    portfolio: FifoPortfolio,
    tax_amount: float,
    prices: Dict[int, float],
    when: date,
) -> None:
    if tax_amount <= 0:
        return

    if portfolio.cash >= tax_amount:
        portfolio.cash -= tax_amount
        return

    need = tax_amount - portfolio.cash
    portfolio.cash = 0.0

    holdings = {
        p: portfolio.shares_held(p)
        for p in portfolio.lots
        if portfolio.shares_held(p) > 0 and p in prices
    }
    total_mv = sum(holdings[p] * prices[p] for p in holdings)
    if total_mv <= 0:
        return

    for permno in sorted(holdings):
        if need <= 0:
            break
        px = prices[permno]
        shares = holdings[permno]
        sell_shares = shares
        if shares * px > need:
            sell_shares = min(shares, max(1, ceil(need / px)))
        portfolio.sell(permno, sell_shares, px, when, reason="tax_payment")
        need -= sell_shares * px


def _snapshot_lots(portfolio: FifoPortfolio, cache: CrspCache, when: date) -> List[dict]:
    rows: List[dict] = []
    for permno, lot_list in sorted(portfolio.lots.items()):
        ticker = cache.permno_label(permno).split("(")[0]
        for lot in lot_list:
            if lot.shares <= 0:
                continue
            rows.append({
                "date": when.isoformat(),
                "permno": permno,
                "ticker": ticker,
                "shares": lot.shares,
                "cost_per_share": lot.cost_per_share,
                "acquired": lot.acquired.isoformat(),
                "lot_cost": lot.shares * lot.cost_per_share,
            })
    return rows


def _rebalance(
    portfolio: FifoPortfolio,
    cache: CrspCache,
    rebal_dt: pd.Timestamp,
    top_n: int,
    frequency: RebalanceFrequency,
) -> tuple[dict | None, List[dict], List[dict]]:
    if frequency == "weekly":
        prior_week_start = _week_start(rebal_dt) - pd.Timedelta(days=7)
        top = cache.top10_for_week(prior_week_start, top_n=top_n)
        lookback_label = prior_week_start.date().isoformat()
    else:
        prior_month = (rebal_dt.to_period("M") - 1).strftime("%Y-%m")
        top = cache.top10_for_month(prior_month, top_n=top_n)
        lookback_label = prior_month

    if top.empty:
        return None, [], []

    targets = {int(r.PERMNO): float(r.activity) for r in top.itertuples()}
    target_set = set(targets.keys())

    all_permnos = list(target_set | set(portfolio.lots.keys()))
    prices = cache.prices_on(all_permnos, rebal_dt)
    if not prices:
        return None, [], []

    when = rebal_dt.date()
    total_value = portfolio.market_value(prices)
    desired = _target_shares_from_value(total_value, targets, prices)

    # Drop names that fell out of the top 10.
    for permno in list(portfolio.lots.keys()):
        if permno not in target_set and permno in prices:
            shares = portfolio.shares_held(permno)
            if shares > 0:
                portfolio.sell(permno, shares, prices[permno], when, reason="rebalance_exit")

    # Trim overweight positions (keep existing lots — only sell the excess).
    for permno in target_set:
        if permno not in prices:
            continue
        current = portfolio.shares_held(permno)
        target_qty = desired.get(permno, 0)
        if current > target_qty:
            portfolio.sell(
                permno, current - target_qty, prices[permno], when, reason="rebalance_trim"
            )

    # Add to underweight positions (only buy the deficit).
    deficits = []
    for permno in target_set:
        if permno not in prices:
            continue
        current = portfolio.shares_held(permno)
        target_qty = desired.get(permno, 0)
        if current < target_qty:
            deficits.append((permno, target_qty - current, targets[permno]))

    deficits.sort(key=lambda x: x[2], reverse=True)
    for permno, need, _ in deficits:
        _buy_up_to(portfolio, permno, need, prices[permno], when, reason="rebalance_add")

    position_rows: List[dict] = []
    labels = []
    total_w = sum(targets.values())
    for permno in sorted(target_set):
        qty = portfolio.shares_held(permno)
        if qty <= 0:
            continue
        px = prices[permno]
        mv = qty * px
        labels.append(f"{cache.permno_label(permno)}:{qty}")
        position_rows.append({
            "date": when.isoformat(),
            "lookback": lookback_label,
            "frequency": frequency,
            "permno": permno,
            "ticker": cache.permno_label(permno).split("(")[0],
            "shares": qty,
            "price": px,
            "market_value": mv,
            "target_shares": desired.get(permno, 0),
            "volume_weight": targets[permno],
            "weight_pct": (targets[permno] / total_w * 100) if total_w else 0.0,
        })

    lot_rows = _snapshot_lots(portfolio, cache, when)
    total_value = portfolio.market_value(prices)

    entry = {
        "date": when.isoformat(),
        "lookback": lookback_label,
        "frequency": frequency,
        "cash": portfolio.cash,
        "holdings_value": total_value - portfolio.cash,
        "portfolio_value": total_value,
        "num_positions": len(position_rows),
        "holdings": ", ".join(labels),
    }
    return entry, position_rows, lot_rows


def _apply_stock_splits(
    portfolio: FifoPortfolio,
    cache: CrspCache,
    dt: pd.Timestamp,
    split_log: List[dict],
) -> None:
    permnos = list(portfolio.lots.keys())
    if not permnos:
        return

    multipliers = cache.facpr_split_multipliers(permnos, dt)
    for permno, ratio in multipliers.items():
        shares_before = portfolio.shares_held(permno)
        delta = portfolio.apply_split(permno, ratio, dt.date())
        split_log.append({
            "date": dt.date().isoformat(),
            "permno": permno,
            "ticker": cache.permno_label(permno).split("(")[0],
            "share_multiplier": ratio,
            "shares_before": shares_before,
            "shares_after": portfolio.shares_held(permno),
            "share_delta": delta,
        })


def run_volume_top10_backtest(
    cache: CrspCache,
    start: str = "2005-01-01",
    end: str = "2025-12-31",
    initial_cash: float = 10_000.0,
    top_n: int = 10,
    rebalance_frequency: RebalanceFrequency = "monthly",
) -> VolumeTop10Result:
    calendar = cache.trading_calendar()
    calendar = calendar[(calendar >= pd.Timestamp(start)) & (calendar <= pd.Timestamp(end))]
    if calendar.empty:
        raise ValueError("No trading days in requested range.")

    rebalance_days = _rebalance_days(calendar, rebalance_frequency)
    year_end_days = _last_trading_day_per_year(calendar)

    portfolio = FifoPortfolio(cash=initial_cash)
    equity_curve: List[Tuple[datetime, float]] = []
    tax_log: List[dict] = []
    rebalance_log: List[dict] = []
    position_log: List[dict] = []
    daily_log: List[dict] = []
    lot_log: List[dict] = []
    split_log: List[dict] = []
    total_taxes = 0.0

    for dt in calendar:
        _apply_stock_splits(portfolio, cache, dt, split_log)

        if dt in rebalance_days:
            entry, pos_rows, lot_rows = _rebalance(
                portfolio, cache, dt, top_n, rebalance_frequency
            )
            if entry:
                rebalance_log.append(entry)
                position_log.extend(pos_rows)
                lot_log.extend(lot_rows)

        if dt in year_end_days:
            st, lt = portfolio.reset_year_gains()
            breakdown = compute_annual_tax(st, lt, dt.year)
            tax_paid = 0.0
            if breakdown.total_tax > 0:
                permnos = list(portfolio.lots.keys())
                prices = cache.prices_on(permnos, dt) if permnos else {}
                cash_before = portfolio.cash
                _pay_tax(portfolio, breakdown.total_tax, prices, dt.date())
                tax_paid = breakdown.total_tax
                total_taxes += breakdown.total_tax
                tax_log.append({
                    "year": dt.year,
                    "st_gain": breakdown.short_term_gain,
                    "lt_gain": breakdown.long_term_gain,
                    "st_tax": breakdown.short_term_tax,
                    "lt_tax": breakdown.long_term_tax,
                    "niit_tax": breakdown.niit_tax,
                    "tax": breakdown.total_tax,
                    "cash_before": cash_before,
                    "cash_after": portfolio.cash,
                })
            else:
                tax_log.append({
                    "year": dt.year,
                    "st_gain": breakdown.short_term_gain,
                    "lt_gain": breakdown.long_term_gain,
                    "st_tax": breakdown.short_term_tax,
                    "lt_tax": breakdown.long_term_tax,
                    "niit_tax": breakdown.niit_tax,
                    "tax": 0.0,
                    "cash_before": portfolio.cash,
                    "cash_after": portfolio.cash,
                })

        permnos = list(portfolio.lots.keys())
        prices = cache.prices_on(permnos, dt) if permnos else {}
        total_value = portfolio.market_value(prices)
        equity_curve.append((dt.to_pydatetime(), total_value))
        daily_log.append({
            "date": dt.date().isoformat(),
            "cash": portfolio.cash,
            "holdings_value": total_value - portfolio.cash,
            "total_value": total_value,
            "num_positions": sum(1 for p in portfolio.lots if portfolio.shares_held(p) > 0),
        })

    final_value = equity_curve[-1][1]
    return VolumeTop10Result(
        initial_cash=initial_cash,
        final_value=final_value,
        total_return=(final_value - initial_cash) / initial_cash,
        total_taxes_paid=total_taxes,
        equity_curve=equity_curve,
        tax_log=tax_log,
        rebalance_log=rebalance_log,
        trade_log=list(portfolio.trade_log),
        position_log=position_log,
        daily_log=daily_log,
        lot_log=lot_log,
        split_log=split_log,
    )


def run_qqq_buy_and_hold(
    qqq_csv: str | Path,
    start: str = "2005-01-01",
    end: str = "2025-12-31",
    initial_cash: float = 10_000.0,
) -> VolumeTop10Result:
    """Buy QQQ on first trading day, hold until end (no interim taxes)."""
    df = pd.read_csv(Path(qqq_csv), parse_dates=["timestamp"])
    df = df.sort_values("timestamp")
    mask = (df["timestamp"] >= pd.Timestamp(start)) & (df["timestamp"] <= pd.Timestamp(end))
    df = df.loc[mask]
    if df.empty:
        raise ValueError("No QQQ data in range.")

    first = df.iloc[0]
    last = df.iloc[-1]
    shares = int(initial_cash / float(first["close"]))
    cash_left = initial_cash - shares * float(first["close"])
    final_value = shares * float(last["close"]) + cash_left

    equity_curve = [
        (row.timestamp.to_pydatetime(), shares * float(row.close) + cash_left)
        for row in df.itertuples()
    ]
    daily_log = [
        {
            "date": row.timestamp.date().isoformat(),
            "cash": cash_left,
            "holdings_value": shares * float(row.close),
            "total_value": shares * float(row.close) + cash_left,
            "num_positions": 1,
        }
        for row in df.itertuples()
    ]

    first_ts = pd.Timestamp(first["timestamp"])

    return VolumeTop10Result(
        initial_cash=initial_cash,
        final_value=final_value,
        total_return=(final_value - initial_cash) / initial_cash,
        total_taxes_paid=0.0,
        equity_curve=equity_curve,
        daily_log=daily_log,
        trade_log=[{
            "date": first_ts.date().isoformat(),
            "permno": 0,
            "side": "buy",
            "shares": shares,
            "price": float(first["close"]),
            "amount": shares * float(first["close"]),
            "st_gain": 0.0,
            "lt_gain": 0.0,
            "reason": "initial_buy",
        }],
    )
