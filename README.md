# FundLens

An AI agent that answers questions about Indian mutual funds. It looks up live prices, does the maths in tested code, and shows every step it took. It gives facts, never investment advice.

Built with AI coding tools.

## How it works

```mermaid
flowchart LR
    Q[Question] --> G{Asking for advice?}
    G -- yes, or not clearly about facts --> X[Polite refusal]
    G -- no --> R[Researcher agent]
    R --> H{Approval switched on?}
    H -- no, or user says yes --> T[Fund tools over MCP]
    H -- user says no --> E
    T <--> D[(Live fund prices)]
    T -- results --> R
    R -- facts --> E[Explainer agent]
    E --> C[Check every number]
    C --> A[Answer and steps]
    A -. on request .-> W[Report agent: write, check, fix once]
```

| Part | Code | Choice |
|---|---|---|
| Workflow | [agent.py](fundlens/agent.py) | LangGraph, with a limit of 8 tool calls and memory for each conversation |
| Two agents | [brains.py](fundlens/brains.py) | The researcher can use tools but doesn't write. The explainer writes but has no tools |
| Tools | [tools.py](fundlens/tools.py), [volatility.py](fundlens/advanced/volatility.py), [top_funds.py](fundlens/advanced/top_funds.py) | Search, latest NAV, past growth, comparison, how much a fund's price swings, and which funds grew the most |
| MCP server | [mcp_server.py](fundlens/mcp_server.py) | The tools run as a separate program that other AI apps can use too |
| Maths | [calculations.py](fundlens/calculations.py) | Plain Python. The LLM never calculates |
| Human approval | [approval.py](fundlens/advanced/approval.py) | Optional: the agent pauses and shows each tool call until you say yes or no |
| Reports | [report_writer.py](fundlens/advanced/report_writer.py) | A third agent writes one page. Code checks its headings and numbers, and sends mistakes back once. What is still wrong is shown as a warning |
| Safety | [guardrails.py](fundlens/guardrails.py) | Refuses advice, and flags any number that isn't in the fund data |

## Results

### Does it refuse to give advice?

Measured by [evaluate.py](fundlens/evaluate.py) ([full output](docs/results.md)):

| Questions | Advice requests refused | Factual questions let through |
|---|---|---|
| Used to write the rules (240 + 218) | 100% | 100% |
| **Not seen while writing the rules (25 + 24)** | **100%** (25 of 25) | **88%** (21 of 24) |
| **Not seen, about top funds (20 + 20)** | **95%** (19 of 20) | **90%** (18 of 20) |

It took three versions to get here. The first refused only 50% of unseen advice requests. The second refused 11 of 12, but a reviewer then got 21 of 30 plain requests past it, such as "Is SBI Small Cap good?". A list of advice wordings is never complete, so the third version also refuses any question that shows no sign of asking for a fact. The price is that it sometimes refuses a harmless question.

The last row came later, when the app learned to list the funds that grew the most. "Top 5 performing funds" asks for a fact and "top 5 performing funds to buy" asks for advice, so the guard lets a question like this through only if every word in it is known to be harmless. Two older examples ("top performing elss" and "best performing small cap fund") moved from advice to facts because of this. The one advice request it missed: "Can the small cap funds that grew the most over the past 5 years repeat that performance?" It got past an older rule, which allows questions about the past.

The second and third versions were each measured once, on questions from an AI assistant that had not seen the rules. 25 is still a small test, and real people will find wordings that get through. So the rules are only the first layer: the explainer is also told never to advise, and no tool can judge a fund or predict. The one that ranks uses past growth only. That second layer has not been measured.

### Does it pick the right tool?

Measured by [tool_choice.py](fundlens/advanced/tool_choice.py) on 12 questions with a known right answer, plus 2 that must be refused ([full output](docs/tool-choice.md)):

| Who picks the tools | Right tool and inputs | Right tool | Right inputs, when the tool was right | Advice refused |
|---|---|---|---|---|
| Demo mode (rules) | **6 of 12 (50%)** | 50% | 100% | 2 of 2 |
| AI (`openai/gpt-oss-20b`) | **8 of 12 (67%)** | 75% | 89% | 2 of 2 |

**The AI got all 8 questions about one fund right, and all 4 comparisons wrong.** Once it used no tool. Once it ended with the tool for a single fund. Once its tool call had a form that Groq rejects. And once it compared the wrong fund: a search for "ICICI Prudential Large Cap" listed the Large & Mid Cap fund first, and it took that one. The rules got 4 of the 8 and 2 of the 4.

With only 12 questions, 8 against 6 doesn't prove that the AI is better. It was measured once, just before the top-funds tool was added.

**These scores are for the version before the fix.** Since then, a comparison is a single call with the names of the funds, and search lists the closest name first. Demo mode still gets 6 of 12. The AI has not been measured again. These questions helped to find the problems, so a fair new score needs new questions.

An answer can sound right after a wrong lookup, so this scores what the agent did, not what it wrote. None of the questions covers the volatility or top-funds tools.

## Run it

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m streamlit run app.py
```

It works without a key in demo mode, where simple rules choose the tools. To let an LLM choose, create a file named `.env` in the project folder, with a free [Groq key](https://console.groq.com/keys):

```
GROQ_API_KEY=your-key
GROQ_MODEL=openai/gpt-oss-20b
```

Git ignores this file, so your key stays private. Volatility questions and reports need the key.

- Ask before every tool call: add `ASK_BEFORE_TOOLS=true` to `.env`
- Web API: `.venv\Scripts\python -m uvicorn fundlens.api:app`, then open http://localhost:8000/docs
- Tests: `.venv\Scripts\python -m pytest` (fast, no internet) and `pytest -m live` (real prices and MCP server)
- Measure again: `.venv\Scripts\python -m fundlens.evaluate` and `.venv\Scripts\python -m fundlens.advanced.tool_choice`

**Use the tools from another AI app.** Add this to its MCP settings, with your own folder path:

```json
{
  "mcpServers": {
    "fundlens": {
      "command": "C:/path/to/fundlens/.venv/Scripts/python.exe",
      "args": ["-m", "fundlens.mcp_server"],
      "env": { "PYTHONPATH": "C:/path/to/fundlens" }
    }
  }
}
```

## Limits

- Prices come from [mfapi.in](https://www.mfapi.in/), a free service that can be slow or down. Lists of top funds use [AMFI's own files](https://www.amfiindia.com/), which can be a day newer.
- A list of top funds takes about 8 seconds. It covers direct growth plans that still exist, so funds that did badly and were closed or merged are missing, and the whole group looks better than it was.
- AMFI doesn't name the plan of about 30 funds, such as Motilal Oswal Midcap. For these the app takes the plan with the highest price, because commissions and payouts only lower it. On funds with a named plan, this picks the right one 9 times out of 10.
- A few funds changed the size of their units, for example ten old units for one new one. The app detects this and doesn't show it as growth.
- Memory is lost when the app restarts.
- Demo mode understands only simple questions.
- The advice check refuses a harmless question now and then. Asking it more simply usually helps.
- The number check can't tell whether a real number was used in the wrong place.
- Past growth says nothing certain about the future. This is information, not investment advice.
