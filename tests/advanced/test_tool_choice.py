"""Scoring the agent's steps."""
import httpx
import pytest
from groq import BadRequestError, RateLimitError

from fundlens.advanced.tool_choice import CaseResult, run_all, score_case, summarise, table_row
from fundlens.agent import Reply, Step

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


class FakeLens:
    """Gives back a list of outcomes: the steps for one question, or an error to raise."""
    mode = "fake"

    def __init__(self, *outcomes):
        self.outcomes = list(outcomes)

    async def ask(self, question, conversation):
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return Reply("", "ai", outcome)


def groq_error(kind, status):
    return kind("no", response=httpx.Response(status, request=httpx.Request("POST", "https://test")), body=None)


async def test_a_run_explains_each_failure():
    refusal = {"question": "Should I buy?", "tool": None, "inputs": {}}
    lens = FakeLens([step("fund_return", code=1, years=3)], [step("fund_return", code=1, years=5)],
                    groq_error(BadRequestError, 400), groq_error(BadRequestError, 400))
    cases = [{**CASE, "question": q} for q in "abc"] + [refusal]
    results, notes = await run_all(lens, cases)
    assert [r.passed for r in results] == [True, False, False, False]
    assert '"years": 3}, got' in notes[0] and '"years": 5}' in notes[0]
    assert "invalid tool call" in notes[1] and "Expected a refusal" in notes[2]


async def test_a_run_that_hit_the_limit_continues_later():
    cases, saved = [{**CASE, "question": q} for q in "abc"], {}
    wrong, right = [step("latest_nav", code=1)], [step("fund_return", code=1, years=3)]
    first, _ = await run_all(FakeLens(wrong, groq_error(RateLimitError, 429)), cases, saved)
    assert len(first) == 1 and "Not measured yet" in table_row("AI", first, total=3)
    second, notes = await run_all(FakeLens(right, right), cases, saved)  # asks only the two that are left
    assert [r.passed for r in second] == [False, True, True] and "`latest_nav`" in notes[0]
    assert "2 of 3 (67%)" in table_row("AI", second, total=3)
