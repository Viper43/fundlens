"""Fake prices and a fake AI model, so tests are fast, exact and need no internet or key.

The MCP connection is real, but runs inside the test instead of in a separate program.
"""
from contextlib import asynccontextmanager
from datetime import date, timedelta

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
}


def fake_service(request: httpx.Request) -> httpx.Response:
    """Behaves like mfapi.in. Prices grow a little every weekday for six years."""
    if request.url.path == "/mf/search":
        words = request.url.params["q"].lower().split()
        return httpx.Response(200, json=[{"schemeCode": c, "schemeName": n} for c, (n, _) in FUNDS.items()
                                         if all(w in n.lower() for w in words)])
    code = int(request.url.path.split("/")[-1])
    if code not in FUNDS:
        return httpx.Response(200, json={"meta": {}, "data": [], "status": "SUCCESS"})
    name, daily = FUNDS[code]
    days = [LAST_DAY - timedelta(days=n) for n in range(6 * 365) if (LAST_DAY - timedelta(days=n)).weekday() < 5]
    prices = [{"date": d.strftime("%d-%m-%Y"), "nav": f"{100 * (1 + daily) ** (d - days[-1]).days:.4f}"} for d in days]
    return httpx.Response(200, json={"meta": {"scheme_name": name, "scheme_category": "Equity"}, "data": prices})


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
