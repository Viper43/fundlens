# FundLens

An AI agent that answers questions about Indian mutual funds. It looks up live prices, does the maths in tested code, and shows every step it took. It gives facts, never investment advice.

**Status:** in progress. Built with AI coding tools. The app below works; the unticked items in [What's next](#whats-next) are what I'm building now.

## How it works

```mermaid
flowchart LR
    Q[Question] --> G{Asking for advice?}
    G -- yes --> X[Polite refusal]
    G -- no --> R[Researcher agent]
    R <-- MCP --> T[Fund tools]
    T <--> D[(Live fund prices)]
    R -- facts --> E[Explainer agent]
    E --> C[Check every number]
    C --> A[Answer and steps]
```

| Part | Code | Choice |
|---|---|---|
| Workflow | [agent.py](fundlens/agent.py) | LangGraph, with a limit of 8 tool calls and memory for each conversation |
| Two agents | [brains.py](fundlens/brains.py) | The researcher can use tools but doesn't write. The explainer writes but has no tools |
| Tools | [tools.py](fundlens/tools.py) | Search, latest NAV, past growth, comparison |
| MCP server | [mcp_server.py](fundlens/mcp_server.py) | The tools run as a separate program that other AI apps can use too |
| Maths | [calculations.py](fundlens/calculations.py) | Plain Python. The LLM never calculates |
| Safety | [guardrails.py](fundlens/guardrails.py) | Refuses advice, and flags any number that isn't in the fund data |

## Results

The advice guard, measured by [evaluate.py](fundlens/evaluate.py) ([full output](docs/results.md)):

| Questions | Advice requests refused | Factual questions let through |
|---|---|---|
| Used to write the rules (28) | 100% | 100% |
| Written afterwards (24) | **50%** | 100% |

The second row is the honest one: fixed rules miss half of the wordings they haven't seen. So the rules are only the first layer. The explainer is also told never to advise, and no tool can rank funds by quality or predict. Measuring that second layer is still to do.

## Run it

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m streamlit run app.py
```

It works without a key in demo mode, where simple rules choose the tools. To let an LLM choose, copy `.env.example` to `.env` and add a free [Groq key](https://console.groq.com/keys).

- Web API: `.venv\Scripts\python -m uvicorn fundlens.api:app`, then open http://localhost:8000/docs
- Tests: `.venv\Scripts\python -m pytest` (fast, no internet) and `pytest -m live` (real prices and MCP server)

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

## What's next

- [ ] A volatility tool
- [ ] Ask the user before using tools
- [ ] A report-writing agent whose work is checked
- [ ] Measure how often the agent picks the right tool

## Limits

- Prices come from [mfapi.in](https://www.mfapi.in/), a free service that can be slow or down.
- Memory is lost when the app restarts.
- Demo mode understands only simple questions.
- Past growth says nothing certain about the future. This is information, not investment advice.
