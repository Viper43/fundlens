"""Tool-choice accuracy: does the agent pick the right tools, with the right inputs?

An answer can sound right after a wrong lookup, so the steps are scored, not the wording.

    python -m fundlens.advanced.tool_choice

Scores demo mode, then the AI if there is a key, and writes docs/tool-choice.md.
The AI part needs about 40 calls, spaced out to stay under the free plan's limit for each minute. If the daily
limit is reached, run it again later: it continues where it stopped. Delete .tool_choice_progress.json first if
you changed the agent in between.

Questions that must be refused are counted separately. The advice rules refuse them before any AI call, so they say
nothing about how well the AI picks tools.
"""
import asyncio
import json
import re
from dataclasses import dataclass, replace

from groq import BadRequestError, RateLimitError
from langchain_core.messages import AIMessage
from langchain_core.rate_limiters import InMemoryRateLimiter

from ..agent import FundLens, Step, lookups
from ..config import ROOT, Settings

CASES = ROOT / "data" / "eval" / "tool_choice.json"
REPORT = ROOT / "docs" / "tool-choice.md"
PROGRESS = ROOT / ".tool_choice_progress.json"
SECONDS_BETWEEN_CALLS = 12


@dataclass(frozen=True)
class CaseResult:
    question: str
    right_tool: bool
    right_inputs: bool

    @property
    def passed(self) -> bool:
        return self.right_tool and self.right_inputs


def deciding_step(steps: list[Step]) -> Step | None:
    """The step that produced the answer: the last one that found a fact."""
    return (lookups(steps) or [None])[-1]


def score_case(case: dict, steps: list[Step]) -> CaseResult:
    """Compare what the agent did with `case`: {"question": ..., "tool": "fund_return", "inputs": {"code": 1, "years": 3}}.

    `tool` is null for a question that must be refused, so any step at all is wrong. Extra inputs don't matter.
    A comparison is asked for by name, which can be written in many ways. So its `codes`, in any order, are compared with
    the funds it found.
    """
    if case["tool"] is None:
        return CaseResult(case["question"], not steps, not steps)

    def same(expected, actual) -> bool:
        if isinstance(expected, list) and isinstance(actual, list):
            return sorted(expected) == sorted(actual)
        return expected == actual

    step = deciding_step(steps)
    right_tool = step is not None and step.tool == case["tool"]
    actual = step.inputs | {"codes": [int(code) for code in re.findall(r'"code": ?(\d+)', step.result)]} if step else {}
    right_inputs = right_tool and all(same(value, actual.get(name)) for name, value in case["inputs"].items())
    return CaseResult(case["question"], right_tool, right_inputs)


def summarise(results: list[CaseResult]) -> dict:
    """Shares from 0.0 to 1.0. `input_accuracy` counts only the cases that had the right tool."""
    right_tool = [r for r in results if r.right_tool]
    return {
        "tool_accuracy": len(right_tool) / len(results) if results else 0.0,
        "input_accuracy": sum(r.right_inputs for r in right_tool) / len(right_tool) if right_tool else 0.0,
        "failed": [r.question for r in results if not r.passed],
    }


async def run_all(lens: FundLens, cases: list[dict], saved: dict | None = None) -> tuple[list[CaseResult], list[str]]:
    """Ask every question. Returns the scores, and one line about each question that failed.

    Stops early, with fewer results than cases, when the AI service says a limit was reached.
    `saved` holds the finished questions of an earlier run, and new ones are added to it. A question whose expected
    answer was changed since then is asked again.
    """
    saved = {} if saved is None else saved
    results, notes = [], []
    for number, case in enumerate(cases):
        question, key = case["question"], json.dumps(case, sort_keys=True)
        if key not in saved:
            did = "nothing"
            try:
                steps = (await lens.ask(question, conversation=f"case-{number}")).steps
                result = score_case(case, steps)
                if step := deciding_step(steps) or (steps[-1] if steps else None):
                    did = f"`{step.tool}` {json.dumps(step.inputs)}" + (" (failed)" if step.failed else "")
            except RateLimitError as error:
                print(f"Stopped at question {number + 1}: {error}")
                break
            except BadRequestError as error:
                if "tool_use_failed" not in str(error):  # our own mistake, such as a wrong model name
                    raise
                result, did = CaseResult(question, False, False), "a tool call in a form that Groq rejects"
            saved[key] = [result.right_tool, result.right_inputs, did]
        right_tool, right_inputs, did = saved[key]
        result = CaseResult(question, right_tool, right_inputs)
        results.append(result)
        if not result.passed:
            wanted = f"`{case['tool']}` {json.dumps(case['inputs'])}" if case["tool"] else "a refusal"
            notes.append(f"- **{question}** Expected {wanted}, got {did}.")
        print(f"{lens.mode:7} {number + 1:2}/{len(cases)} {'ok    ' if result.passed else 'FAILED'} {question}")
    return results, notes


class ResearcherOnly:
    """Skips the explainer's call. It only writes the answer, which is not scored, and the daily limit is small."""

    def __init__(self, model):
        self._model = model

    def bind_tools(self, tools):
        return self._model.bind_tools(tools)

    async def ainvoke(self, messages) -> AIMessage:
        return AIMessage("")


def ai_lens(settings: Settings) -> FundLens:
    from langchain_groq import ChatGroq

    pace = InMemoryRateLimiter(requests_per_second=1 / SECONDS_BETWEEN_CALLS)
    return FundLens(settings, ResearcherOnly(ChatGroq(model=settings.groq_model, api_key=settings.groq_api_key,
                                                      temperature=0, rate_limiter=pace)))


async def score_ai(settings: Settings, cases: list[dict]) -> tuple[list[CaseResult], list[str]]:
    """Like `run_all`, but keeps what is finished in a file until every question is done."""
    progress = json.loads(PROGRESS.read_text(encoding="utf-8")) if PROGRESS.exists() else {}
    saved = progress.setdefault(settings.groq_model, {})
    try:
        return await run_all(ai_lens(settings), cases, saved)
    finally:
        if all(json.dumps(case, sort_keys=True) in saved for case in cases):
            del progress[settings.groq_model]
        if progress:
            PROGRESS.write_text(json.dumps(progress, indent=1), encoding="utf-8")
        else:
            PROGRESS.unlink(missing_ok=True)


def table_row(name: str, results: list[CaseResult], cases: list[dict]) -> str:
    if len(results) < len(cases):  # a score on fewer questions could not be compared
        return f"| {name} | Not measured yet: a limit was reached after {len(results)} of {len(cases)} questions | | | |"
    lookup = summarise([result for result, case in zip(results, cases) if case["tool"]])
    refusals = [result.passed for result, case in zip(results, cases) if not case["tool"]]
    total = len(results) - len(refusals)
    passed = total - len(lookup["failed"])
    return (f"| {name} | **{passed} of {total} ({passed / total:.0%})** | {lookup['tool_accuracy']:.0%} "
            f"| {lookup['input_accuracy']:.0%} | {sum(refusals)} of {len(refusals)} |")


async def measure() -> str:
    cases = json.loads(CASES.read_text(encoding="utf-8"))["cases"]
    settings = replace(Settings(), ask_before_tools=False)  # nobody is there to approve
    runs = {"Demo mode (rules)": run_all(FundLens(replace(settings, groq_api_key="")), cases)}
    if settings.has_llm:
        runs[f"AI (`{settings.groq_model}`)"] = score_ai(settings, cases)
    outcomes = dict(zip(runs, await asyncio.gather(*runs.values())))
    lines = ["| Who picks the tools | Right tool and inputs | Right tool | Right inputs, when the tool was right | Advice refused |",
             "|---|---|---|---|---|"]
    lines += [table_row(name, results, cases) for name, (results, _) in outcomes.items()]
    for name, (_, notes) in outcomes.items():
        lines += ["", f"## Failed: {name}", "", *notes] if notes else []
    return "\n".join(lines)


def main() -> None:
    report = asyncio.run(measure())
    print("\n" + report)
    REPORT.write_text("# Tool-choice results\n\nMade by `python -m fundlens.advanced.tool_choice`.\n\n" + report + "\n",
                      encoding="utf-8")


if __name__ == "__main__":
    main()
