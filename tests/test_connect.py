#!/usr/bin/env python3
"""Test the StealthO Host Bridge MCP server connectivity and tool listing."""

import asyncio
import sys
import json

from mcp import ClientSession, StdioServerParameters, stdio_client


async def test_server():
    """Connect to the MCP server and list tools."""
    server_params = StdioServerParameters(
        command="docker",
        args=[
            "run", "-i", "--rm",
            "-e", "LOG_LEVEL=INFO",
            "-e", "HOST_AGENT_URL=http://localhost:9999",
            "stealtho/host-bridge-mcp:latest",
        ],
    )

    print("🔌 Connecting to StealthO Host Bridge MCP server...")
    print(f"   Command: docker run {' '.join(server_params.args)}")
    print()

    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            # List tools
            result = await session.list_tools()
            tools = result.tools

            print(f"✅ Connected! Server loaded {len(tools)} tools:")
            print()

            for tool in tools:
                desc = (tool.description or "No description")[:100]
                params = list(tool.inputSchema.get("properties", {}).keys())
                print(f"  📌 {tool.name}")
                print(f"     {desc}")
                if params:
                    print(f"     Params: {', '.join(params)}")
                print()

            print(f"Total: {len(tools)} tools registered")

            # Test a specific tool if available
            tool_names = [t.name for t in tools]
            if "docker_ps" in tool_names:
                print()
                print("🔍 Testing docker_ps tool...")
                ps_result = await session.call_tool("docker_ps", {})
                print(f"   Result: {ps_result.content[0].text[:500] if ps_result.content else 'empty'}")

    print()
    print("✅ Test complete!")


if __name__ == "__main__":
    asyncio.run(test_server())