"""
StealthO Host Bridge — Main MCP Server

A Docker-isolated MCP server that exposes tools for executing commands
on the host Windows machine via a lightweight host agent.

All logging goes to stderr — stdout is reserved for MCP protocol messages.
"""

import asyncio
import json
import logging
import sys
from typing import Any

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.tools import Tool as FastMCPTool
from mcp.server.fastmcp.utilities.func_metadata import FuncMetadata, ArgModelBase
from pydantic import BaseModel, create_model, Field

logging.basicConfig(
    level=logging.INFO,
    stream=sys.stderr,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("stealtho-host-bridge")

from src.config import LOG_LEVEL, SERVER_MODE, SSE_PORT
from src.host_bridge import check_host_agent_health
from src.registry import (
    discover_tools,
    registered_tools,
    get_handler,
    get_description,
    get_input_schema,
)

logging.getLogger("stealtho-host-bridge").setLevel(
    getattr(logging, LOG_LEVEL.upper(), logging.INFO)
)

mcp = FastMCP(
    "StealthO Host Bridge",
    instructions="""StealthO Host Bridge — execute real commands on the Windows host machine.

Start the host agent on Windows:
  cd StealthO-MCP-Hub\\servers\\stealtho-host-bridge
  start-host-agent.bat
""",
)


def _schema_to_pydantic_model(name: str, schema: dict) -> type[ArgModelBase]:
    """
    Convert a JSON Schema (object properties) into a Pydantic ArgModelBase.
    ArgModelBase is required by FastMCP's FuncMetadata.
    """
    properties = schema.get("properties", {})
    required = schema.get("required", [])

    field_defs = {}
    for pname, pinfo in properties.items():
        ptype = pinfo.get("type", "string")
        pdesc = pinfo.get("description", "")

        # Map JSON Schema types to Python types
        type_map = {
            "string": str,
            "integer": int,
            "number": float,
            "boolean": bool,
            "array": list,
            "object": dict,
        }
        py_type = type_map.get(ptype, str)

        # Mark as optional if not required
        is_required = pname in required
        if is_required:
            field_defs[pname] = (py_type, ...)
        else:
            default_value = pinfo.get("default", None)
            field_defs[pname] = (py_type | None, Field(default=default_value, description=pdesc))

    return create_model(f"{name}_args", __base__=ArgModelBase, **field_defs)


def _build_tool_directly(tool_name: str) -> FastMCPTool | None:
    """Create a FastMCP Tool directly with a custom Pydantic argument model,
    bypassing the auto-signature detection which would require **kwargs."""
    handler = get_handler(tool_name)
    if not handler:
        return None

    input_schema = get_input_schema(tool_name) or {"type": "object", "properties": {}}
    description = get_description(tool_name) or ""

    # Build a Pydantic model from the input schema
    arg_model = _schema_to_pydantic_model(tool_name, input_schema)

    # Create the async function that calls the real handler
    async def tool_fn(**kwargs) -> str:
        try:
            logger.info("Tool call: %s args=%s", tool_name, kwargs)
            result = await handler(**kwargs)
            return result if isinstance(result, str) else json.dumps(result)
        except Exception as e:
            logger.error("Error in %s: %s", tool_name, e, exc_info=True)
            return json.dumps({"error": str(e)})

    # Create FuncMetadata with our custom arg model
    fn_metadata = FuncMetadata(
        arg_model=arg_model,
    )

    # Build the Tool directly with our parameters and metadata
    tool = FastMCPTool(
        fn=tool_fn,
        name=tool_name,
        description=description,
        parameters=arg_model.model_json_schema(by_alias=True),
        fn_metadata=fn_metadata,
        is_async=True,
    )

    return tool


@mcp.tool()
async def stealtho_help() -> str:
    """List all available tools with descriptions."""
    lines = ["# StealthO Host Bridge — Available Tools\n"]
    for name in sorted(registered_tools()):
        desc = get_description(name) or "No description"
        schema = get_input_schema(name) or {}
        props = schema.get("properties", {})
        required = schema.get("required", [])

        lines.append(f"## {name}")
        lines.append(f"{desc}")
        if props:
            lines.append("### Parameters:")
            for pname, pinfo in props.items():
                req = " (required)" if pname in required else ""
                ptype = pinfo.get("type", "any")
                pdesc = pinfo.get("description", "")
                lines.append(f"- `{pname}` ({ptype}){req}: {pdesc}")
        lines.append("")
    return "\n".join(lines)


async def startup():
    """Discover tools and register them with proper schemas."""
    logger.info("=" * 60)
    logger.info("StealthO Host Bridge MCP Server v0.1.0")
    logger.info("=" * 60)

    discover_tools()

    count = 0
    for name in sorted(registered_tools()):
        if name == "stealtho_help":
            continue
        tool = _build_tool_directly(name)
        if tool is None:
            continue
        mcp._tool_manager._tools[tool.name] = tool
        count += 1
        logger.debug("Registered tool: %s", name)

    logger.info("Loaded %d tools: %s", count, sorted(registered_tools()))

    health = json.loads(await check_host_agent_health())
    if health.get("status") == "connected":
        logger.info("✅ Host agent connected: %s", health.get("host_info"))
    else:
        logger.warning("⚠️  Host agent not reachable: %s", health.get("error"))
        logger.warning("   Start it: python host-agent/host_agent.py on Windows")


async def main():
    await startup()

    if SERVER_MODE == "sse":
        logger.info("Starting in SSE mode on port %d...", SSE_PORT)
        await mcp.run_sse_async(host="0.0.0.0", port=SSE_PORT)
    elif SERVER_MODE == "http":
        logger.info("Starting in Streamable HTTP mode on port %d...", SSE_PORT)
        await mcp.run_streamable_http_async(host="0.0.0.0", port=SSE_PORT)
    else:
        logger.info("Starting in stdio mode...")
        await mcp.run_stdio_async()


if __name__ == "__main__":
    asyncio.run(main())