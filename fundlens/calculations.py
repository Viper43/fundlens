"""The maths. Plain Python, so it can be tested exactly. The LLM never calculates anything."""
from datetime import date, timedelta

from .fund_data import FundDataError, History, Listed, Price

MAX_GAP = timedelta(days=10)  # markets close for weekends and holidays, never for longer than this
MAX_ONE_DAY_MOVE = 5  # times. Real moves stay far below it: the largest found was 2.1, when a debt fund got lost money back


class UnitsChanged(FundDataError):
    """The fund swapped its units for bigger or smaller ones, so two prices can't be compared."""


def years_before(day: date, years: int) -> date:
    try:
        return day.replace(year=day.year - years)
    except ValueError:  # 29 February
        return day.replace(year=day.year - years, day=28)


def open_funds(listed: list[Listed]) -> list[Listed]:
    """Closed and merged funds stay in AMFI's list with their last price, so leave out the old prices."""
    newest = max(fund.price.day for fund in listed)
    return [fund for fund in listed if newest - fund.price.day <= MAX_GAP]


def price_on(prices: list[Price], day: date) -> Price:
    """The last price on or before `day`."""
    earlier = [p for p in prices if p.day <= day]
    if not earlier or day - earlier[-1].day > MAX_GAP:
        raise FundDataError(f"There is no price for {day:%d %b %Y}.")
    return earlier[-1]


def check_units(name: str, prices: list[Price]) -> None:
    """Some funds turned ten units of Rs 100 into one unit of Rs 1,000. That looks like 900% growth, but nobody gained."""
    for before, after in zip(prices, prices[1:]):
        if not 1 / MAX_ONE_DAY_MOVE < after.nav / before.nav < MAX_ONE_DAY_MOVE:
            raise UnitsChanged(f"{name} changed the size of its units on {after.day:%d %b %Y}, "
                               "so its growth over this period can't be worked out from its prices.")


def growth(start: Price, end: Price, years: int) -> dict:
    """Growth between two prices that are `years` years apart: in total, and per year (CAGR)."""
    times = end.nav / start.nav
    return {
        "years": years, "from": start.day.isoformat(), "to": end.day.isoformat(),
        "start_nav": round(start.nav, 4), "end_nav": round(end.nav, 4),
        "total_return_percent": round((times - 1) * 100, 2),
        "return_per_year_percent": round((times ** (1 / years) - 1) * 100, 2),
    }


def period_return(history: History, years: int) -> dict:
    """How much a fund grew over the last `years` years."""
    end = history.prices[-1]
    start_day = years_before(end.day, years)
    if history.prices[0].day > start_day:
        raise FundDataError(f"{history.name} is younger than {years} year(s): its first price is from "
                            f"{history.prices[0].day:%d %b %Y}.")
    start = price_on(history.prices, start_day)
    check_units(history.name, [p for p in history.prices if p.day >= start.day])
    return {"fund": history.name, "code": history.code, **growth(start, end, years)}
