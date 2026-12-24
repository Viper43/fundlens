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
    results = tools.compare_funds(["beta large cap", "Alpha Flexicap", "Beta Largecap Fund"], 3)
    assert [r["code"] for r in results] == [1, 3]


@pytest.mark.parametrize("names", [["alpha"], ["alpha", "Alpha Flexi Cap"], []])
def test_compare_needs_two_to_five_funds(tools, names):
    with pytest.raises(FundDataError, match="2 to 5"):
        tools.compare_funds(names, 3)


def test_compare_says_which_fund_it_could_not_find(tools):
    with pytest.raises(FundDataError, match="couldn't find a fund called Zeta"):
        tools.compare_funds(["alpha", "Zeta"], 3)


def service_with(*names, prices=(), closed=()):
    """Like the real one: it finds a fund only if every word is written the same way. AMFI's list has no plans here."""
    def answer(request):
        if "amfiindia" in request.url.host:
            days = ["02-Jan-2014" if n in closed else "21-Dec-2026" for n in range(len(names))]
            lines = [f"{n};{name};;;{prices[n] if prices else 10};{day}" for n, (name, day) in enumerate(zip(names, days))]
            return httpx.Response(200, text="\n".join(["Scheme Code;Scheme Name;Plan;Option;Net Asset Value;Date", *lines]))
        words = request.url.params["q"].lower().split()
        return httpx.Response(200, json=[{"schemeCode": n, "schemeName": name} for n, name in enumerate(names)
                                         if all(word in name.lower() for word in words)])
    return FundTools(FundData(client=httpx.Client(transport=httpx.MockTransport(answer), base_url="https://test")))


@pytest.mark.parametrize("asked", ["Kotak Mid Cap", "kotak midcap", "Kotak Mid-Cap Fund"])
def test_search_puts_the_closest_name_first_in_any_spelling(asked):
    tools = service_with("Kotak Large & Mid Cap Fund - Direct Plan - Growth", "Kotak Nifty Midcap 50 Index Fund - Direct Plan - Growth",
                         "Kotak Mid Cap Fund (erstwhile Kotak Emerging Equity Scheme) - Direct Plan - Growth")
    assert "erstwhile" in tools.search_funds(asked)[0]["name"]


@pytest.mark.parametrize("asked", ["Mirae Asset Large & Mid Cap", "mirae asset large and midcap"])
def test_search_understands_and(asked):
    tools = service_with("Mirae Asset Large & Midcap Fund - Direct Plan - Growth", "Mirae Asset Large Cap Fund - Direct Plan - Growth")
    assert [fund["code"] for fund in tools.search_funds(asked)] == [0]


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


def test_search_picks_the_highest_price_when_plans_are_not_named():
    tools = service_with("Alpha Large and Midcap Fund - Direct Plan - Growth", "Alpha Midcap Fund", "Alpha Midcap Fund", "Alpha Midcap Fund",
                         prices=(1000, 49, 120, 104))
    assert [fund["code"] for fund in tools.search_funds("alpha mid cap")] == [2, 3, 1, 0]


def test_search_puts_closed_funds_last():
    tools = service_with("HSBC - Small Cap Fund - Growth Direct", "HSBC Small Cap Fund", closed=[0])
    assert [fund["code"] for fund in tools.search_funds("hsbc small cap")] == [1, 0]


def test_search_works_without_the_list_of_all_funds():
    def answer(request):
        if "amfiindia" in request.url.host:
            return httpx.Response(503)
        return httpx.Response(200, json=[{"schemeCode": 1, "schemeName": "Alpha Fund - Regular Plan - Growth"},
                                         {"schemeCode": 2, "schemeName": "Alpha Fund - Direct Plan - Growth"}])
    tools = FundTools(FundData(client=httpx.Client(transport=httpx.MockTransport(answer), base_url="https://test")))
    assert [fund["code"] for fund in tools.search_funds("alpha")] == [2, 1]
