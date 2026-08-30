import os
from fastmcp import FastMCP

from artha.db import init_db

# Create FastMCP app
mcp = FastMCP(name="artha")

# Import tool modules — each module self-registers its tools on import
import artha.tools.accounts
import artha.tools.transactions
import artha.tools.categories
import artha.tools.tags
import artha.tools.budgets
import artha.tools.reports
import artha.tools.people
import artha.tools.debts
import artha.tools.recurring
import artha.tools.export


def main():
    """Entry point for the Artha MCP server."""
    # Initialize database and seed default categories
    init_db()

    port = int(os.environ.get("ARTHA_PORT", 8000))

    mcp.run(transport="streamable-http", host="0.0.0.0", port=port)


if __name__ == "__main__":
    main()
