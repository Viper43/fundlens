"""Gets fund data from mfapi.in, a free service that republishes AMFI prices."""
from dataclasses import dataclass
from datetime import date, datetime
from functools import lru_cache

import httpx

from .config import Settings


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


class FundData:
    def __init__(self, base_url: str | None = None, client: httpx.Client | None = None):
        self._client = client or httpx.Client(base_url=base_url or Settings().data_url, timeout=20)
        self.search = lru_cache(maxsize=128)(self._search)
        self.history = lru_cache(maxsize=64)(self._history)  # the same fund is downloaded once per run

    def _get(self, path: str, **params):
        try:
            response = self._client.get(path, params=params or None)
            response.raise_for_status()
            return response.json()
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
