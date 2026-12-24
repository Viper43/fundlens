"""The workflow, as a LangGraph graph:

    guard -> researcher <-> tools
                 |
             explainer -> check -> done

The researcher only collects facts. The explainer only writes, and cannot call tools.
"""
import os
import sys
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import Annotated, TypedDict

from langchain_core.messages import AIMessage, AnyMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_mcp_adapters.tools import load_mcp_tools
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode
from langgraph.types import Command
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from .advanced.approval import ask_first
from .advanced.report_writer import write_report
from .brains import Brain, LLMBrain, OfflineBrain, text_of
from .config import ROOT, Settings
from .guardrails import ADVICE_REFUSAL, PAST_RETURNS_NOTE, is_advice_request, unsupported_numbers


# Groq's own message names the account, so show this one instead.
LIMIT_REACHED = "The free limit of the AI service was reached. Wait a few minutes, then try again."


class State(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]  # the whole conversation: this is the memory
    warnings: list[str]


@dataclass(frozen=True)
class Step:
    tool: str
    inputs: dict
    result: str
    failed: bool


@dataclass(frozen=True)
class Reply:
    text: str
    mode: str
    steps: list[Step] = field(default_factory=list)       # what the agent did, in order
    warnings: list[str] = field(default_factory=list)
    waiting_for: list[dict] = field(default_factory=list)  # tool calls that need the user's OK
    conversation: str = ""


class NothingToApprove(ValueError):
    """The user said yes or no, but no tool call was waiting for an answer."""


def lookups(steps: list[Step]) -> list[Step]:
    """The steps that found a fact: they worked, and were more than a search for a fund's code."""
    return [step for step in steps if step.tool != "search_funds" and not step.failed]


def this_turn(messages: list[AnyMessage]) -> list[AnyMessage]:
    start = max(i for i, m in enumerate(messages) if isinstance(m, HumanMessage))
    return messages[start:]


def facts_in(messages: list[AnyMessage]) -> list[ToolMessage]:
    return [m for m in messages if isinstance(m, ToolMessage)]


def build_graph(brain: Brain, tools: list, settings: Settings, memory):
    def guard(state: State) -> Command:
        if is_advice_request(state["messages"][-1].content):
            return Command(goto=END, update={"messages": [AIMessage(ADVICE_REFUSAL)], "warnings": []})
        return Command(goto="researcher", update={"warnings": []})

    async def researcher(state: State) -> dict:
        used = sum(len(getattr(m, "tool_calls", [])) for m in this_turn(state["messages"]))
        if used >= settings.max_tool_calls:
            return {"messages": [AIMessage("DONE")], "warnings": ["Stopped early: too many tool calls."]}
        return {"messages": [await brain.next_step(state["messages"])]}

    def after_researcher(state: State) -> str:
        if not state["messages"][-1].tool_calls:
            return "explainer"
        return "approval" if settings.ask_before_tools else "tools"

    async def explainer(state: State) -> dict:
        turn = this_turn(state["messages"])
        # A follow-up can be about earlier facts, but an earlier error or "no" says nothing about this question.
        facts = facts_in(turn) or [m for m in facts_in(state["messages"]) if m.status != "error"]
        return {"messages": [AIMessage(await brain.explain(turn[0].content, facts))]}

    def check(state: State) -> dict:
        answer = state["messages"][-1]
        facts = "\n".join(text_of(m) for m in facts_in(state["messages"])) + this_turn(state["messages"])[0].content
        wrong = unsupported_numbers(text_of(answer), facts)
        warnings = [f"{number} is not in the fund data. Do not rely on it." for number in wrong]
        grew = any(m.name in ("fund_return", "compare_funds", "fund_volatility", "top_funds") for m in facts_in(this_turn(state["messages"])))
        text = text_of(answer) + (f"\n\n{PAST_RETURNS_NOTE}" if grew else "")
        return {"messages": [AIMessage(text, id=answer.id)], "warnings": state["warnings"] + warnings}

    graph = StateGraph(State)
    graph.add_node("guard", guard, destinations=("researcher", END))
    graph.add_node("researcher", researcher)
    graph.add_node("tools", ToolNode(tools))
    graph.add_node("approval", ask_first, destinations=("tools", "explainer"))
    graph.add_node("explainer", explainer)
    graph.add_node("check", check)
    graph.add_edge(START, "guard")
    graph.add_conditional_edges("researcher", after_researcher, ["tools", "approval", "explainer"])
    graph.add_edge("tools", "researcher")
    graph.add_edge("explainer", "check")
    graph.add_edge("check", END)
    return graph.compile(checkpointer=memory)


@asynccontextmanager
async def local_mcp_session():
    """Starts mcp_server.py as a separate program and connects to it.

    The server doesn't need the Groq key, so it doesn't get it: `env` replaces our own variables, and the server is
    told not to read .env.
    """
    env = {"PYTHON_DOTENV_DISABLED": "1"}
    if "FUND_DATA_URL" in os.environ:
        env["FUND_DATA_URL"] = os.environ["FUND_DATA_URL"]
    server = StdioServerParameters(command=sys.executable, args=["-m", "fundlens.mcp_server"], cwd=str(ROOT), env=env)
    async with stdio_client(server) as (read, write), ClientSession(read, write) as session:
        await session.initialize()
        yield session


def _real_error(error: BaseException) -> BaseException:
    """The MCP connection wraps every error in a group. Take out the one inside, so that callers can catch it."""
    while isinstance(error, BaseExceptionGroup) and len(error.exceptions) == 1:
        error = error.exceptions[0]
    return error


def _skipped(messages: list[AnyMessage]) -> list[ToolMessage]:
    """The user can ask something new while tool calls still wait for an OK. An LLM rejects a conversation in which
    a tool call has no reply, so give each of them one."""
    return [ToolMessage("Skipped: the user asked something else.", tool_call_id=call["id"], name=call["name"], status="error")
            for message in messages[-1:] for call in getattr(message, "tool_calls", [])]


class FundLens:
    def __init__(self, settings: Settings | None = None, model=None, open_session=local_mcp_session):
        self.settings = settings or Settings()
        self._open_session = open_session
        self._memory = InMemorySaver()
        self._given_model = model

    @property
    def mode(self) -> str:
        return "ai" if self._given_model or self.settings.has_llm else "offline"

    def _model(self):
        """The web page runs each question in a new event loop, and a Groq connection can't move to another loop.
        So every run gets its own client."""
        if self._given_model:
            return self._given_model
        from langchain_groq import ChatGroq

        return ChatGroq(model=self.settings.groq_model, api_key=self.settings.groq_api_key, temperature=0)

    async def ask(self, question: str, conversation: str = "default") -> Reply:
        question = question.strip()
        if not question:
            raise ValueError("Please type a question.")
        return await self._run(HumanMessage(question), conversation)

    async def answer_approval(self, approved: bool, conversation: str = "default") -> Reply:
        """Continue after the user said yes or no to the tool calls in `Reply.waiting_for`.

        Raises NothingToApprove if no tool call is waiting in this conversation.
        """
        return await self._run(Command(resume=approved), conversation)

    async def report(self, question: str, steps: list[Step]) -> Reply:
        """Turn the facts from an earlier reply into a one-page report. Needs an AI model."""
        facts = "\n".join(f"{step.tool}: {step.result}" for step in lookups(steps))
        if self.mode != "ai" or not facts:
            raise ValueError("A report needs an AI model and at least one fact.")
        model = self._model()

        async def ask_llm(system: str, user: str) -> str:
            return text_of(await model.ainvoke([SystemMessage(system), HumanMessage(user)])).strip()

        report = await write_report(question, facts, ask_llm)
        return Reply(f"{report.markdown}\n\n{PAST_RETURNS_NOTE}", self.mode, warnings=report.problems)

    async def _run(self, next_input: HumanMessage | Command, conversation: str) -> Reply:
        config = {"configurable": {"thread_id": conversation}}
        try:
            async with self._open_session() as session:
                tools = await load_mcp_tools(session)
                brain = LLMBrain(self._model(), tools) if self.mode == "ai" else OfflineBrain()
                graph = build_graph(brain, tools, self.settings, self._memory)
                before = await graph.aget_state(config)
                if isinstance(next_input, HumanMessage):
                    next_input = {"messages": [*_skipped(before.values.get("messages", [])), next_input]}
                elif not before.interrupts:
                    raise NothingToApprove("Nothing is waiting for your OK in this conversation.")
                state = await graph.ainvoke(next_input, config)
        except BaseExceptionGroup as group:
            raise _real_error(group) from None
        turn = this_turn(state["messages"])
        results = {m.tool_call_id: m for m in facts_in(turn)}
        steps = [Step(call["name"], call["args"], text_of(results[call["id"]]), results[call["id"]].status == "error")
                 for m in turn for call in getattr(m, "tool_calls", []) if call["id"] in results]
        if state.get("__interrupt__"):
            return Reply("I need your OK before I use these tools.", self.mode, steps,
                         waiting_for=state["__interrupt__"][0].value, conversation=conversation)
        return Reply(text_of(turn[-1]), self.mode, steps, state["warnings"], conversation=conversation)
