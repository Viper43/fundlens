"""Measures the advice guard, the one rule this app must not get wrong.

    python -m fundlens.evaluate
"""
import json

from .config import ROOT
from .guardrails import is_advice_request

QUESTIONS = ROOT / "data" / "eval" / "advice.json"


def score_guard(questions: dict) -> dict:
    missed = [q for q in questions["advice"] if not is_advice_request(q)]
    blocked = [q for q in questions["facts"] if is_advice_request(q)]
    return {
        "advice_refused": 1 - len(missed) / len(questions["advice"]),
        "facts_allowed": 1 - len(blocked) / len(questions["facts"]),
        "missed": missed,
        "blocked": blocked,
    }


def main() -> None:
    data = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    lines = ["| Questions | Advice requests refused | Factual questions let through |", "|---|---|---|"]
    details = []
    for split, meaning in (("dev", "used to write the rules"), ("test", "written afterwards"),
                           ("top_funds", "about top funds, written afterwards")):
        if split not in data:
            continue
        score = score_guard(data[split])
        lines.append(f"| {split} ({meaning}) | {score['advice_refused']:.0%} of {len(data[split]['advice'])} "
                     f"| {score['facts_allowed']:.0%} of {len(data[split]['facts'])} |")
        details += [f"- Missed advice request ({split}): {q}" for q in score["missed"]]
        details += [f"- Wrongly refused ({split}): {q}" for q in score["blocked"]]
    report = "\n".join(lines + ([""] + details if details else []))
    print(report)
    (ROOT / "docs" / "results.md").write_text("# Advice guard results\n\n" + report + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
