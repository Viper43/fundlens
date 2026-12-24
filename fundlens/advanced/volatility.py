"""A tool for risk: how bumpy was the ride? Two funds can grow equally while one swings far more."""
import math
import statistics

from ..calculations import check_units
from ..fund_data import FundData, FundDataError, History, Price


def _month_end_prices(history: History, years: int) -> list[Price]:
    last = {(p.day.year, p.day.month): p for p in history.prices}  # later prices overwrite earlier ones
    newest = history.prices[-1].day
    this_month = newest.year * 12 + newest.month
    # `years` * 12 months of growth need one more month end, as the starting point.
    return [price for (year, month), price in last.items()
            if this_month - years * 12 - 1 <= year * 12 + month < this_month]


def month_ends(history: History, years: int) -> list[float]:
    """The last NAV of each finished month in the last `years` years, oldest first, and of the month before them.

    The month of the newest price is left out, because it may not be finished yet.
    """
    return [price.nav for price in _month_end_prices(history, years)]


def yearly_volatility(month_end_navs: list[float]) -> float:
    """Standard deviation of the monthly growth, scaled to a year, in percent."""
    if len(month_end_navs) < 13:
        raise FundDataError("At least one full year of prices is needed to judge how much a fund moves.")
    growth = [after / before - 1 for before, after in zip(month_end_navs, month_end_navs[1:])]
    return round(statistics.stdev(growth) * math.sqrt(12) * 100, 2)


class VolatilityTool:
    def __init__(self, data: FundData):
        self._data = data

    def fund_volatility(self, code: int, years: int) -> dict:
        """Get how much a fund's price moved up and down over the last 1 to 10 years: its yearly volatility in percent.
        Use this for questions about risk, ups and downs, swings or stability. A higher number means a bumpier ride.
        It does not say how much the fund grew."""
        if not 1 <= years <= 10:
            raise FundDataError("Choose between 1 and 10 years.")
        history = self._data.history(code)
        prices = _month_end_prices(history, years)
        if len(prices) < years * 12 + 1:
            raise FundDataError(f"{history.name} does not have {years} full year(s) of monthly prices: "
                                f"its first price is from {history.prices[0].day:%d %b %Y}.")
        check_units(history.name, [p for p in history.prices if p.day >= prices[0].day])
        return {
            "fund": history.name, "code": code, "years": years,
            "from": prices[0].day.isoformat(), "to": prices[-1].day.isoformat(),
            "volatility_percent": yearly_volatility([p.nav for p in prices]),
        }
