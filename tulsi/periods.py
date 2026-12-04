"""Year, month, week, and the storage key for each ledger page."""

from __future__ import annotations

import calendar
from datetime import date

MONTHS = [
    "JAN",
    "FEB",
    "MAR",
    "APR",
    "MAY",
    "JUN",
    "JUL",
    "AUG",
    "SEP",
    "OCT",
    "NOV",
    "DEC",
]
MONTH_FULL = [
    "JANUARY",
    "FEBRUARY",
    "MARCH",
    "APRIL",
    "MAY",
    "JUNE",
    "JULY",
    "AUGUST",
    "SEPTEMBER",
    "OCTOBER",
    "NOVEMBER",
    "DECEMBER",
]


def month_name(month: int, *, full: bool = False) -> str:
    return (MONTH_FULL if full else MONTHS)[month - 1]


def format_date(year: int, month: int, day: int) -> str:
    """The date style used on the payment pages: 01-JAN-2026."""
    return f"{day:02d}-{MONTHS[month - 1]}-{year}"


def sheet_title(year: int, month: int) -> str:
    """The month title used on the drawn sheets: JANUARY-2026."""
    return f"{MONTH_FULL[month - 1]}-{year}"


def days_in_month(year: int, month: int) -> int:
    return calendar.monthrange(year, month)[1]


def weeks_in_month(year: int, month: int) -> list[tuple[int, int, int]]:
    """Weeks as drawn for a month: 1–7, 8–14, 15–21, 22–28, then the rest.

    Each item is (week number, first day, last day).
    """
    last = days_in_month(year, month)
    weeks: list[tuple[int, int, int]] = []
    start = 1
    number = 1
    while start <= last:
        end = min(start + 6, last)
        weeks.append((number, start, end))
        number += 1
        start = end + 1
    return weeks


def quarter_of(month: int) -> int:
    return (month - 1) // 3 + 1


def quarter_months(month: int) -> tuple[int, int]:
    start = (quarter_of(month) - 1) * 3 + 1
    return start, start + 2


def add_months(year: int, month: int, delta: int) -> tuple[int, int]:
    index = year * 12 + (month - 1) + delta
    return index // 12, index % 12 + 1


def period_key(kind: str, year: int, month: int, *, day: int = 1, week: int = 1) -> str:
    """Stable id of one ledger page. Daily and weekly keys cannot collide."""
    if kind == "daily":
        return f"{year}-{month:02d}-D{day:02d}"
    if kind == "weekly":
        return f"{year}-{month:02d}-W{week:02d}"
    if kind == "monthly":
        return f"{year}-{month:02d}"
    if kind == "quarterly":
        return f"{year}-Q{quarter_of(month)}"
    if kind == "half_yearly":
        half = 1 if month <= 6 else 2
        return f"{year}-H{half}"
    if kind == "yearly":
        return f"{year}-Y"
    raise ValueError(kind)


def period_match(kind: str, year: int, month: int) -> tuple[str, str]:
    """SQL fragment and one bound value covering that ledger's total for the month.

    Quarterly, half-yearly, and yearly totals cover the whole period that
    contains the selected month, because those books are not monthly pages.
    """
    if kind == "daily":
        return "period_key LIKE ?", f"{year}-{month:02d}-D%"
    if kind == "weekly":
        return "period_key LIKE ?", f"{year}-{month:02d}-W%"
    if kind == "monthly":
        return "period_key = ?", f"{year}-{month:02d}"
    if kind == "quarterly":
        return "period_key = ?", f"{year}-Q{quarter_of(month)}"
    if kind == "half_yearly":
        half = 1 if month <= 6 else 2
        return "period_key = ?", f"{year}-H{half}"
    if kind == "yearly":
        return "period_key = ?", f"{year}-Y"
    raise ValueError(kind)


def year_match(kind: str, year: int) -> tuple[str, str]:
    """SQL fragment and one bound value covering an entire year for one ledger kind."""
    if kind == "daily":
        return "period_key LIKE ?", f"{year}-%-D%"
    if kind == "weekly":
        return "period_key LIKE ?", f"{year}-%-W%"
    if kind == "monthly":
        return "period_key LIKE ? AND length(period_key) = 7", f"{year}-%"
    if kind == "quarterly":
        return "period_key LIKE ?", f"{year}-Q%"
    if kind == "half_yearly":
        return "period_key LIKE ?", f"{year}-H%"
    if kind == "yearly":
        return "period_key = ?", f"{year}-Y"
    raise ValueError(kind)


def period_caption(kind: str, year: int, month: int, *, day: int = 1, week: int = 1) -> str:
    """The date line under a payment page title."""
    if kind == "daily":
        return f"DATE: {format_date(year, month, day)}"
    if kind == "weekly":
        weeks = weeks_in_month(year, month)
        number, start, end = weeks[week - 1]
        return (
            f"WEEK {number}   ·   {format_date(year, month, start)}"
            f"  TO  {format_date(year, month, end)}"
        )
    if kind == "monthly":
        return f"DATE: {format_date(year, month, 1)}"
    if kind == "quarterly":
        start, end = quarter_months(month)
        return (
            f"QUARTER {quarter_of(month)}   ·   "
            f"{MONTH_FULL[start - 1]}–{MONTH_FULL[end - 1]} {year}"
        )
    if kind == "half_yearly":
        if month <= 6:
            return f"FIRST HALF   ·   JANUARY–JUNE {year}"
        return f"SECOND HALF   ·   JULY–DECEMBER {year}"
    if kind == "yearly":
        return f"YEAR {year}"
    raise ValueError(kind)


def banner_period(kind: str, year: int, month: int) -> str:
    """Right-hand cell of the page banner."""
    if kind in {"daily", "weekly", "monthly", "sales"}:
        return sheet_title(year, month)
    if kind == "quarterly":
        return f"Q{quarter_of(month)} {year}"
    if kind == "half_yearly":
        half = 1 if month <= 6 else 2
        return f"H{half} {year}"
    if kind == "yearly":
        return str(year)
    raise ValueError(kind)


def is_sunday(year: int, month: int, day: int) -> bool:
    return date(year, month, day).weekday() == 6
