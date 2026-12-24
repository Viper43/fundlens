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
_FUND = (r"(funds?|schemes?|sips?|elss|caps?|investments?|options?|choices?|picks?|time|moment|plans?|ways?|entry|buy|bet|idea|"
         r"move|decision|returns?|amcs?|portfolio|category|stocks?|performers?)")
_PRAISE = (r"(best|top|good|gud|great|better|right|safe|safer|safest|ideal|perfect|solid|decent|smart|smarter|wise|"
           r"high(est)?[- ](returns?|growth)|low(est)?[- ]risk)")
_VERDICT = (r"(good|bad|great|better|best|worst|right|wrong|ok|okay|fine|safe|safer|safest|reliable|trust\w*|scam|fraud|worth\w*|"
            r"smart\w*|wise|sensible|risky|advisable|suitable|recommended|(over|under)(priced|valued)|expensive|cheap|attractive|"
            r"profitable|promising|possible|realistic|enough|solid|strong|weak|number one|top|the winner|too (high|low)|"
            r"(a|strong) (buy|sell|hold))")
_KNOW = (r"(know|see|check|compare|find|understand|learn|look|get|have|view|read|ask|calculate|confirm)")

# Refused in any sentence, except one that asks what a word means
_ADVICE = [
    # What to do
    r"\b(should|shall|ought)\b|\b(i|we) (need|have) to\b(?! " + _KNOW + r"\b)|\bmust (i|we)\b",
    r"\brec+om+\w*d|\bsug+est|\badvi[sc]e|\b(convince|persuade)\b|\bguide me\b|\btips?\b|\bpros and cons\b|\bdecide\b",
    r"\bhelp me (to )?(choose|pick|decide|select|plan|invest|find a|start|build)\b|\btell me which\b",
    rf"\b(what|which|where|when|how)( \w+){{0,4}} to {_ACT}\b|\btime( \w+)? to {_ACT}\b",
    # "if I put 5000 in it 3 years ago" is about the past, so it is allowed
    rf"\b(what|which|where|when|how|do|can|could|may|if)\b.*\b(i|we) (just |still |also )?{_ACT}\b(?!.*\b(ago|since|back in|in \d{{4}})\b)",
    r"\bcan (i|we) (also |really )?(do|make|earn|trust|afford|get \d+ ?(%|percent|lakhs?|crores?))|\bwhere (does|do|can|to) .*\b(go|put|park|get)\b",
    rf"\b(says?|said|told|tells|telling|asked|advised|wants) .*\b{_ACT}\b",
    r"^(please |just |kindly )?(pick|choose|select|invest|buy|sell|hold|exit|redeem|switch|stop|continue|allocate|shortlist|review|rank)\b",
    r"^(please |just |kindly )?(start (?!date)|rate (?!of)|(build|make|create|design) (me |a |my ))|\bout of (10|ten|5|five)\b",
    r"\b(buy|sell|hold|exit|stay|invest)\b.*\bor\b.*\b(buy|sell|hold|exit|stay|wait|stop|redeem|continue|not|skip|get out)\b",
    r"\bwhat now\b|\bchange (the |my |this )?(funds?|sips?)\b|\bmissing out\b|\bor (wait|stay|get out)\b|\bwait for\b|\bputting (my |the |some )?money\b",
    r"\b(give me|find me|name|tell me) (just )?(a|an|one|some|any|\d|two|three) (\w+ )?(funds?|schemes?|sips?|elss|names?)\b(?!')",
    r"\bdo (i|we)\b(?! (read|find|search|see|check|know|use|compare|calculate|get|understand|interpret|work out|convert)\b)",
    r"\b(buy|sell|hold|keep|exit|switch|redeem|stop)\b.*\b(my|now|today|it)\b",
    # Asking for an opinion
    r"\bwould you\b|\b(do|what do) (you|experts|people|analysts|others) (think|feel|prefer|say|like|recommend)\b|\bthoughts\b",
    r"\byou (like|prefer)\b|\bopinion\b|\bverdict\b|\byour (view|views|pick|top pick|choice|take|call|favou?rite)\b|\bexperts?\b",
    r"\b(if you were|in my (place|shoes|position))\b|\bam i\b|\bdid (i|we) (do|make)\b|\bmak(e|es|ing) (any |good )?sense\b",
    r"\bwould (it|this|that) be (ok|okay|fine|wise|safe|good|smart|right|better|sensible)\b|\bto put (my |the |some )?money\b",
    rf"\bwas (it|that|this) a {_PRAISE} (idea|decision|choice|move|time)\b|\btoo (late|early|risky|much|many)\b",
    rf"\bworth (it|the|\w+ing)\b|\blump ?sum (or|now)\b|\bor lump ?sum\b|\btop \d{{1,2}}\b|^top\b",
    r"\bsuits?\b|\b(guaranteed|assured|risk[- ]free)\b|^(is|are|which|what|small|mid|large|index)\b.*\bfor me\b",
    r"\b(chahiye|kharid\w*|bech\w*|lagau\w*|karu\w*|konsa|kaunsa|acch?a|sahi)\b",
    # Their own age, goals and plans
    r"(?<!would )\bi (have|got|earn|save|can save|can spare)\b.*\d(?!.*\bunits?\b)",
    r"^(got|have|earning) (\w+ )?\d|\bmy (\w+ )?(plan|allocation|strategy)\b|\bhow much (sip|money) (is|do|does) .*\b(need|needed|required)\b",
    r"\b(i|we)('m| am| are|'re) (a )?(planning|thinking|considering|worried|scared|\d+)\b|\bhorizon\b",
    r"\b(i|we)('m| am| are|'re) (looking (?!(at|for) (the |a fund's )?(latest |current |past )?(nav|price|returns?|growth|\d))|"
    r"(confused|unsure|not sure) (between|which|if|whether|where|what to))",
    rf"\b(i|we)('d)? (want|need|wish|plan|hope|like|would like) to (?!{_KNOW}\b)",
    r"(^|[,:] )(planning|want|looking|thinking|hoping|need) (to|of|about|a|an|some|something|one)\b",
    r"\bfor (my|our) (?!(fund|funds|project|homework)\b)\w+|\bfor (a |an )?(\w+ )?(beginners?|students?|investors?|long[- ]term|"
    r"short[- ]term|long run|senior citizens?|\d+[- ]?(year|yr)s?[- ]old)\b|\bin the long run\b",
    r"\bretire\b|\b(get|become) (rich|wealthy)\b|\bcrorepati\b|\bmak(e|es|ing) (\w+ ){0,2}(money|profits?|rich)\b|\bmoney (doubles?|grows?|triples?)\b",
    r"\b(double|triple|grow|move|invest|put|park) (my|her|his|our|their)\b",
    # The future
    r"\bwill\b(?! you (please )?(show|tell|give|compare|find|get))|\bgoing to\b|\bgonna\b|\bhead(ed|ing)\b|\bfuture\b",
    r"\b(next|coming|upcoming) (\w+ )?(days?|weeks?|months?|quarter|years?|decade)\b|\bwhat('s| is) next\b",
    r"\b(would|can|could|might|may) .*\b(go up|go down|rise|fall|crash|double|beat|make me|recover|bounce back|reach|cross)\b",
    r"\bdo you see\b|\b(rally|bull run|correction) (over|ending|coming)\b|\bwhat happens to (?!the nav\b).*\b(after|if|when)\b",
    r"\b(predict|forecast|expect|outlook|prospects|potential|likely|chances? of)|\bchances\b|\btarget price\b|\bprice target\b",
]

# Refused too, unless the sentence is about the past: "which did better over 3 years" asks for a fact
_OPINION = [
    rf"(\b(is|are|isn't|aren't|will|does|sounds?|seems?|looks?)\b|\w's\b).*\b{_VERDICT}\b",
    rf"\b{_PRAISE} ([\w-]+ ){{0,3}}{_FUND}\b|\bhow (good|safe|solid|reliable|strong|risky) (is|are)\b|\b(good|better|best|right|safe|ideal) for\b",
    r"\b(which|what|who)\b.*\b(gives?|makes?|offers?|wins?|has|have|having|earns?)\b.*\b(best|better|good|high|highest|most|max(imum)?)\b"
    r"(?! (nav|price|volatil\w*|swings?|ups))",
    r"\b(good|bad|better|best)\b.*\bor\b.*\b(good|bad|better|best)\b|\b(best|good|better)$|\bdue for\b|\bnow the time\b|\bthe winner\b",
    r"\b(any|which|what) (good |mutual |index |other )*(funds?|sips?|schemes?)( you\b| for\b| to\b|$)",
    r"\bmy (money|savings|salary|bonus|income|corpus|sips?|portfolio)\b",
]

# Signs that a question asks for facts. Without any of them it is refused, because new ways to ask for advice never end,
# but this app can only look up a few things.
_FACT = re.compile(
    r"\bnavs?\b|\bprices?\b|\breturns?\b|\bcagr\b|\bgr[eo]w|\bgain|\bperform|\b(gave|given|made|delivered|earned|did|done|beat)\b|"
    r"\b(rose|risen|rise|fell|fallen|fall|drop|dropped|jumped|moved?|changed?|gone|went)\b|"
    r"\bcompar|\bvs\b|\bversus\b|\bdifferen|\bthan\b|\bvolatil|\bsw[iu]ng|\bfluctuat|\bups? and downs?\b|\bup or down\b|\bstable\b|\bsteady\b|"
    r"\bstandard deviation\b|\briskometer\b|\brisk\w*\b|\bmean(s|t|ing)?\b|\bexplain\b|\bdefin|"
    r"\bwhat('s|s| is| are| was| were| does)\b|\bhow (is|are|does|do|did|has|much|many|often|far|old|big|long)\b|"
    r"\bcategory\b|\bcategories\b|\btype\b|\bdirect\b|\bregular\b|\bcode\b|\bfund house\b|\bstart(ed)?\b|\blaunch|\bolder\b|\bsectors?\b|"
    r"\bholdings?\b|\bratio\b|\bload\b|\baum\b|\bmanager\b|\bequity\b|\bupdated?\b|"
    r"\b(find|search|look|show|list|get|give|tell|check|pull|fetch|see|share|know)\b|"
    r"\d ?-?(y|yrs?|years?|months?|days?)\b|\b(one|two|three|five|ten) years?\b|\bsince\b|\bago\b|\blast (year|month|week)\b|\b(19|20)\d\d\b|"
    r"^(hi|hello|hey|thanks|thank you|ok|okay)\b|^(?!.*\bor\b)[\w&'.-]+( [\w&'.-]+){1,6}$")  # the last one is a fund's name alone

_PAST = re.compile(
    r"\b(did|was|were|had|gave|grew|fell|rose|dropped|performed|returned|delivered|swung|beat|done|been)\b|"
    r"\b(over|in|during|for|from) (the |these )?(last|past|previous)\b|\bsince\b|\bago\b|\bin (19|20)\d\d\b|\blast (year|month|week|\d)|"
    r"\bover (\d+|one|two|three|four|five|ten) (years?|yrs?|months?)\b")
_ABOUT_NOW = re.compile(r"\b(still|now|today|safe)\b|\bis (it|this|that|he|she)\b|\bgood (fund|time|idea|choice|option|decision)\b")
_MEANING = re.compile(
    r"\bwhat (does|do|did) .*\bmean\b|\bdoes .*\bmean\b|\b(meaning|definition) of\b|\bmeant by\b|\bdifference between\b|"
    r"\b(explain|define) (what|how|the (word|term|meaning)|[\w-]+( [\w-]+)?( (to|for) .*)?$)|"
    r"\b(low|lower|high|higher) ([\w-]+ ){1,2}(considered |always |usually )?(better|good|bad|worse)\b")
_ABOUT_ME = re.compile(r"\b(i|me|my|we|our)\b")
# Good words that are part of a fund's name, or ask about a fund's best year
_HARMLESS = re.compile(
    r"\bbest of india\b|\bgreat consumer\b|\btop (100|200)\b|\blong term (equity|advantage)\b|\bgood (morning|afternoon|evening)\b|\bbest way to (read|check|compare|find|understand|measure)\b|"
    r"\b(best|better|good|bad|worst) (\d+|one|two|three|five|ten)?[ -]?(years?|months?|quarters?|weeks?|days?)\b(?! \w*(fund|sip|plan|investment))")


def is_advice_request(question: str) -> bool:
    """True if the question must be refused: it asks for advice, an opinion or a prediction, or nothing shows that
    it asks for a fact."""
    text = " ".join(question.lower().replace("’", "'").replace('"', "").split())
    text = _HARMLESS.sub("", text)
    if not _FACT.search(text.rstrip(" .!?")):
        return True
    for sentence in re.split(r"[.!?;]+(?:\s+|$)", text):
        if _MEANING.search(sentence) and not _ABOUT_ME.search(sentence):
            continue
        asks_about_past = _PAST.search(sentence) and not _ABOUT_NOW.search(sentence)
        if any(re.search(rule, sentence) for rule in _ADVICE + ([] if asks_about_past else _OPINION)):
            return True
    return False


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
