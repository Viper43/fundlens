import httpx
import pytest

from fundlens.fund_data import FundData, FundDataError
from fundlens.tools import FundTools


@pytest.fixture
def tools(data):
    return FundTools(data)


def test_search_puts_the_direct_growth_plan_first(tools):
    assert [f["code"] for f in tools.search_funds("alpha flexi cap")] == [1, 2, 4]


def test_latest_nav_is_the_newest_price(tools):
    assert tools.latest_nav(1)["date"] == "2026-12-21"


def test_compare_is_sorted_and_ignores_repeats(tools):
    results = tools.compare_funds([3, 1, 3], 3)
    assert [r["code"] for r in results] == [1, 3]


@pytest.mark.parametrize("codes", [[1], [1, 1], [1, 2, 3, 4, 5, 6]])
def test_compare_needs_two_to_five_funds(tools, codes):
    with pytest.raises(FundDataError, match="2 to 5"):
        tools.compare_funds(codes, 3)


def test_unknown_code(tools):
    with pytest.raises(FundDataError, match="no fund with code 999"):
        tools.latest_nav(999)


def test_years_must_make_sense(tools):
    with pytest.raises(FundDataError, match="1 and 10"):
        tools.fund_return(1, 0)


def test_service_down_gives_a_plain_message():
    broken = FundData(client=httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(503)), base_url="https://x"))
    with pytest.raises(FundDataError, match="did not answer"):
        broken.search("alpha")


def test_zero_prices_are_ignored():
    body = {"meta": {"scheme_name": "A"}, "data": [{"date": "02-01-2026", "nav": "10"}, {"date": "01-01-2026", "nav": "0"}]}
    data = FundData(client=httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, json=body)), base_url="https://x"))
    assert [p.nav for p in data.history(1).prices] == [10.0]
