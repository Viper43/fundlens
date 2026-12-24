"""The maths. Plain Python, so it can be tested exactly. The LLM never calculates anything."""
from datetime import date, timedelta

from .fund_data import FundDataError, History, Price

MAX_GAP = timedelta(days=10)  # markets close for weekends and holidays, never for longer than this


def years_before(day: date, years: int) -> date:
    try:
        return day.replace(year=day.year - years)
    except ValueError:  # 29 February
        return day.replace(year=day.year - years, day=28)


def price_on(prices: list[Price], day: date) -> Price:
    """The last price on or before `day`."""
    earlier = [p for p in prices if p.day <= day]
    if not earlier or day - earlier[-1].day > MAX_GAP:
        raise FundDataError(f"There is no price for {day:%d %b %Y}.")
    return earlier[-1]


def period_return(history: History, years: int) -> dict:
    """Growth over the last `years` years: in total, and per year (CAGR)."""
    end = history.prices[-1]
    start_day = years_before(end.day, years)
    if history.prices[0].day > start_day:
        raise FundDataError(f"{history.name} is younger than {years} year(s): its first price is from "
                            f"{history.prices[0].day:%d %b %Y}.")
    start = price_on(history.prices, start_day)
    growth = end.nav / start.nav
    return {
        "fund": history.name, "code": history.code, "years": years,
        "from": start.day.isoformat(), "to": end.day.isoformat(),
        "start_nav": round(start.nav, 4), "end_nav": round(end.nav, 4),
        "total_return_percent": round((growth - 1) * 100, 2),
        "return_per_year_percent": round((growth ** (1 / years) - 1) * 100, 2),
    }
