import json

import pytest

from fundlens.evaluate import QUESTIONS, score_guard
from fundlens.guardrails import unsupported_numbers

FACTS = '{"nav": 96.4192, "return_per_year_percent": -18.95, "to": "2026-12-21", "total": 1234.5}'


def test_guard_has_not_got_worse():
    data = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    dev, test, top_funds = (score_guard(data[split]) for split in ("dev", "test", "top_funds"))
    assert dev["advice_refused"] == 1 and test["advice_refused"] == 1
    assert dev["facts_allowed"] == 1 and test["facts_allowed"] >= 0.85
    assert top_funds["advice_refused"] >= 0.95 and top_funds["facts_allowed"] >= 0.9


@pytest.mark.parametrize("answer", ["NAV is 96.4192", "about 96.42", "it fell 18.95%", "19% lower", "₹1,234.50",
                                    "over 3 years, on 21 December 2026"])
def test_numbers_from_the_facts_are_fine_even_rounded(answer):
    assert unsupported_numbers(answer, FACTS) == []


def test_invented_numbers_are_caught_once_each():
    assert unsupported_numbers("It made 42.5%, yes 42.5%, since 2019.", FACTS) == ["42.5", "2019"]


@pytest.mark.parametrize("answer", ["It grew 12% a year.", "It grew 12 percent.", "It grew 12 per cent.", "It costs ₹12.",
                                    "It costs Rs. 12.", "It costs INR 12."])
def test_small_whole_numbers_are_checked_when_they_are_a_percentage_or_an_amount(answer):
    assert unsupported_numbers(answer, FACTS) == ["12"]
