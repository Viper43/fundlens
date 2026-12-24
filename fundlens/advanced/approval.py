"""Human approval: the agent stops and asks before it uses a tool.

LangGraph's `interrupt` pauses the graph and saves it. The app shows the user what the agent
wants to do. `Command(resume=True or False)` continues from the same place.

Switch it on with ASK_BEFORE_TOOLS=true in .env.
"""
from typing import Literal

from langgraph.types import Command


def ask_first(state: dict) -> Command[Literal["tools", "explainer"]]:
    """Pause, then go to "tools" if the user approves, or to "explainer" if not.

    - Pause with `interrupt(...)`. Pass it one {"tool": name, "inputs": args} for each call in the last message.
    - Approved (True): `Command(goto="tools")`.
    - Declined (False): go to "explainer", and add one ToolMessage for each call, with the call's id and name,
      status="error" and the content "Declined: the user said no."
      (An LLM rejects a conversation in which a tool call has no reply.)
    """
    raise NotImplementedError("Task 2: see TASKS.md")
