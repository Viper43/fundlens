"""Gets fund data from mfapi.in, a free service that republishes AMFI prices one fund at a time, and from AMFI itself,
which has files with the prices of every fund."""
import re
from dataclasses import dataclass
from datetime import date, datetime
from functools import lru_cache

import httpx

from .config import Settings

AMFI = "https://portal.amfiindia.com"
_CATEGORY_LINE = re.compile(r"(Open Ended|Close Ended|Interval Fund) Schemes ?\((.+)\)")


class FundDataError(Exception):
    """A problem the user should be told about, in plain words."""


@dataclass(frozen=True)
class Fund:
    code: int
    name: str


@dataclass(frozen=True)
class Price:
    day: date
    nav: float


@dataclass(frozen=True)
class History:
    code: int
    name: str
    category: str
    prices: list[Price]  # oldest first


@dataclass(frozen=True)
class Listed:
    """One line of AMFI's files: a fund's price on one day."""
    code: int
    name: str
    plan: str      # "Direct Plan"
    option: str    # "Growth"
    open_ended: bool
    category: str  # "Equity Scheme - Small Cap Fund"
    price: Price


class FundData:
    def __init__(self, base_url: str | None = None, client: httpx.Client | None = None):
        self._client = client or httpx.Client(base_url=base_url or Settings().data_url, timeout=20)
        self.search = lru_cache(maxsize=128)(self._search)
        self.history = lru_cache(maxsize=64)(self._history)  # the same fund is downloaded once per run
        self.every_fund = lru_cache(maxsize=2)(self._every_fund)

    def _get(self, path: str, read=httpx.Response.json, **params):
        try:
            response = self._client.get(path, params=params or None)
            response.raise_for_status()
            return read(response)
        except (httpx.HTTPError, ValueError) as error:
            raise FundDataError("The fund data service did not answer. Please try again in a minute.") from error

    def _search(self, name: str) -> list[Fund]:
        return [Fund(int(f["schemeCode"]), f["schemeName"]) for f in self._get("/mf/search", q=name)]

    def _history(self, code: int) -> History:
        body = self._get(f"/mf/{code}")
        # Some old records have a NAV of 0, which would break every percentage.
        prices = [Price(datetime.strptime(p["date"], "%d-%m-%Y").date(), float(p["nav"])) for p in body.get("data", [])]
        prices = sorted((p for p in prices if p.nav > 0), key=lambda p: p.day)
        if not prices:
            raise FundDataError(f"There is no fund with code {code}.")
        meta = body["meta"]
        return History(code, meta["scheme_name"], meta.get("scheme_category") or "Unknown", prices)

    def _every_fund(self, first: date | None = None, last: date | None = None) -> list[Listed]:
        """The newest price of every fund or, with dates, all their prices from `first` to `last`."""
        if first is None:
            return self._get(f"{AMFI}/spages/NAVAll.txt", _read_amfi)
        return self._get(f"{AMFI}/DownloadNAVHistoryReport_Po.aspx", _read_amfi,
                         frmdt=f"{first:%d-%b-%Y}", todt=f"{last:%d-%b-%Y}")


def _read_amfi(response: httpx.Response) -> list[Listed]:
    """Lines look like `code;name;...;price;date`, below a line that names their category. The two files have the same
    columns in a different order, so the header line is used to find them."""
    columns, open_ended, category, funds = [], False, "", []
    for line in response.text.splitlines():
        cells = [cell.strip() for cell in line.split(";")]
        if cells[0] == "Scheme Code":
            columns = cells
        elif found := _CATEGORY_LINE.fullmatch(line.strip()):
            open_ended, category = found[1] == "Open Ended", found[2].strip()
        elif columns and len(cells) == len(columns):
            row = dict(zip(columns, cells))
            try:
                price = Price(datetime.strptime(row["Date"], "%d-%b-%Y").date(), float(row["Net Asset Value"]))
            except ValueError:  # "N.A."
                continue
            if price.nav > 0:
                funds.append(Listed(int(row["Scheme Code"]), row["Scheme Name"], row["Plan"], row["Option"],
                                    open_ended, category, price))
    if not funds:
        raise ValueError("There are no prices in this file.")
    return funds
