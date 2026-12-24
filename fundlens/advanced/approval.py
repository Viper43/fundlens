"""Human approval: the agent stops and asks before it uses a tool.

LangGraph's `interrupt` pauses the graph and saves it. The app shows the user what the agent
wants to do. `Command(resume=True or False)` continues from the same place.

Switch it on with ASK_BEFORE_TOOLS=true in .env.
"""
from typing import Literal

from langchain_core.messages import ToolMessage
from langgraph.types import Command, interrupt


DECLINED = "Declined: the user said no."


def ask_first(state: dict) -> Command[Literal["tools", "explainer"]]:
    """Pause, then go to "tools" if the user approves, or to "explainer" if not.

    After the pause this function runs again from its first line, so nothing above `interrupt` may have an effect.
    """
    calls = state["messages"][-1].tool_calls
    approved = interrupt([{"tool": call["name"], "inputs": call["args"]} for call in calls])
    if approved is True:  # anything else counts as no
        return Command(goto="tools")
    # An LLM rejects a conversation in which a tool call has no reply, so every call gets one.
    declined = [ToolMessage(DECLINED, tool_call_id=call["id"], name=call["name"], status="error")
                for call in calls]
    return Command(goto="explainer", update={"messages": declined})
