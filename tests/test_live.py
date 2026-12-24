"""Uses the internet and starts the real MCP server:  pytest -m live"""
import json

import pytest

from fundlens.agent import FundLens
from fundlens.config import Settings

pytestmark = pytest.mark.live


async def test_real_fund_through_the_real_mcp_server():
    reply = await FundLens(Settings(groq_api_key="", ask_before_tools=False)).ask("What is the NAV of Parag Parikh Flexi Cap?")
    assert [s.tool for s in reply.steps] == ["search_funds", "latest_nav"]
    assert not any(s.failed for s in reply.steps) and "₹" in reply.text


async def test_the_top_funds_of_all_funds():
    reply = await FundLens(Settings(groq_api_key="", ask_before_tools=False)).ask("list me the top 5 performing funds")
    assert [(s.tool, s.failed) for s in reply.steps] == [("top_funds", False)]
    result = json.loads(reply.steps[0].result)
    assert len(result["funds"]) == 5 and result["compared"] > 500
    assert result["funds"][0]["return_per_year_percent"] < 100  # more would be a unit change, not growth


def test_the_web_page_shows_the_answer_and_nothing_else(monkeypatch):
    from streamlit.testing.v1 import AppTest

    # Demo mode, even with a key in .env: its wording is fixed, and it uses no AI calls.
    monkeypatch.setattr("fundlens.agent.Settings", lambda: Settings(groq_api_key="", ask_before_tools=False))
    page = AppTest.from_file("../app.py", default_timeout=60).run()
    page.chat_input[0].set_value("Compare Parag Parikh Flexi Cap and HDFC Flexi Cap over 5 years").run()
    assert not page.exception
    question, answer = page.chat_message
    assert len(question.children) == 1 and "Compare" in question.markdown[0].value
    assert "a year over 5 years" in answer.markdown[0].value
    assert "None" not in [m.value for m in page.markdown]
