"""What the agent can do. Each function has one job and returns plain data.

The names, type hints and docstrings are sent to the LLM: they are how it decides which tool to use.
"""
import re

from .calculations import open_funds, period_return
from .fund_data import Fund, FundData, FundDataError

Years = int
CAP = re.compile(r"\b(small|mid|large|multi|flexi)[ -]?cap", re.I)  # "midcap", "mid-cap" and "mid cap" are the same
_NOT_PART_OF_A_NAME = {"fund", "scheme", "direct", "regular", "plan", "growth", "option", "and", "the"}
_PLANS = {"direct", "regular", "growth", "idcw", "dividend", "bonus"}


def words_in(name: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", CAP.sub(r"\1 cap", name.lower())))


class FundTools:
    def __init__(self, data: FundData):
        self._data = data

    def search_funds(self, name: str) -> list[dict]:
        """Find mutual funds by name and get their codes, closest name first. The tools for a single fund need a code,
        so search before you use them. compare_funds and top_funds need no code.
        Use only the fund's name, for example "parag parikh flexi cap"."""
        return [{"code": f.code, "name": f.name} for f in self._search(name)[:8]]

    def _search(self, name: str) -> list[Fund]:
        """The service finds "Mid Cap" only if it is written like that, so ask for both spellings."""
        plain = re.sub(r"&|\band\b", " ", name, flags=re.I)
        spellings = dict.fromkeys(" ".join(CAP.sub(cap, plain).split()) for cap in (r"\1 cap", r"\1cap"))
        found = {fund.code: fund for spelling in spellings for fund in self._data.search(spelling)}

        try:
            prices = {fund.code: fund.price.nav for fund in open_funds(self._data.every_fund())}
        except FundDataError:
            prices = {}  # only the order gets a little worse

        def order(fund: Fund):
            own_words = words_in(re.sub(r"\(.*?\)", " ", fund.name))  # without a former name in brackets
            plan = own_words & _PLANS
            return (
                fund.code not in prices,  # closed
                len(own_words - _NOT_PART_OF_A_NAME - words_in(name)),  # "Large Cap" must not give "Large & Mid Cap"
                plan != {"direct", "growth"},  # this plan has no commission, and its NAV shows the full return
                bool(plan),
                "growth" not in plan,
                # AMFI lists all plans of some funds under one name. Commissions and payouts only lower a price, so the
                # highest one is the direct growth plan.
                0 if plan else -prices.get(fund.code, 0),
                len(fund.name),
            )

        return sorted(found.values(), key=order)

    def latest_nav(self, code: int) -> dict:
        """Get a fund's latest price (NAV, net asset value) in rupees, with its date and category."""
        history = self._data.history(code)
        latest = history.prices[-1]
        return {"fund": history.name, "code": code, "category": history.category,
                "nav": round(latest.nav, 4), "date": latest.day.isoformat()}

    def fund_return(self, code: int, years: Years) -> dict:
        """Get how much a fund grew over the last 1 to 10 years, in total and per year."""
        if not 1 <= years <= 10:
            raise FundDataError("Choose between 1 and 10 years.")
        return period_return(self._data.history(code), years)

    def compare_funds(self, names: list[str], years: Years) -> list[dict]:
        """Compare the past growth of 2 to 5 funds over the same number of years, highest first. Use this once, with the
        names of all the funds, for example ["parag parikh flexi cap", "hdfc flexi cap"]. Don't search for codes first."""
        found = {name: self._search(name) for name in names[:6]}
        if missing := [name for name, funds in found.items() if not funds]:
            raise FundDataError(f"I couldn't find a fund called {' or '.join(missing)}. Try its full name.")
        codes = {funds[0].code for funds in found.values()}
        if not 2 <= len(codes) <= 5:
            raise FundDataError("Choose 2 to 5 different funds.")
        results = [self.fund_return(code, years) for code in codes]
        return sorted(results, key=lambda r: -r["return_per_year_percent"])

    def all(self) -> list:
        return [self.search_funds, self.latest_nav, self.fund_return, self.compare_funds]
