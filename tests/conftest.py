"""Fake prices and a fake AI model, so tests are fast, exact and need no internet or key.

The MCP connection is real, but runs inside the test instead of in a separate program.
"""
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta

import httpx
import pytest
from langchain_core.messages import AIMessage
from mcp.shared.memory import create_connected_server_and_client_session

from fundlens.agent import FundLens
from fundlens.config import Settings
from fundlens.fund_data import FundData
from fundlens.mcp_server import build_server

LAST_DAY = date(2026, 12, 21)
FUNDS = {
    1: ("Alpha Flexi Cap Fund - Direct Plan - Growth", 0.0004),
    2: ("Alpha Flexi Cap Fund - Regular Plan - Growth", 0.0003),
    3: ("Beta Large Cap Fund - Direct Plan - Growth", 0.0002),
    4: ("Alpha Flexi Cap Fund - Direct Plan - IDCW", 0.0004),
    5: ("Gamma Large Cap Fund - Direct Plan - Growth", 0.0001),  # on UNIT_CHANGE, ten of its units became one
}
CATEGORIES = {"Equity Scheme - Flexi Cap Fund": [1, 2, 4], "Equity Schemes - Large Cap Fund": [3, 5]}
FIRST_DAY = LAST_DAY - timedelta(days=6 * 365 - 1)
UNIT_CHANGE = date(2025, 6, 2)


def nav(code: int, day: date) -> float:
    price = 100 * (1 + FUNDS[code][1]) ** (day - FIRST_DAY).days
    return price * 10 if code == 5 and day >= UNIT_CHANGE else price


def weekdays(first: date, last: date) -> list[date]:
    days = [first + timedelta(days=n) for n in range((last - first).days + 1)]
    return [day for day in days if day.weekday() < 5]


def fake_amfi(request: httpx.Request) -> httpx.Response:
    """Like AMFI's two files with every fund. They have the same columns in a different order."""
    dates, columns = [LAST_DAY], ["Scheme Code", "ISIN", "Scheme Name", "Plan", "Option", "Net Asset Value", "Date"]
    if "frmdt" in request.url.params:
        dates = weekdays(*(datetime.strptime(request.url.params[name], "%d-%b-%Y").date() for name in ("frmdt", "todt")))
        columns = ["Scheme Code", "Scheme Name", "Plan", "Option", "ISIN", "Net Asset Value", "Date"]
    lines = [";".join(columns)]
    for category, codes in CATEGORIES.items():
        lines += ["", f"Open Ended Schemes({category})", "", "Some Mutual Fund", ""]
        for code in codes:
            name, plan, option = FUNDS[code][0].split(" - ")
            for day in (day for day in dates if day >= FIRST_DAY):
                row = {"Scheme Code": str(code), "ISIN": "-", "Scheme Name": name, "Plan": plan, "Option": option,
                       "Net Asset Value": f"{nav(code, day):.4f}", "Date": f"{day:%d-%b-%Y}"}
                lines.append(";".join(row[column] for column in columns))
    for price in ("N.A.", "10.0"):  # a fund that closed long ago: it stays in AMFI's list, with an old date
        row = {"Scheme Code": "9", "Scheme Name": "Closed Fund", "Plan": "Direct Plan", "Option": "Growth",
               "Net Asset Value": price, "Date": "02-Jul-2018" if len(dates) == 1 else f"{dates[-1]:%d-%b-%Y}"}
        lines.append(";".join(row.get(column, "-") for column in columns))
    return httpx.Response(200, text="\r\n".join(lines))


def fake_service(request: httpx.Request) -> httpx.Response:
    """Behaves like mfapi.in. Prices grow a little every weekday for six years."""
    if "amfiindia" in request.url.host:
        return fake_amfi(request)
    if request.url.path == "/mf/search":
        words = request.url.params["q"].lower().split()
        return httpx.Response(200, json=[{"schemeCode": c, "schemeName": n} for c, (n, _) in FUNDS.items()
                                         if all(w in n.lower() for w in words)])
    code = int(request.url.path.split("/")[-1])
    if code not in FUNDS:
        return httpx.Response(200, json={"meta": {}, "data": [], "status": "SUCCESS"})
    days = weekdays(FIRST_DAY, LAST_DAY)
    prices = [{"date": d.strftime("%d-%m-%Y"), "nav": f"{nav(code, d):.4f}"} for d in reversed(days)]
    return httpx.Response(200, json={"meta": {"scheme_name": FUNDS[code][0], "scheme_category": "Equity"}, "data": prices})


@pytest.fixture
def data():
    return FundData(client=httpx.Client(transport=httpx.MockTransport(fake_service), base_url="https://test"))


class FakeModel:
    """Plays back a list of replies, or raises the ones that are errors, and remembers what it was sent."""

    def __init__(self, *replies):
        self.replies, self.seen = list(replies), []

    def bind_tools(self, tools):
        self.tool_names = [t.name for t in tools]
        return self

    async def ainvoke(self, messages):
        self.seen.append(messages)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return AIMessage(reply) if isinstance(reply, str) else reply


def groq_error(kind, status, text="no"):
    return kind(text, response=httpx.Response(status, request=httpx.Request("POST", "https://test")), body=None)


def call(name, /, **args):
    return AIMessage("", tool_calls=[{"name": name, "args": args, "id": f"id-{name}"}])


@pytest.fixture
def make_lens(data):
    @asynccontextmanager
    async def session():
        async with create_connected_server_and_client_session(build_server(data)) as connected:
            yield connected

    def make(*replies, **settings):
        model = FakeModel(*replies) if replies else None
        lens = FundLens(Settings(**{"groq_api_key": "", "ask_before_tools": False, **settings}), model, session)
        lens.fake_model = model
        return lens

    return make
