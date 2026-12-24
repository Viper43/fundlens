"""Writing a report, checking it, and trying once more."""
import pytest
from conftest import call

from fundlens.advanced.report_writer import REPORT_PROMPT, SECTIONS, find_problems, write_report
from fundlens.agent import Step
from fundlens.guardrails import PAST_RETURNS_NOTE

FACTS = '{"fund": "Alpha", "return_per_year_percent": 12.96, "total_return_percent": 83.96}'
GOOD = "## Summary\nAlpha grew.\n## The numbers\n| Alpha | 12.96% |\n## What this does not tell you\nThe future."


def fake_llm(*replies):
    replies, seen = list(replies), []

    async def ask(system, user):
        seen.append((system, user))
        return replies.pop(0)

    ask.seen = seen
    return ask


def test_a_good_report_has_no_problems():
    assert find_problems(GOOD, FACTS) == []


def test_each_missing_heading_is_named():
    problems = find_problems("## Summary\nAlpha grew 12.96%.", FACTS)
    assert len(problems) == 2
    assert SECTIONS[1] in problems[0] and SECTIONS[2] in problems[1]


def test_headings_in_the_wrong_order():
    first, rest = GOOD.split("## The numbers")
    assert len(find_problems("## The numbers" + rest + "\n" + first, FACTS)) == 1


def test_an_invented_number_is_named():
    [problem] = find_problems(GOOD.replace("12.96", "45.5"), FACTS)
    assert "45.5" in problem


async def test_a_good_first_try_is_not_repeated():
    llm = fake_llm(GOOD)
    report = await write_report("How is Alpha?", FACTS, llm)
    assert (report.markdown, report.problems, report.attempts) == (GOOD, [], 1)
    system, user = llm.seen[0]
    assert system == REPORT_PROMPT and FACTS in user and "How is Alpha?" in user


async def test_a_bad_first_try_is_sent_back_with_its_problems():
    llm = fake_llm(GOOD.replace("12.96", "45.5"), GOOD)
    report = await write_report("How is Alpha?", FACTS, llm)
    assert report.problems == [] and report.attempts == 2
    assert "45.5" in llm.seen[1][1]


async def test_a_bad_second_try_is_returned_but_not_hidden():
    bad = GOOD.replace("12.96", "45.5")
    report = await write_report("How is Alpha?", FACTS, fake_llm(bad, bad))
    assert report.attempts == 2 and len(report.problems) == 1


async def test_the_app_can_turn_a_reply_into_a_report(make_lens):
    lens = make_lens(call("fund_return", code=1, years=3), "DONE", "It grew.", GOOD.replace("12.96%", "steadily"))
    reply = await lens.ask("How much did Alpha grow in 3 years?")
    report = await lens.report("How much did Alpha grow in 3 years?", reply.steps)
    assert report.text.startswith("## Summary") and report.text.endswith(PAST_RETURNS_NOTE) and report.warnings == []
    assert "Alpha Flexi Cap Fund" in lens.fake_model.seen[-1][-1].content


async def test_the_app_shows_what_is_still_wrong_with_a_report(make_lens):
    bad = GOOD.replace("12.96", "45.5")
    report = await make_lens(bad, bad).report("How is Alpha?", [Step("fund_return", {}, FACTS, False)])
    assert report.warnings == ["The number 45.5 is not in the facts."]


@pytest.mark.parametrize("steps", [[], [Step("fund_return", {}, FACTS, True)], [Step("search_funds", {}, "[1]", False)]])
async def test_a_report_needs_a_fact(make_lens, steps):
    lens = make_lens(GOOD)
    with pytest.raises(ValueError, match="at least one fact"):
        await lens.report("?", steps)
    assert lens.fake_model.seen == []


async def test_a_report_needs_a_model(make_lens):
    with pytest.raises(ValueError, match="AI model"):
        await make_lens().report("?", [Step("fund_return", {}, FACTS, False)])
