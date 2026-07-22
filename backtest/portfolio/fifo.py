"""FIFO lot tracking with short-term / long-term gain classification."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Dict, List


@dataclass
class Lot:
    permno: int
    shares: int
    cost_per_share: float
    acquired: date


@dataclass
class RealizedGain:
    permno: int
    shares: int
    proceeds: float
    cost_basis: float
    gain: float
    st_gain: float
    lt_gain: float
    is_long_term: bool
    sell_date: date


@dataclass
class FifoPortfolio:
    cash: float
    lots: Dict[int, List[Lot]] = field(default_factory=dict)
    year_st_gain: float = 0.0
    year_lt_gain: float = 0.0
    trade_log: List[dict] = field(default_factory=list)

    LT_DAYS = 366

    def shares_held(self, permno: int) -> int:
        return sum(lot.shares for lot in self.lots.get(permno, []))

    def market_value(self, prices: Dict[int, float]) -> float:
        total = self.cash
        for permno, lot_list in self.lots.items():
            px = prices.get(permno)
            if px is None:
                continue
            total += sum(lot.shares for lot in lot_list) * px
        return total

    def buy(
        self,
        permno: int,
        shares: int,
        price: float,
        when: date,
        reason: str = "",
    ) -> None:
        if shares <= 0:
            return
        cost = shares * price
        self.cash -= cost
        self.lots.setdefault(permno, []).append(
            Lot(permno=permno, shares=shares, cost_per_share=price, acquired=when)
        )
        self.trade_log.append({
            "date": when.isoformat(),
            "permno": permno,
            "side": "buy",
            "shares": shares,
            "price": price,
            "amount": cost,
            "st_gain": 0.0,
            "lt_gain": 0.0,
            "reason": reason,
        })

    def sell(
        self,
        permno: int,
        shares: int,
        price: float,
        when: date,
        reason: str = "",
    ) -> RealizedGain | None:
        if shares <= 0:
            return None

        available = self.shares_held(permno)
        if shares > available:
            shares = available
        if shares == 0:
            return None

        proceeds = shares * price
        self.cash += proceeds

        remaining = shares
        st_gain = 0.0
        lt_gain = 0.0
        total_cost = 0.0
        lot_list = self.lots.get(permno, [])

        while remaining > 0 and lot_list:
            lot = lot_list[0]
            take = min(remaining, lot.shares)
            basis = take * lot.cost_per_share
            gain = take * price - basis
            total_cost += basis

            held_days = (when - lot.acquired).days
            if held_days >= self.LT_DAYS:
                lt_gain += gain
            else:
                st_gain += gain

            lot.shares -= take
            remaining -= take
            if lot.shares == 0:
                lot_list.pop(0)

        if not lot_list and permno in self.lots:
            del self.lots[permno]

        self.year_st_gain += st_gain
        self.year_lt_gain += lt_gain

        self.trade_log.append({
            "date": when.isoformat(),
            "permno": permno,
            "side": "sell",
            "shares": shares,
            "price": price,
            "amount": proceeds,
            "st_gain": st_gain,
            "lt_gain": lt_gain,
            "reason": reason,
        })

        is_long_term = lt_gain >= st_gain
        return RealizedGain(
            permno=permno,
            shares=shares,
            proceeds=proceeds,
            cost_basis=total_cost,
            gain=st_gain + lt_gain,
            st_gain=st_gain,
            lt_gain=lt_gain,
            is_long_term=is_long_term,
            sell_date=when,
        )

    def reset_year_gains(self) -> tuple[float, float]:
        st, lt = self.year_st_gain, self.year_lt_gain
        self.year_st_gain = 0.0
        self.year_lt_gain = 0.0
        return st, lt

    def apply_split(
        self,
        permno: int,
        share_multiplier: float,
        when: date,
    ) -> int:
        """
        Adjust FIFO lots for a stock split or reverse split.

        share_multiplier is curr_facpr / prev_facpr (e.g. 10.0 for a 10-for-1 split).
        Cost per share is divided by the same factor; total cost basis is unchanged.
        """
        if share_multiplier <= 0 or abs(share_multiplier - 1.0) < 1e-12:
            return 0

        lot_list = self.lots.get(permno)
        if not lot_list:
            return 0

        shares_before = self.shares_held(permno)
        for lot in lot_list:
            lot.shares = max(0, int(round(lot.shares * share_multiplier)))
            lot.cost_per_share /= share_multiplier

        self.lots[permno] = [lot for lot in lot_list if lot.shares > 0]
        if not self.lots[permno]:
            del self.lots[permno]

        shares_after = self.shares_held(permno)
        self.trade_log.append({
            "date": when.isoformat(),
            "permno": permno,
            "side": "split",
            "shares": shares_after,
            "price": share_multiplier,
            "amount": 0.0,
            "st_gain": 0.0,
            "lt_gain": 0.0,
            "reason": "stock_split",
        })
        return shares_after - shares_before

    @staticmethod
    def _as_date(when: date | datetime) -> date:
        if isinstance(when, datetime):
            return when.date()
        return when
