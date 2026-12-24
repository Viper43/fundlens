"""Task 2:  pytest -m task tests/advanced/test_task2_approval.py"""
import pytest
from conftest import call

pytestmark = pytest.mark.task

ASK = "NAV of Alpha?"


async def test_stops_and_shows_what_it_wants_to_do(make_lens):
    reply = await make_lens(call("latest_nav", code=1), ask_before_tools=True).ask(ASK)
    assert reply.waiting_for == [{"tool": "latest_nav", "inputs": {"code": 1}}]
    assert reply.steps == []


async def test_yes_runs_the_tool_and_finishes(make_lens):
    lens = make_lens(call("latest_nav", code=1), "DONE", "Here is the NAV.", ask_before_tools=True)
    await lens.ask(ASK)
    reply = await lens.answer_approval(True)
    assert reply.text == "Here is the NAV." and reply.waiting_for == []
    assert [(s.tool, s.failed) for s in reply.steps] == [("latest_nav", False)]


async def test_no_skips_the_tool_but_still_answers(make_lens):
    lens = make_lens(call("latest_nav", code=1), "I did not look it up.", ask_before_tools=True)
    await lens.ask(ASK)
    reply = await lens.answer_approval(False)
    assert reply.text == "I did not look it up."
    assert reply.steps[0].failed and reply.steps[0].result == "Declined: the user said no."


async def test_every_round_of_tools_needs_its_own_yes(make_lens):
    lens = make_lens(call("search_funds", name="alpha"), call("latest_nav", code=1), "DONE", "Done.", ask_before_tools=True)
    await lens.ask(ASK)
    second = await lens.answer_approval(True)
    assert second.waiting_for == [{"tool": "latest_nav", "inputs": {"code": 1}}]
    assert (await lens.answer_approval(True)).text == "Done."


async def test_refused_advice_never_asks_for_approval(make_lens):
    assert (await make_lens("unused", ask_before_tools=True).ask("Should I buy Alpha?")).waiting_for == []
