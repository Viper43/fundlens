"""What the agent can do. Each function has one job and returns plain data.

The names, type hints and docstrings are sent to the LLM: they are how it decides which tool to use.
"""
from .calculations import period_return
from .fund_data import FundData, FundDataError

Years = int


class FundTools:
    def __init__(self, data: FundData):
        self._data = data

    def search_funds(self, name: str) -> list[dict]:
        """Find mutual funds by name and get their codes. Every other tool needs a code, so start here.
        Use only the fund's name, for example "parag parikh flexi cap"."""
        found = self._data.search(name.strip())
        # Growth plans come first: their NAV shows the full return, because nothing is paid out.
        ranked = sorted(found, key=lambda f: ("growth" not in f.name.lower(), "direct" not in f.name.lower(), len(f.name)))
        return [{"code": f.code, "name": f.name} for f in ranked[:8]]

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

    def compare_funds(self, codes: list[int], years: Years) -> list[dict]:
        """Compare the past growth of 2 to 5 funds over the same number of years, highest first."""
        unique = list(dict.fromkeys(codes))
        if not 2 <= len(unique) <= 5:
            raise FundDataError("Choose 2 to 5 different funds.")
        results = [self.fund_return(code, years) for code in unique]
        return sorted(results, key=lambda r: -r["return_per_year_percent"])

    def all(self) -> list:
        return [self.search_funds, self.latest_nav, self.fund_return, self.compare_funds]
