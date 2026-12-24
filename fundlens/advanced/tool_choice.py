"""Tool-choice accuracy: does the agent pick the right tools, with the right inputs?

An answer can sound right after a wrong lookup, so the steps are scored, not the wording.

    python -m fundlens.advanced.tool_choice      (works without a key: it scores the offline rules)
"""
import asyncio
import json
from dataclasses import dataclass

from ..agent import FundLens, Step
from ..config import ROOT

CASES = ROOT / "data" / "eval" / "tool_choice.json"


@dataclass(frozen=True)
class CaseResult:
    question: str
    right_tool: bool
    right_inputs: bool

    @property
    def passed(self) -> bool:
        return self.right_tool and self.right_inputs


def score_case(case: dict, steps: list[Step]) -> CaseResult:
    """Compare what the agent did with what it should have done.

    `case` looks like {"question": ..., "tool": "fund_return", "inputs": {"code": 122639, "years": 3}}.
    - Look at the last step that is not `search_funds` and did not fail: that one produced the answer.
    - Right tool: its name equals case["tool"]. If `tool` is null, no such step may exist (for refusals).
    - Right inputs: every expected input matches. Extra inputs don't matter. The order of `codes` doesn't matter.
      When the tool is wrong, right_inputs is False. When `tool` is null and nothing ran, both are True.
    """
    raise NotImplementedError("Task 4: see TASKS.md")


def summarise(results: list[CaseResult]) -> dict:
    """{"tool_accuracy": 0.0-1.0, "input_accuracy": 0.0-1.0, "failed": [questions that did not pass]}

    input_accuracy counts only the cases that had the right tool (0.0 if there are none).
    """
    raise NotImplementedError("Task 4: see TASKS.md")


async def run_all() -> list[CaseResult]:
    lens = FundLens()
    cases = json.loads(CASES.read_text(encoding="utf-8"))["cases"]
    results = []
    for number, case in enumerate(cases):
        reply = await lens.ask(case["question"], conversation=f"case-{number}")
        results.append(score_case(case, reply.steps))
        if lens.mode == "ai":
            await asyncio.sleep(3)  # stay under the free plan's limit
    return results


def main() -> None:
    summary = summarise(asyncio.run(run_all()))
    print(f"Right tool:   {summary['tool_accuracy']:.0%}")
    print(f"Right inputs: {summary['input_accuracy']:.0%} (when the tool was right)")
    for question in summary["failed"]:
        print(f"- Failed: {question}")


if __name__ == "__main__":
    main()
