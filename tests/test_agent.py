import pytest
from conftest import call, groq_error
from groq import RateLimitError
from langchain_core.messages import ToolMessage

import fundlens.agent
from fundlens.guardrails import ADVICE_REFUSAL, PAST_RETURNS_NOTE

ASK = "How much did Alpha Flexi Cap grow in 3 years?"


async def test_offline_agent_searches_then_calculates(make_lens):
    reply = await make_lens().ask(ASK)
    assert [s.tool for s in reply.steps] == ["search_funds", "fund_return"]
    assert reply.steps[1].inputs == {"code": 1, "years": 3}
    assert reply.mode == "offline" and "Alpha Flexi Cap Fund - Direct Plan - Growth" in reply.text
    assert reply.text.endswith(PAST_RETURNS_NOTE) and reply.warnings == []


async def test_offline_compare_and_follow_up_use_memory(make_lens):
    lens = make_lens()
    await lens.ask("Compare Alpha Flexi Cap and Beta Large Cap over 5 years", "chat")
    reply = await lens.ask("and over 2 years?", "chat")
    assert [(s.tool, s.inputs) for s in reply.steps] == [("compare_funds", {"names": ["Alpha Flexi Cap", "Beta Large Cap"], "years": 2})]
    assert "Alpha" in reply.text and "over 2 years" in reply.text


async def test_conversations_do_not_share_memory(make_lens):
    lens = make_lens()
    await lens.ask("NAV of Alpha Flexi Cap", "first")
    assert (await lens.ask("and over 2 years?", "second")).steps == []


async def test_advice_is_refused_before_the_model_or_tools_run(make_lens):
    lens = make_lens("should never be used")
    reply = await lens.ask("Should I buy Alpha Flexi Cap?")
    assert reply.text == ADVICE_REFUSAL and reply.steps == [] and lens.fake_model.seen == []


async def test_model_picks_tools_and_a_second_agent_writes(make_lens):
    lens = make_lens(call("latest_nav", code=1), "DONE", "The answer from the explainer.")
    reply = await lens.ask("NAV of Alpha?")
    assert reply.mode == "ai" and reply.text == "The answer from the explainer."
    assert set(lens.fake_model.tool_names) == {"search_funds", "latest_nav", "fund_return", "compare_funds", "fund_volatility", "top_funds"}
    explainer_saw = lens.fake_model.seen[-1][-1].content
    assert "Alpha Flexi Cap Fund" in explainer_saw and "<question>NAV of Alpha?</question>" in explainer_saw


async def test_a_tool_error_goes_back_to_the_model(make_lens):
    lens = make_lens(call("latest_nav", code=999), "DONE", "I could not find it.")
    reply = await lens.ask("NAV of fund 999?")
    assert reply.steps[0].failed and "no fund with code 999" in reply.steps[0].result
    assert any(isinstance(m, ToolMessage) and m.status == "error" for m in lens.fake_model.seen[1])


async def test_an_invented_number_gets_a_warning(make_lens):
    reply = await make_lens(call("fund_return", code=1, years=3), "DONE", "It grew 77.7% a year.").ask(ASK)
    assert reply.warnings == ["77.7 is not in the fund data. Do not rely on it."]


async def test_an_agent_that_never_stops_is_stopped(make_lens):
    calls = [call("latest_nav", code=1) for _ in range(3)]
    reply = await make_lens(*calls, "Here is the price.", max_tool_calls=3).ask("NAV of Alpha?")
    assert len(reply.steps) == 3 and reply.warnings == ["Stopped early: too many tool calls."]


async def test_empty_question(make_lens):
    with pytest.raises(ValueError):
        await make_lens().ask("  ")


async def test_a_groq_error_reaches_the_caller_unwrapped(make_lens):
    lens = make_lens(groq_error(RateLimitError, 429), "DONE", "Nothing found.")
    with pytest.raises(RateLimitError):
        await lens.ask("NAV of Alpha?")
    assert (await lens.ask("NAV of Alpha?")).text == "Nothing found."  # the conversation still works


async def test_the_mcp_server_does_not_get_the_groq_key(monkeypatch):
    started = []

    def fake_client(server):
        started.append(server)
        raise ConnectionError

    monkeypatch.setenv("GROQ_API_KEY", "a-test-value")
    monkeypatch.setenv("FUND_DATA_URL", "https://test")
    monkeypatch.setattr(fundlens.agent, "stdio_client", fake_client)
    with pytest.raises(ConnectionError):
        async with fundlens.agent.local_mcp_session():
            pass
    assert started[0].env == {"PYTHON_DOTENV_DISABLED": "1", "FUND_DATA_URL": "https://test"}
