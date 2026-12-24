"""Asking the user before a tool runs."""
import pytest
from conftest import call
from langchain_core.messages import ToolMessage

from fundlens.agent import NothingToApprove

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


async def test_no_also_works_in_demo_mode(make_lens):
    lens = make_lens(ask_before_tools=True)
    assert (await lens.ask("NAV of Alpha Flexi Cap")).waiting_for == [{"tool": "search_funds", "inputs": {"name": "Alpha Flexi Cap"}}]
    assert "You said no" in (await lens.answer_approval(False)).text
    assert (await lens.ask("NAV of Beta Large Cap")).waiting_for != []  # the conversation still works


async def test_an_earlier_no_is_not_repeated_in_later_answers(make_lens):
    lens = make_lens(ask_before_tools=True)
    await lens.ask("NAV of Alpha Flexi Cap")
    await lens.answer_approval(False)
    assert "You said no" not in (await lens.ask("and over 2 years?")).text


@pytest.mark.parametrize("answer", ["no", "yes", 1])
async def test_only_true_counts_as_yes(make_lens, answer):
    lens = make_lens(call("latest_nav", code=1), "I did not look it up.", ask_before_tools=True)
    await lens.ask(ASK)
    assert (await lens.answer_approval(answer)).steps[0].failed


async def test_a_new_question_instead_of_an_answer_skips_the_waiting_tools(make_lens):
    lens = make_lens(call("latest_nav", code=1), "DONE", "Something else.", ask_before_tools=True)
    await lens.ask(ASK)
    reply = await lens.ask("What is a NAV?")
    assert reply.text == "Something else." and reply.steps == []
    sent = lens.fake_model.seen[1]
    asked = [c["id"] for m in sent for c in getattr(m, "tool_calls", [])]
    assert asked == [m.tool_call_id for m in sent if isinstance(m, ToolMessage)] != []  # an LLM insists on this
    with pytest.raises(NothingToApprove):
        await lens.answer_approval(True)


async def test_an_answer_when_nothing_is_waiting(make_lens):
    with pytest.raises(NothingToApprove):
        await make_lens(ask_before_tools=True).answer_approval(True)
