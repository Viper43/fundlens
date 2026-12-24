from datetime import date

import pytest
from conftest import call

from fundlens.advanced.top_funds import TopFundsTool, direct_growth, full_name, is_kind
from fundlens.advanced.volatility import VolatilityTool
from fundlens.fund_data import FundDataError, Listed, Price
from fundlens.guardrails import ADVICE_REFUSAL, PAST_RETURNS_NOTE, asks_for_top_funds
from fundlens.tools import FundTools


@pytest.fixture
def top_funds(data):
    return TopFundsTool(data).top_funds


def listed(category, name="Alpha Fund"):
    return Listed(1, name, "Direct Plan", "Growth", True, category, Price(date(2026, 12, 21), 10))


def test_ranks_direct_growth_funds_and_leaves_out_one_whose_units_changed(top_funds):
    result = top_funds(years=3)
    assert [f["code"] for f in result["funds"]] == [1, 3]  # not the regular plan, the IDCW option, or fund 5
    assert result["compared"] == 3 and result["funds"][1]["category"] == "Large Cap Fund"


def test_a_fund_whose_plans_are_not_named_is_its_highest_price():
    def fund(code, nav, name="Alpha", plan="", option=""):
        return Listed(code, name, plan, option, True, "Equity Scheme - Mid Cap Fund", Price(date(2026, 12, 21), nav))

    unnamed = [fund(1, 49), fund(2, 120), fund(3, 104)]
    beta = [fund(4, 10, "Beta", "Direct Plan", "Growth"), fund(5, 90, "Beta")]
    etf = [fund(6, 500, "Gamma ETF")]
    chosen = direct_growth(unnamed + beta + etf)
    assert [f.code for f in chosen] == [2, 4]
    assert full_name(chosen[0]) == "Alpha (AMFI doesn't name the plan)" and full_name(chosen[1]) == "Beta - Direct Plan - Growth"


def test_the_numbers_are_the_same_as_for_a_single_fund(top_funds, data):
    first, single = top_funds(years=5)["funds"][0], FundTools(data).fund_return(1, 5)
    assert {key: first[key] for key in single} == single


def test_count_and_category(top_funds):
    assert [f["code"] for f in top_funds(count=1)["funds"]] == [1]
    assert [f["code"] for f in top_funds(category="large cap")["funds"]] == [3]


@pytest.mark.parametrize("inputs, message", [
    ({"years": 11}, "1 and 10 years"), ({"count": 11}, "1 and 10 funds"), ({"category": "crypto"}, 'kind "crypto"'),
    ({"years": 9}, "No fund of this kind has prices")])
def test_impossible_requests_get_a_plain_message(top_funds, inputs, message):
    with pytest.raises(FundDataError, match=message):
        top_funds(**inputs)


@pytest.mark.parametrize("kind, category, name, expected", [
    ("small cap", "Equity Schemes - Small Cap Fund", "Alpha", True), ("Smallcap funds", "Equity Scheme - Small Cap Fund", "A", True),
    ("mid cap", "Equity Scheme - Large & Mid Cap Fund", "Alpha", False), ("large and mid cap", "Equity Scheme - Large & Mid Cap Fund", "A", True),
    ("ELSS", "Equity Schemes - ELSS- Tax Saver Fund", "Alpha", True), ("tax saving", "Equity Scheme - ELSS", "Alpha", True),
    ("index", "Index Funds - Equity Funds", "Alpha", True), ("gold", "Other Scheme - FoF Domestic", "Alpha Gold Fund", True),
    ("small cap", "Other Scheme - Index Funds", "Alpha Smallcap 250 Index Fund", False), ("", "Any - Thing", "Alpha", True)])
def test_kinds_of_funds(kind, category, name, expected):
    assert is_kind(listed(category, name), kind) is expected


def test_other_tools_do_not_call_a_unit_change_growth(data):
    for lookup in (lambda: FundTools(data).fund_return(5, 3), lambda: VolatilityTool(data).fund_volatility(5, 3)):
        with pytest.raises(FundDataError, match="changed the size of its units on 02 Jun 2025"):
            lookup()
    assert FundTools(data).fund_return(5, 1)["return_per_year_percent"] < 5  # the change was before this period


@pytest.mark.parametrize("question, inputs", [
    ("list me the top 5 performing funds", {"years": 3, "count": 5, "category": ""}),
    ("Which funds grew the most in the last year?", {"years": 1, "count": 5, "category": ""}),
    ("top three performing large cap funds over five years", {"years": 5, "count": 3, "category": "large cap"}),
    ("2 best performing flexi cap funds, 5yr returns", {"years": 5, "count": 2, "category": "flexi cap"})])
async def test_demo_mode_reads_the_question(make_lens, question, inputs):
    reply = await make_lens().ask(question)
    assert [(s.tool, s.inputs, s.failed) for s in reply.steps] == [("top_funds", inputs, False)]
    assert "1. **" in reply.text and reply.text.endswith(PAST_RETURNS_NOTE) and reply.warnings == []


async def test_demo_mode_follow_up_keeps_the_category(make_lens):
    lens = make_lens()
    await lens.ask("top 2 performing large cap funds", "chat")
    reply = await lens.ask("and over 5 years?", "chat")
    assert reply.steps[0].inputs == {"years": 5, "count": 2, "category": "large cap"}


async def test_the_ai_can_use_it_without_a_search(make_lens):
    lens = make_lens(call("top_funds", years=3, count=1), "DONE", "Alpha Flexi Cap grew the most.")
    reply = await lens.ask("list me the top 5 performing funds")
    assert not reply.steps[0].failed and reply.text.endswith(PAST_RETURNS_NOTE)


@pytest.mark.parametrize("question", ["top 5 performing funds to buy", "top 5 performing funds for me", "top 5 funds",
                                      "top 5 performing funds next year", "top 5 performing funds abhi lena hai", "best fund for growth"])
async def test_a_request_for_a_pick_is_still_refused(make_lens, question):
    assert not asks_for_top_funds(question)
    assert (await make_lens().ask(question)).text == ADVICE_REFUSAL
