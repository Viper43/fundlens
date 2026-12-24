"""Shares the fund tools over MCP (Model Context Protocol), so any MCP app can use them.

    python -m fundlens.mcp_server

FundLens's own agent connects to this server too, and so can Claude Desktop, Cursor or VS Code.
"""
from mcp.server.fastmcp import FastMCP

from .advanced import extra_tools
from .fund_data import FundData
from .tools import FundTools


def build_server(data: FundData | None = None) -> FastMCP:
    data = data or FundData()
    server = FastMCP("fundlens", instructions="Facts about Indian mutual funds. Not investment advice.",
                     log_level="WARNING")
    for tool in FundTools(data).all() + extra_tools(data):
        server.add_tool(tool)
    return server


if __name__ == "__main__":
    build_server().run()  # talks over standard input and output
