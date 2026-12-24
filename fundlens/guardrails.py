"""Safety checks written as plain rules, so they behave the same way every time.

1. Before the agent runs: is this a request for advice? Then refuse.
2. After it answers: does every number in the answer come from the fund data?
"""
import re

ADVICE_REFUSAL = (
    "I can't tell you what to buy, sell or hold, or predict prices. A SEBI-registered adviser can do that. "
    "I can show facts instead: a fund's latest NAV, its past growth, or a comparison of funds you name."
)
PAST_RETURNS_NOTE = "Past growth does not tell you what a fund will do next. This is information, not advice."

_ADVICE = [
    r"\b(should|shall|ought|must) (i|we|my)\b|\b(i|we) (should|ought|need to)\b",
    r"\b(recommend|suggest|advise|advice)",
    r"\bwould you\b|\byour (opinion|view|pick|choice)\b|\bdo you think\b",
    r"\b(best|top|good|better|right|safe|safest) (mutual )?(fund|funds|scheme|schemes|sip|sips|investment|option|choice|time)\b",
    r"\b(is|are|was) .*\b(safe|risky|wise|worth|a (good|bad|smart) \w+)\b",
    r"\b(which|what) (one|fund|funds|scheme)?.*\b(pick|choose|buy|sell|prefer|go for|invest in)\b",
    r"\bwhere (do|can|to|should)( i)? (invest|put)\b|\bwhat (do|can|to)( i)? (buy|sell|invest)\b",
    r"\b(buy|sell|hold|keep|exit|switch|redeem|stop)\b.*\b(my|now|today|it)\b",
    r"\b(will|would|can|could) .*\b(go up|go down|rise|fall|crash|double|beat|give|make me)\b",
    r"\b(predict|forecast|expect|future (return|returns|price|nav|value))\b",
]


def is_advice_request(question: str) -> bool:
    return any(re.search(pattern, question.lower()) for pattern in _ADVICE)


def _numbers(text: str) -> list[str]:
    return re.findall(r"\d[\d,]*(?:\.\d+)?", text)


def unsupported_numbers(answer: str, facts: str) -> list[str]:
    """Numbers in the answer that are not in the facts, even after rounding.

    Whole numbers up to 31 are skipped: they are days, list positions or "3 years".
    """
    known = [float(n.replace(",", "")) for n in _numbers(facts)]
    wrong = []
    for text in _numbers(answer):
        text = text.rstrip(",")
        value = float(text.replace(",", ""))
        decimals = len(text.partition(".")[2])
        if decimals == 0 and value <= 31:
            continue
        if not any(abs(round(k, decimals) - value) < 1e-9 for k in known) and text not in wrong:
            wrong.append(text)
    return wrong
