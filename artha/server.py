import asyncio
import json
import logging
import os
import sys
import time

from fastmcp import FastMCP
from starlette.requests import Request
from starlette.responses import JSONResponse

from artha.db import init_db

# Configure detailed stdout logging for Docker logs
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    stream=sys.stdout,
)
logger = logging.getLogger("artha")

# Create FastMCP app
mcp = FastMCP(name="artha")

# Import all tool modules so tools register automatically
import artha.tools.accounts
import artha.tools.budgets
import artha.tools.categories
import artha.tools.debts
import artha.tools.export
import artha.tools.people
import artha.tools.recurring
import artha.tools.reports
import artha.tools.tags
import artha.tools.transactions


# Custom Health Check and Debug Endpoints
@mcp.custom_route("/", methods=["GET"])
async def root_status(request: Request):
    """Root status endpoint for health monitoring."""
    tools = await mcp.list_tools()
    client_ip = request.client.host if request.client else "unknown"
    logger.info(f"[HTTP] GET / from {client_ip}")
    return JSONResponse({
        "service": "Artha Personal Finance MCP Server",
        "status": "running",
        "mcp_endpoint": "/mcp",
        "tools_count": len(tools),
    })


@mcp.custom_route("/health", methods=["GET"])
async def health_check(request: Request):
    """Health check endpoint returning tool count and tool list."""
    tools = await mcp.list_tools()
    tool_names = [t.name for t in tools]
    client_ip = request.client.host if request.client else "unknown"
    logger.info(f"[HTTP] GET /health from {client_ip} (tools_count={len(tools)})")
    return JSONResponse({
        "status": "healthy",
        "tools_count": len(tools),
        "tools": tool_names,
    })


@mcp.custom_route("/debug/tools", methods=["GET"])
async def debug_tools(request: Request):
    """Detailed debug endpoint showing all tool definitions and schemas."""
    tools = await mcp.list_tools()
    tools_data = []
    for t in tools:
        tools_data.append({
            "name": t.name,
            "description": t.description,
            "inputSchema": t.inputSchema,
        })
    client_ip = request.client.host if request.client else "unknown"
    logger.info(f"[HTTP] GET /debug/tools from {client_ip}")
    return JSONResponse({
        "tools_count": len(tools_data),
        "tools": tools_data,
    })


def main():
    """Entry point for the Artha MCP server."""
    logger.info("Initializing Artha Database...")
    init_db()
    logger.info("Database initialized successfully.")

    # List registered tools on startup
    try:
        tools = asyncio.run(mcp.list_tools())
        logger.info(f"Registered {len(tools)} MCP tools:")
        for t in tools:
            logger.info(f"  - {t.name}: {t.description.splitlines()[0] if t.description else ''}")
    except Exception as e:
        logger.warning(f"Could not list tools during startup: {e}")

    port = int(os.environ.get("ARTHA_PORT", 8000))
    logger.info(f"Starting Artha MCP Server on port {port} (transport: streamable-http)...")

    mcp.run(transport="streamable-http", host="0.0.0.0", port=port)


if __name__ == "__main__":
    main()
