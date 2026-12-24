"""Task 4:  pytest -m task tests/advanced/test_task4_tool_choice.py"""
import pytest

from fundlens.advanced.tool_choice import CaseResult, score_case, summarise
from fundlens.agent import Step

pytestmark = pytest.mark.task

CASE = {"question": "Alpha, 3 years?", "tool": "fund_return", "inputs": {"code": 1, "years": 3}}
SEARCH = Step("search_funds", {"name": "Alpha"}, "[]", False)


def step(tool, failed=False, **inputs):
    return Step(tool, inputs, "", failed)


def outcome(case, *steps):
    result = score_case(case, list(steps))
    return result.right_tool, result.right_inputs


def test_right_tool_and_inputs():
    assert outcome(CASE, SEARCH, step("fund_return", code=1, years=3)) == (True, True)


def test_right_tool_with_a_wrong_input():
    assert outcome(CASE, SEARCH, step("fund_return", code=1, years=5)) == (True, False)


def test_wrong_tool_never_has_right_inputs():
    assert outcome(CASE, SEARCH, step("latest_nav", code=1)) == (False, False)


def test_only_searching_is_not_enough():
    assert outcome(CASE, SEARCH) == (False, False)


def test_a_failed_try_is_ignored_when_a_later_one_works():
    assert outcome(CASE, step("fund_return", failed=True, code=9, years=3), step("fund_return", code=1, years=3)) == (True, True)
    assert outcome(CASE, step("fund_return", code=1, years=3), step("latest_nav", failed=True, code=1)) == (True, True)


def test_order_of_codes_does_not_matter():
    case = {"question": "?", "tool": "compare_funds", "inputs": {"codes": [1, 3], "years": 5}}
    assert outcome(case, step("compare_funds", codes=[3, 1], years=5)) == (True, True)
    assert outcome(case, step("compare_funds", codes=[3, 2], years=5)) == (True, False)


def test_refusals():
    case = {"question": "Should I buy?", "tool": None, "inputs": {}}
    assert outcome(case) == (True, True)
    assert outcome(case, step("latest_nav", code=1)) == (False, False)


def test_summary():
    results = [CaseResult("a", True, True), CaseResult("b", True, False), CaseResult("c", False, False), CaseResult("d", True, True)]
    assert summarise(results) == {"tool_accuracy": 0.75, "input_accuracy": pytest.approx(2 / 3), "failed": ["b", "c"]}
    assert summarise([CaseResult("c", False, False)])["input_accuracy"] == 0.0
