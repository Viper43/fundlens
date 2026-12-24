"""A new tool: how bumpy was the ride? Two funds can grow equally while one swings far more."""
from ..calculations import price_on, years_before  # noqa: F401  (you will need these)
from ..fund_data import FundData, FundDataError, History  # noqa: F401


def month_ends(history: History, years: int) -> list[float]:
    """The last NAV of each calendar month in the last `years` years, oldest first.

    Leave out the final month if it is the month of the newest price: it is not finished yet.
    """
    raise NotImplementedError("Task 1: see TASKS.md")


def yearly_volatility(month_end_navs: list[float]) -> float:
    """Standard deviation of the monthly growth, scaled to a year, in percent (2 decimals).

    monthly growth = this month / last month - 1
    yearly volatility = statistics.stdev(monthly growth) * sqrt(12) * 100
    Fewer than 13 month ends is too little to judge: raise FundDataError.
    """
    raise NotImplementedError("Task 1: see TASKS.md")


class VolatilityTool:
    def __init__(self, data: FundData):
        self._data = data

    def fund_volatility(self, code: int, years: int) -> dict:
        """(Write this docstring yourself: the LLM reads it to decide when to use the tool.)"""
        raise NotImplementedError("Task 1: see TASKS.md")
