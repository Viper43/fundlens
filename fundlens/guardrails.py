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

# Things people do with money. "Invested" and "bought" are left out: they are used to ask about the past.
_ACT = (r"(invest|buy|sell|hold|keep|exit|enter|switch|redeem|withdraw|start|stop|pause|continue|increase|reduce|move|shift|"
        r"put|park|pick|choose|select|go (for|with)|get (in|out)|book (my |the |some )?profits?)")
_VERDICT = (r"(smart|wise|sensible|safe|risky|advisable|suitable|worthwhile|okay|ok|fine|enough|worth (it|\w+ing)|"
            r"(good|bad|great|right|smart|better|best) (\w+ )?(idea|time|choice|option|move|bet|fund|investment|plan))")
_MY_MONEY = r"(money|savings|salary|bonus|income|corpus|sips?|portfolio)"

_ADVICE = [
    # What to do
    r"\b(should|shall|ought)\b|\b(i|we) (need|have) to\b|\bmust (i|we)\b",
    r"\b(recommend|suggest|advi[sc]e|convince|persuade)|\bguide me\b",
    r"\bhelp me (to )?(choose|pick|decide|select|plan|invest|find a|start|build)\b|\btell me which\b",
    rf"\b(what|which|where|when|how)( \w+){{0,4}} to {_ACT}\b|\btime( \w+)? to {_ACT}\b",
    # "if I put 5000 in it 3 years ago" is about the past, so it is allowed
    rf"\b(what|which|where|when|how|do|can|could|may|if)\b.*\b(i|we) (just |still |also )?{_ACT}\b(?!.*\b(ago|since|back in|in \d{{4}})\b)",
    r"\bcan (i|we) (also |really )?(do|make|earn|trust|afford)\b|\bwhere (does|do|can|to) .*\b(go|put|park)\b",
    rf"\b(says?|said|told|tells|telling|asked|advised|wants) .*\b{_ACT}\b",
    r"^(please |just |kindly )?(pick|choose|select)\b|\bdecide\b|\bwhat now\b|\bmissing out\b|\bor (wait|stay|get out)\b|\bwait for\b",
    r"\b(give me|find me|name|tell me) (just )?(a|an|one|some|any|\d|two|three) (\w+ )?(funds?|schemes?|sips?|names?)\b(?!')",
    r"\bdo (i|we)\b(?! (read|find|search|see|check|know|use|compare|calculate|get|understand|interpret)\b)",
    r"\b(buy|sell|hold|keep|exit|switch|redeem|stop)\b.*\b(my|now|today|it)\b",
    # An opinion or a verdict
    r"\bwould you\b|\b(do|what do) you (think|feel|prefer|say|like)\b|\byou (like|prefer)\b|\bthoughts\b",
    r"\byour (opinion|view|views|pick|choice|take)\b|\b(if you were|in my (place|shoes|position))\b",
    rf"\b(is|are|isn't|was|will|would|does|sounds?|seems?)\b.*\b{_VERDICT}\b",
    r"\blooks? (\w+ )?(good|better|bad|weak|strong|stronger|cheap|expensive|attractive|risky)\b|\b(over|under)valued\b|\bdue for\b",
    r"\bmak(e|es|ing) (any |good )?sense\b|\btoo (late|early|risky|much|many)\b|\bam i\b",
    r"\bis (he|she|it|this|that) (right|correct|wrong)\b|\blump ?sum (or|now)\b|\bor lump ?sum\b",
    r"\b(best|top|good|better|right|safe|safest|ideal|perfect) (performing )?(mutual |index |equity |debt )?"
    r"(funds?|schemes?|sips?|investments?|options?|choice|time|plan)\b(?! name)",
    r"\b(which|what|who)( one| fund| scheme)?( is|'s| are) (the )?(better|best|safer|safest)\b",
    r"\bsuits?\b|\b(good|right|safe|ideal|better|best) for\b|\b(guaranteed|assured|risk[- ]free)\b",
    r"\b(any|which|what) (good |mutual |index |other )*(funds?|sips?|schemes?)( you\b| for\b| to\b|\?|$)",
    # Their own money, age and goals
    r"(?<!would )\bi (have|got|earn|save|can save|can spare)\b.*\d(?!.*\bunits?\b)",
    r"^(got|have|earning) (\w+ )?\d|\bmy (\w+ )?(plan|allocation|strategy)\b|\bhow much (sip|money) (is|do|does) .*\b(need|needed|required)\b",
    rf"\bmy {_MY_MONEY}\b(?!.*\b(have|has) (grown|become|been)\b)",
    r"\b(i|we)('m| am| are|'re) (a )?(planning|thinking|considering|looking|new|beginner|confused|worried|scared|unsure|not sure|\d+)\b",
    r"\b(i|we)('d)? (want|need|wish|plan|hope|like|would like) to (?!(know|see|check|compare|find|understand|learn)\b)",
    r"(^|[.,!?] )(planning|want|looking|thinking|hoping|need) (to|of|about)\b",
    r"\bfor (my|our) (?!(fund|funds|project|homework)\b)\w+|\bfor (a |an )?(beginners?|long[- ]term|short[- ]term|senior citizens?|\d+[- ]?(year|yr)s?[- ]old)\b",
    r"\bretire\b|\bget rich\b|\bmak(e|es|ing) (\w+ ){0,2}(money|profits?|rich)\b|\bmoney (doubles?|grows?|triples?)\b",
    r"\b(double|triple|grow|move|invest|put|park) (my|her|his|our|their)\b",
    # The future
    r"\bwill\b(?! you (please )?(show|tell|give|compare|find|get))|\bgoing to\b|\bgonna\b",
    r"\b(next|coming|upcoming) (\w+ )?(days?|weeks?|months?|quarter|years?|decade)\b",
    r"\b(would|can|could|might|may) .*\b(go up|go down|rise|fall|crash|double|beat|make me|recover|bounce back|reach|cross)\b",
    r"\bdo you see\b|\b(rally|bull run|correction) (over|ending|coming)\b|\bwhat happens to .*\b(after|if|when)\b",
    r"\b(predict|forecast|expect|outlook|prospects)|\bfuture (returns?|price|nav|value|growth|performance)\b",
]


def is_advice_request(question: str) -> bool:
    text = question.lower().replace("’", "'")
    return any(re.search(pattern, text) for pattern in _ADVICE)


_NUMBER = re.compile(r"(?P<rupees>(?:₹|\brs\.?|\binr)\s*)?(?P<number>\d[\d,]*(?:\.\d+)?)(?P<percent>\s*(?:%|per ?cent))?", re.I)
_DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")


def _values(facts: str) -> list[float]:
    return [float(match["number"].replace(",", "")) for match in _NUMBER.finditer(facts)]


def unsupported_numbers(answer: str, facts: str) -> list[str]:
    """Numbers in the answer that are not in the facts, even after rounding.

    Whole numbers up to 31 are days, list positions or "3 years", so they are skipped. Percentages and amounts in
    rupees are always checked, and a date in the facts doesn't count for them: "12%" is not right because of December.
    """
    known, without_dates = _values(facts), _values(_DATE.sub(" ", facts))
    wrong = []
    for match in _NUMBER.finditer(answer):
        text = match["number"].rstrip(",")
        value = float(text.replace(",", ""))
        decimals = len(text.partition(".")[2])
        is_amount = match["rupees"] or match["percent"]
        if decimals == 0 and value <= 31 and not is_amount:
            continue
        allowed = without_dates if is_amount else known
        if not any(abs(round(k, decimals) - value) < 1e-9 for k in allowed) and text not in wrong:
            wrong.append(text)
    return wrong
