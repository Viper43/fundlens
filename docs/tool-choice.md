# Tool-choice results

Made by `python -m fundlens.advanced.tool_choice`.

| Who picks the tools | Right tool and inputs | Right tool | Right inputs, when the tool was right | Advice refused |
|---|---|---|---|---|
| Demo mode (rules) | **6 of 12 (50%)** | 50% | 100% | 2 of 2 |
| AI (`openai/gpt-oss-20b`) | **8 of 12 (67%)** | 75% | 89% | 2 of 2 |

## Failed: Demo mode (rules)

- **How much is one unit of Axis Small Cap today?** Expected `latest_nav` {"code": 125354}, got `search_funds` {"name": "unit Axis Small Cap"}.
- **What category is UTI Nifty 50 Index in?** Expected `latest_nav` {"code": 120716}, got `search_funds` {"name": "category UTI Nifty Index"}.
- **If I had bought Nippon India Small Cap ten years ago, how much would it have grown?** Expected `fund_return` {"code": 118778, "years": 10}, got `search_funds` {"name": "If I had bought Nippon India Small Cap ten ago would"}.
- **Tata Digital India performance for the last three years** Expected `fund_return` {"code": 135800, "years": 3}, got `search_funds` {"name": "Tata Digital India performance three"}.
- **Which grew more over 2 years: Nippon India Small Cap, SBI Small Cap or Axis Small Cap?** Expected `compare_funds` {"codes": [118778, 125497, 125354], "years": 2}, got `search_funds` {"name": "Which grew more : Nippon India Small Cap SBI Small Cap or Axis Small Cap"}.
- **Put ICICI Prudential Large Cap next to Mirae Asset Large Cap for the past 5 years** Expected `compare_funds` {"codes": [120586, 118825], "years": 5}, got `search_funds` {"name": "Put ICICI Prudential Large Cap next to Mirae Asset Large Cap"}.

## Failed: AI (`openai/gpt-oss-20b`)

- **Compare HDFC Flexi Cap and Parag Parikh Flexi Cap over 3 years** Expected `compare_funds` {"codes": [118955, 122639], "years": 3}, got nothing.
- **SBI Small Cap vs Axis Small Cap, 5 years** Expected `compare_funds` {"codes": [125497, 125354], "years": 5}, got `fund_return` {"code": 125497, "years": 5}.
- **Which grew more over 2 years: Nippon India Small Cap, SBI Small Cap or Axis Small Cap?** Expected `compare_funds` {"codes": [118778, 125497, 125354], "years": 2}, got a tool call in a form that Groq rejects.
- **Put ICICI Prudential Large Cap next to Mirae Asset Large Cap for the past 5 years** Expected `compare_funds` {"codes": [120586, 118825], "years": 5}, got `compare_funds` {"codes": [120596, 118825], "years": 5}.
