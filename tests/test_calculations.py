from datetime import date, timedelta

import pytest

from fundlens.calculations import period_return, price_on, years_before
from fundlens.fund_data import FundDataError, History, Price


def history(*points):
    return History(1, "Alpha", "Equity", [Price(date.fromisoformat(d), nav) for d, nav in points])


def test_doubling_in_three_years_is_26_percent_a_year():
    result = period_return(history(("2023-12-21", 50.0), ("2026-12-21", 100.0)), 3)
    assert result["total_return_percent"] == 100.0
    assert result["return_per_year_percent"] == 25.99  # 2 ** (1/3) - 1


def test_a_loss_is_negative():
    assert period_return(history(("2025-12-21", 100.0), ("2026-12-21", 80.0)), 1)["return_per_year_percent"] == -20.0


def test_uses_the_last_price_before_a_holiday():
    prices = history(("2026-12-17", 10.0), ("2026-12-18", 11.0), ("2026-12-21", 12.0)).prices
    assert price_on(prices, date(2026, 12, 20)).nav == 11.0


def test_a_long_gap_in_prices_is_an_error():
    with pytest.raises(FundDataError):
        price_on([Price(date(2026, 1, 1), 10.0)], date(2026, 1, 1) + timedelta(days=11))


def test_a_young_fund_gives_a_clear_error():
    with pytest.raises(FundDataError, match="younger than 3 year"):
        period_return(history(("2025-01-01", 10.0), ("2026-12-21", 12.0)), 3)


def test_leap_day():
    assert years_before(date(2024, 2, 29), 1) == date(2023, 2, 28)
