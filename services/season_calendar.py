"""Calendar rules for the annual winter season (December 1 through February 28)."""
from datetime import date


def active_winter_period(day: date) -> tuple[date, date] | None:
    start_year = day.year if day.month == 12 else day.year - 1
    start = date(start_year, 12, 1)
    end = date(start_year + 1, 2, 28)
    return (start, end) if start <= day <= end else None
