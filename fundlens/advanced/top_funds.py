"""A tool that ranks: which funds grew the most? It compares every fund in India, not just the ones a user can name."""
import re
from collections import defaultdict
from datetime import timedelta

from ..calculations import MAX_GAP, UnitsChanged, check_units, growth, years_before
from ..fund_data import FundData, FundDataError, Listed, Price

# AMFI's price list for a past week is one download. A week always has a trading day, even with holidays.
WEEK = timedelta(days=7)
_SIZES = {"small", "mid", "large", "multi", "flexi"}


def _words(text: str) -> set[str]:
    text = re.sub(r"\b(small|mid|large|multi|flexi) ?-?caps?\b", r"\1 cap", text.lower())
    text = re.sub(r"\btax[- ]?sav\w+", "elss", text)
    return {word.removesuffix("s") for word in re.findall(r"[a-z]+", text)} - {"fund", "scheme", "mutual", "and", "the", "of"}


def is_kind(fund: Listed, kind: str) -> bool:
    """Does "small cap", "elss", "index" or "gold" describe this fund? Its category and its name both count."""
    wanted, category = _words(kind), _words(fund.category)
    if wanted & _SIZES and wanted & _SIZES != category & _SIZES:
        return False  # "mid cap" must not find Large & Mid Cap funds
    return wanted <= category | _words(fund.name)


class TopFundsTool:
    def __init__(self, data: FundData):
        self._data = data

    def top_funds(self, years: int = 3, count: int = 5, category: str = "") -> dict:
        """List the 1 to 10 funds that grew the most over the last 1 to 10 years, highest first. Use this when the
        question asks for the top or best performing funds and names no fund. It needs no code, so don't search first.
        `category` keeps only one kind of fund, for example "small cap", "ELSS", "index" or "gold". Leave it empty for
        all funds. It says what grew in the past, not which fund is good."""
        if not 1 <= years <= 10:
            raise FundDataError("Choose between 1 and 10 years.")
        if not 1 <= count <= 10:
            raise FundDataError("Choose between 1 and 10 funds.")
        # Direct plans have no commission, and growth plans pay nothing out, so their prices can be compared.
        now = [f for f in self._data.every_fund() if f.open_ended and "direct" in f.plan.lower()
               and "growth" in f.option.lower() and is_kind(f, category)]
        if not now:
            raise FundDataError(f'There are no funds of the kind "{category}". Try small cap, ELSS, flexi cap or index.')
        newest = max(f.price.day for f in now)
        start = years_before(newest, years)
        before = defaultdict(list)
        for fund in self._data.every_fund(start - WEEK, start):
            before[fund.code].append(fund.price)

        grown = []
        for fund in now:
            first = [p for p in before[fund.code] if p.day <= years_before(fund.price.day, years)]
            if first and newest - fund.price.day <= MAX_GAP:  # it is old enough, and still has new prices
                grown.append((fund, growth(max(first, key=lambda p: p.day), fund.price, years)))
        grown.sort(key=lambda pair: -pair[1]["total_return_percent"])

        top = []
        for fund, numbers in grown:
            if len(top) == count:
                break
            if self._comparable(fund, numbers["from"]):
                top.append({"fund": f"{fund.name} - {fund.plan} - {fund.option}", "code": fund.code,
                            "category": fund.category.split(" - ", 1)[-1], **numbers})
        if not top:
            raise FundDataError(f"No fund of this kind has prices for the last {years} year(s).")
        return {"compared": len(grown), "kind": category or "all", "plans": "direct plans, growth option", "years": years,
                "funds": top}

    def _comparable(self, fund: Listed, start: str) -> bool:
        """Two prices can't show that a fund changed its units in between, and that would put it at the top. So look at
        every day, but only for the few funds that would be listed."""
        prices: list[Price] = self._data.history(fund.code).prices
        try:
            check_units(fund.name, [p for p in prices if p.day.isoformat() >= start])
        except UnitsChanged:
            return False
        return True
