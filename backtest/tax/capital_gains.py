"""
U.S. federal capital gains tax model for single filers, 2005-2025.

Covers Bush-era linked LT brackets (2005-2012), ATRA + NIIT (2013-2017),
and TCJA unlinked LT brackets (2018-2025). Short-term gains use ordinary
marginal rates; long-term gains use preferential tiers.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import NamedTuple


class FilingStatus(str, Enum):
    SINGLE = "single"
    JOINT = "joint"


@dataclass(frozen=True)
class TaxYearRules:
    year: int
    ordinary_brackets: tuple[tuple[float, float], ...]
    lt_linked: bool
    lt_0_threshold: float
    lt_15_threshold: float
    lt_low_rate: float
    niit_threshold: float = 200_000.0
    niit_rate: float = 0.038
    niit_start_year: int = 2013


class TaxBreakdown(NamedTuple):
    short_term_gain: float
    long_term_gain: float
    short_term_tax: float
    long_term_tax: float
    niit_tax: float
    total_tax: float


def _brackets_single() -> dict[int, tuple[tuple[float, float], ...]]:
    """Ordinary income brackets (upper bound, rate) for single filers."""
    return {
        2005: (
            (2_950, 0.10),
            (11_975, 0.15),
            (29_750, 0.25),
            (50_750, 0.28),
            (108_200, 0.33),
            (float("inf"), 0.35),
        ),
        2006: (
            (3_050, 0.10),
            (12_400, 0.15),
            (30_750, 0.25),
            (52_850, 0.28),
            (112_650, 0.33),
            (float("inf"), 0.35),
        ),
        2007: (
            (3_150, 0.10),
            (12_850, 0.15),
            (31_850, 0.25),
            (54_200, 0.28),
            (115_250, 0.33),
            (float("inf"), 0.35),
        ),
        2008: (
            (3_200, 0.10),
            (13_000, 0.15),
            (32_550, 0.25),
            (55_325, 0.28),
            (117_600, 0.33),
            (float("inf"), 0.35),
        ),
        2009: (
            (3_250, 0.10),
            (13_200, 0.15),
            (33_050, 0.25),
            (56_225, 0.28),
            (119_550, 0.33),
            (float("inf"), 0.35),
        ),
        2010: (
            (3_300, 0.10),
            (13_450, 0.15),
            (33_700, 0.25),
            (57_225, 0.28),
            (121_650, 0.33),
            (float("inf"), 0.35),
        ),
        2011: (
            (3_350, 0.10),
            (13_600, 0.15),
            (34_150, 0.25),
            (58_000, 0.28),
            (123_250, 0.33),
            (float("inf"), 0.35),
        ),
        2012: (
            (3_400, 0.10),
            (13_750, 0.15),
            (34_600, 0.25),
            (58_750, 0.28),
            (124_800, 0.33),
            (float("inf"), 0.35),
        ),
        2013: (
            (3_900, 0.10),
            (15_600, 0.15),
            (39_750, 0.25),
            (85_600, 0.28),
            (183_250, 0.33),
            (400_000, 0.35),
            (float("inf"), 0.396),
        ),
        2014: (
            (3_950, 0.10),
            (15_900, 0.15),
            (40_400, 0.25),
            (86_350, 0.28),
            (186_350, 0.33),
            (405_100, 0.35),
            (float("inf"), 0.396),
        ),
        2015: (
            (4_000, 0.10),
            (16_150, 0.15),
            (41_200, 0.25),
            (87_850, 0.28),
            (189_300, 0.33),
            (411_500, 0.35),
            (float("inf"), 0.396),
        ),
        2016: (
            (4_050, 0.10),
            (16_350, 0.15),
            (41_900, 0.25),
            (89_350, 0.28),
            (192_000, 0.33),
            (417_650, 0.35),
            (float("inf"), 0.396),
        ),
        2017: (
            (4_100, 0.10),
            (16_550, 0.15),
            (42_400, 0.25),
            (90_800, 0.28),
            (195_450, 0.33),
            (424_950, 0.35),
            (float("inf"), 0.396),
        ),
        2018: (
            (9_525, 0.10),
            (38_700, 0.12),
            (82_500, 0.22),
            (157_500, 0.24),
            (200_000, 0.32),
            (500_000, 0.35),
            (float("inf"), 0.37),
        ),
        2019: (
            (9_700, 0.10),
            (39_475, 0.12),
            (84_200, 0.22),
            (160_725, 0.24),
            (204_100, 0.32),
            (510_300, 0.35),
            (float("inf"), 0.37),
        ),
        2020: (
            (9_875, 0.10),
            (40_125, 0.12),
            (85_525, 0.22),
            (163_300, 0.24),
            (207_350, 0.32),
            (518_400, 0.35),
            (float("inf"), 0.37),
        ),
        2021: (
            (9_950, 0.10),
            (40_525, 0.12),
            (86_375, 0.22),
            (164_925, 0.24),
            (209_425, 0.32),
            (523_600, 0.35),
            (float("inf"), 0.37),
        ),
        2022: (
            (10_275, 0.10),
            (41_775, 0.12),
            (89_075, 0.22),
            (170_050, 0.24),
            (215_950, 0.32),
            (539_900, 0.35),
            (float("inf"), 0.37),
        ),
        2023: (
            (11_000, 0.10),
            (44_725, 0.12),
            (95_375, 0.22),
            (182_100, 0.24),
            (231_250, 0.32),
            (578_125, 0.35),
            (float("inf"), 0.37),
        ),
        2024: (
            (11_600, 0.10),
            (47_150, 0.12),
            (100_525, 0.22),
            (191_950, 0.24),
            (243_725, 0.32),
            (609_350, 0.35),
            (float("inf"), 0.37),
        ),
        2025: (
            (11_925, 0.10),
            (48_475, 0.12),
            (103_350, 0.22),
            (197_300, 0.24),
            (250_525, 0.32),
            (626_350, 0.35),
            (float("inf"), 0.37),
        ),
    }


def _lt_thresholds_single() -> dict[int, tuple[float, float, float, bool]]:
    """
    (lt_0_top, lt_15_top, lt_low_rate, linked) per year.
    linked=True means LT tiers follow ordinary-income stacking rules.
    """
    rows: dict[int, tuple[float, float, float, bool]] = {}
    bush = [
        (2005, 29_700, 326_450, 0.05),
        (2006, 30_650, 336_550, 0.05),
        (2007, 31_850, 349_700, 0.05),
        (2008, 32_550, 357_700, 0.00),
        (2009, 33_050, 363_750, 0.00),
        (2010, 34_000, 373_650, 0.00),
        (2011, 34_500, 379_150, 0.00),
        (2012, 35_350, 388_350, 0.00),
    ]
    for year, z, top15, low in bush:
        rows[year] = (z, top15, low, True)

    atra = [
        (2013, 36_900, 406_750, 0.00),
        (2014, 37_400, 413_200, 0.00),
        (2015, 37_450, 413_200, 0.00),
        (2016, 37_650, 415_050, 0.00),
        (2017, 37_950, 418_400, 0.00),
    ]
    for year, z, top15, low in atra:
        rows[year] = (z, top15, low, True)

    tcja = [
        (2018, 38_600, 425_800, 0.00),
        (2019, 39_375, 434_550, 0.00),
        (2020, 40_000, 441_450, 0.00),
        (2021, 40_400, 445_850, 0.00),
        (2022, 41_675, 459_750, 0.00),
        (2023, 44_625, 492_300, 0.00),
        (2024, 47_025, 518_900, 0.00),
        (2025, 48_350, 533_400, 0.00),
    ]
    for year, z, top15, low in tcja:
        rows[year] = (z, top15, low, False)

    return rows


def get_tax_rules(year: int, filing_status: FilingStatus = FilingStatus.SINGLE) -> TaxYearRules:
    if filing_status != FilingStatus.SINGLE:
        raise NotImplementedError("Only single filing status is modeled.")

    year = max(2005, min(2025, year))
    ordinary = _brackets_single().get(year)
    if ordinary is None:
        available = sorted(_brackets_single())
        ordinary = _brackets_single()[available[-1]]

    lt = _lt_thresholds_single().get(year)
    if lt is None:
        available = sorted(_lt_thresholds_single())
        lt = _lt_thresholds_single()[available[-1]]

    z, top15, low, linked = lt
    return TaxYearRules(
        year=year,
        ordinary_brackets=ordinary,
        lt_linked=linked,
        lt_0_threshold=z,
        lt_15_threshold=top15,
        lt_low_rate=low,
    )


def _marginal_tax_on_income(income: float, brackets: tuple[tuple[float, float], ...]) -> float:
    if income <= 0:
        return 0.0

    tax = 0.0
    prev = 0.0
    for upper, rate in brackets:
        taxable = min(income, upper) - prev
        if taxable <= 0:
            break
        tax += taxable * rate
        prev = upper
        if income <= upper:
            break
    return tax


def _tax_on_lt_linked(
    st_gain: float,
    lt_gain: float,
    rules: TaxYearRules,
) -> float:
    if lt_gain <= 0:
        return 0.0

    total = max(st_gain, 0.0) + lt_gain
    if total <= rules.lt_0_threshold:
        return lt_gain * rules.lt_low_rate
    if total <= rules.lt_15_threshold:
        return lt_gain * 0.15
    return lt_gain * 0.20


def _tax_on_lt_unlinked(lt_gain: float, rules: TaxYearRules) -> float:
    if lt_gain <= 0:
        return 0.0

    remaining = lt_gain
    tax = 0.0

    tier0 = min(remaining, rules.lt_0_threshold)
    tax += tier0 * rules.lt_low_rate
    remaining -= tier0

    tier15_cap = max(rules.lt_15_threshold - rules.lt_0_threshold, 0.0)
    tier15 = min(remaining, tier15_cap)
    tax += tier15 * 0.15
    remaining -= tier15

    if remaining > 0:
        tax += remaining * 0.20
    return tax


def _niit(investment_income: float, magi: float, rules: TaxYearRules) -> float:
    if rules.year < rules.niit_start_year:
        return 0.0
    if magi <= rules.niit_threshold:
        return 0.0
    excess = magi - rules.niit_threshold
    base = max(min(investment_income, excess), 0.0)
    return base * rules.niit_rate


def compute_annual_tax(
    short_term_net: float,
    long_term_net: float,
    year: int,
    filing_status: FilingStatus = FilingStatus.SINGLE,
) -> TaxBreakdown:
    """
    Compute federal tax on net realized capital gains for a tax year.

    Net losses in one category offset gains in the other (up to the combined
    net). Only capital gains are assumed as income.
    """
    rules = get_tax_rules(year, filing_status)

    st = short_term_net
    lt = long_term_net

    if st < 0 and lt > 0:
        offset = min(-st, lt)
        st += offset
        lt -= offset
    elif lt < 0 and st > 0:
        offset = min(-lt, st)
        lt += offset
        st -= offset

    st_gain = max(st, 0.0)
    lt_gain = max(lt, 0.0)

    st_tax = _marginal_tax_on_income(st_gain, rules.ordinary_brackets)

    if rules.lt_linked:
        lt_tax = _tax_on_lt_linked(st_gain, lt_gain, rules)
    else:
        lt_tax = _tax_on_lt_unlinked(lt_gain, rules)

    investment_income = st_gain + lt_gain
    magi = investment_income
    niit_tax = _niit(investment_income, magi, rules)

    total = st_tax + lt_tax + niit_tax
    return TaxBreakdown(
        short_term_gain=st_gain,
        long_term_gain=lt_gain,
        short_term_tax=st_tax,
        long_term_tax=lt_tax,
        niit_tax=niit_tax,
        total_tax=total,
    )
