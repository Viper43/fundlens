"""How much a fund moves."""
import math
import statistics
from datetime import date

import pytest

from fundlens.advanced.volatility import VolatilityTool, month_ends, yearly_volatility
from fundlens.fund_data import FundDataError, History, Price
from fundlens.mcp_server import build_server


def history(*points):
    return History(1, "Alpha", "Equity", [Price(date.fromisoformat(d), nav) for d, nav in points])


def test_takes_the_last_price_of_each_finished_month():
    prices = history(("2026-01-05", 10), ("2026-01-30", 11), ("2026-02-27", 12), ("2026-03-02", 13), ("2026-03-31", 14),
                     ("2026-04-02", 15))
    assert month_ends(prices, 1) == [11, 12, 14]


def test_ignores_months_before_the_period():
    prices = history(("2024-06-28", 5), ("2025-12-31", 10), ("2026-01-30", 11), ("2026-02-10", 12))
    assert month_ends(prices, 1) == [10, 11]


def test_a_steady_fund_has_no_volatility():
    assert yearly_volatility([100 * 1.01 ** n for n in range(13)]) == 0


def test_formula():
    growth = [0.1, -0.1] * 6
    navs = [100.0]
    for g in growth:
        navs.append(navs[-1] * (1 + g))
    assert yearly_volatility(navs) == round(statistics.stdev(growth) * math.sqrt(12) * 100, 2)


def test_a_year_of_data_is_needed():
    with pytest.raises(FundDataError):
        yearly_volatility([100.0] * 12)


def test_tool_result(data):
    result = VolatilityTool(data).fund_volatility(1, 3)
    assert result["fund"].startswith("Alpha Flexi Cap") and result["years"] == 3
    assert result["volatility_percent"] < 1  # the test fund grows very steadily
    assert {"code", "from", "to"} <= set(result)


def test_years_must_be_1_to_10(data):
    for years in (0, 11):
        with pytest.raises(FundDataError, match="between 1 and 10 years"):
            VolatilityTool(data).fund_volatility(1, years)


async def test_the_tool_is_shared_over_mcp_with_a_real_description(data):
    tools = {t.name: t for t in await build_server(data).list_tools()}
    assert "fund_volatility" in tools
    description = tools["fund_volatility"].description
    assert "yourself" not in description and len(description) > 40


def test_one_year_has_twelve_months_of_growth(data):
    result = VolatilityTool(data).fund_volatility(1, 1)
    assert len(month_ends(data.history(1), 1)) == 13
    assert (result["from"], result["to"]) == ("2025-11-28", "2026-11-30")  # the last price is from 21 December 2026


def test_a_young_fund_gives_a_clear_error(data):
    with pytest.raises(FundDataError, match="does not have 7 full year"):
        VolatilityTool(data).fund_volatility(1, 7)  # the test fund has six years of prices
