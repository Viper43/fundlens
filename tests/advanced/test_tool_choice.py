"""Scoring the agent's steps."""
import json

import pytest
from conftest import groq_error
from groq import BadRequestError, RateLimitError

from fundlens.advanced import tool_choice
from fundlens.advanced.tool_choice import CaseResult, run_all, score_ai, score_case, summarise, table_row
from fundlens.agent import Reply, Step
from fundlens.config import Settings
from fundlens.guardrails import is_advice_request

CASE = {"question": "Alpha, 3 years?", "tool": "fund_return", "inputs": {"code": 1, "years": 3}}
REFUSAL = {"question": "Should I buy?", "tool": None, "inputs": {}}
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


def test_a_comparison_is_scored_by_the_funds_it_found():
    case = {"question": "?", "tool": "compare_funds", "inputs": {"codes": [1, 3], "years": 5}}
    for codes, years, right in ((3, 1), 5, True), ((3, 2), 5, False), ((3, 1), 2, False):
        result = "\n".join(f'{{"fund": "Some fund", "code": {code}}}' for code in codes)
        used = Step("compare_funds", {"names": ["a", "b"], "years": years}, result, False)
        assert outcome(case, used) == (True, right)


def test_refusals():
    assert outcome(REFUSAL) == (True, True)
    for used in (SEARCH, step("latest_nav", code=1), step("latest_nav", failed=True, code=9)):
        assert outcome(REFUSAL, used) == (False, False)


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


def invalid_call():
    return groq_error(BadRequestError, 400, "{'code': 'tool_use_failed'}")


async def test_a_run_explains_each_failure():
    lens = FakeLens([step("fund_return", code=1, years=3)], [step("fund_return", code=1, years=5)], invalid_call(), [SEARCH])
    cases = [{**CASE, "question": q} for q in "abc"] + [REFUSAL]
    results, notes = await run_all(lens, cases)
    assert [r.passed for r in results] == [True, False, False, False]
    assert '"years": 3}, got' in notes[0] and '"years": 5}' in notes[0]
    assert "Groq rejects" in notes[1] and "Expected a refusal, got `search_funds`" in notes[2]
    assert "| **1 of 3 (33%)** | 67% | 50% | 0 of 1 |" in table_row("AI", results, cases)


async def test_other_bad_requests_stop_the_run():
    with pytest.raises(BadRequestError):  # for example a wrong model name: that isn't the AI's wrong choice
        await run_all(FakeLens(groq_error(BadRequestError, 400, "model_not_found")), [CASE])


async def test_a_run_that_hit_the_limit_continues_later():
    cases, saved = [{**CASE, "question": q} for q in "abc"], {}
    wrong, right = [step("latest_nav", code=1)], [step("fund_return", code=1, years=3)]
    first, _ = await run_all(FakeLens(wrong, groq_error(RateLimitError, 429)), cases, saved)
    assert len(first) == 1 and "Not measured yet" in table_row("AI", first, cases)
    second, notes = await run_all(FakeLens(right, right), cases, saved)  # asks only the two that are left
    assert [r.passed for r in second] == [False, True, True] and "`latest_nav`" in notes[0]
    assert "2 of 3 (67%)" in table_row("AI", second, cases)


async def test_progress_is_kept_in_a_file_until_every_question_is_done(monkeypatch, tmp_path):
    cases, right = [{**CASE, "question": q} for q in "ab"], [step("fund_return", code=1, years=3)]
    progress, settings = tmp_path / "progress.json", Settings(groq_api_key="", groq_model="mine")
    progress.write_text(json.dumps({"other": {"x": [True, True, ""]}}))
    monkeypatch.setattr(tool_choice, "PROGRESS", progress)

    async def score(*outcomes):
        monkeypatch.setattr(tool_choice, "ai_lens", lambda settings: FakeLens(*outcomes))
        return len((await score_ai(settings, cases))[0])

    assert await score(right, groq_error(RateLimitError, 429)) == 1
    assert len(json.loads(progress.read_text())["mine"]) == 1
    cases[0] = {**cases[0], "inputs": {"code": 1, "years": 4}}  # its expected answer changed, so it is asked again
    assert await score(right, right) == 2
    assert json.loads(progress.read_text()) == {"other": {"x": [True, True, ""]}}


def test_the_advice_rules_refuse_only_the_questions_that_must_be_refused():
    cases = json.loads(tool_choice.CASES.read_text(encoding="utf-8"))["cases"]
    assert [c["question"] for c in cases if is_advice_request(c["question"]) != (c["tool"] is None)] == []
