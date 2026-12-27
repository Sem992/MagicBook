from datetime import date

from services.season_calendar import active_winter_period


def test_winter_season_boundaries_cross_year():
    assert active_winter_period(date(2026, 12, 1)) == (date(2026, 12, 1), date(2027, 2, 28))
    assert active_winter_period(date(2027, 2, 28)) == (date(2026, 12, 1), date(2027, 2, 28))
    assert active_winter_period(date(2027, 3, 1)) is None
    assert active_winter_period(date(2026, 11, 30)) is None
    assert active_winter_period(date(2027, 2, 27)) == (date(2026, 12, 1), date(2027, 2, 28))


def test_leap_year_still_ends_on_february_28_as_requested():
    assert active_winter_period(date(2027, 12, 1)) == (date(2027, 12, 1), date(2028, 2, 28))
    assert active_winter_period(date(2028, 2, 29)) is None
