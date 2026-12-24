"""Features added after the first version. Tools listed in `extra_tools` are shared over MCP with the built-in ones."""
from .top_funds import TopFundsTool
from .volatility import VolatilityTool


def extra_tools(data) -> list:
    return [VolatilityTool(data).fund_volatility, TopFundsTool(data).top_funds]
