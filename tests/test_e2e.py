#!/usr/bin/env python3
"""
Full end-to-end test of the StealthO Host Bridge MCP server.
Tests: connectivity, tool listing, Docker commands, host commands.
"""

import asyncio
import json
import sys

from mcp import ClientSession, StdioServerParameters, stdio_client


async def run_test(name: str, session: ClientSession, tool: str, args: dict) -> dict:
    """Run a tool and return parsed result."""
    print(f"\n  🔍 Testing: {name}")
    print(f"     Tool: {tool}({args})")
    try:
        result = await session.call_tool(tool, args)
        text = result.content[0].text if result.content else "{}"
        parsed = json.loads(text)
        status = "✅" if "error" not in parsed or not parsed.get("error") or "not found" in parsed.get("error", "") else "⚠️"
        print(f"     {status} Result: {json.dumps(parsed, indent=2)[:500]}")
        return parsed
    except Exception as e:
        print(f"     ❌ Error: {e}")
        return {"error": str(e)}


async def main():
    server_params = StdioServerParameters(
        command="docker",
        args=[
            "run", "-i", "--rm",
            "-e", "LOG_LEVEL=INFO",
            "-e", "HOST_AGENT_URL=http://host.docker.internal:8912",
            "-v", "/var/run/docker.sock:/var/run/docker.sock",
            "stealtho/host-bridge-mcp:latest",
        ],
    )

    print("=" * 70)
    print("  StealthO Host Bridge — End-to-End Test Suite")
    print("=" * 70)

    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            # 1. List tools
            print("\n📋 Step 1: List Tools")
            result = await session.list_tools()
            tools = result.tools
            print(f"   ✅ Connected — {len(tools)} tools available")
            for t in tools:
                params = list(t.inputSchema.get("properties", {}).keys())
                print(f"      └ {t.name} ({', '.join(params)})")

            # 2. stealtho_help
            print("\n📋 Step 2: stealtho_help")
            help_result = await session.call_tool("stealtho_help", {})
            help_text = help_result.content[0].text if help_result.content else ""
            lines = help_text.strip().split("\n")
            print(f"   ✅ Returns {len(lines)} lines of documentation")

            # 3. docker_ps (inside container via Docker socket)
            print("\n📋 Step 3: Docker commands (in-container)")
            ps = await run_test("List containers", session, "docker_ps", {"all_containers": True})
            if "exit_code" in ps:
                print(f"      Docker works! Found containers")
            else:
                print(f"      May have no containers running: {ps.get('error', 'ok')}")

            # 4. docker_images
            await run_test("List images", session, "docker_images", {})

            # 5. host_shell — execute real command on Windows host
            print("\n📋 Step 4: Host shell commands (via host agent)")
            host_test = await run_test(
                "Host whoami",
                session,
                "host_shell",
                {"command": "whoami", "timeout": 10},
            )
            print(f"      (Host agent should return Windows username)")

            # 6. host_shell with git
            host_git = await run_test(
                "Host git version",
                session,
                "host_shell",
                {"command": "git --version", "timeout": 10},
            )
            print(f"      (Git should be available)")

            # 7. host_read_file
            await run_test(
                "Read local file",
                session,
                "host_read_file",
                {"path": __file__, "limit": 5},
            )

            # 8. host_stat
            await run_test(
                "File stat",
                session,
                "host_stat",
                {"path": __file__},
            )

            # 9. host_list_dir
            await run_test(
                "List directory",
                session,
                "host_list_dir",
                {"path": "."},
            )

            # 10. git_status (outside any repo, should show error)
            await run_test(
                "Git status (outside repo - expect error)",
                session,
                "git_status",
                {},
            )

            # 11. stealtho_help via docker
            print("\n📋 Step 5: Docker inspect on our own container")
            await run_test(
                "Docker inspect bridge",
                session,
                "docker_inspect",
                {"target": "stealtho-host-bridge"},
            )

    print("\n" + "=" * 70)
    print("  🎯 End-to-End Test Complete")
    print("=" * 70)


if __name__ == "__main__":
    asyncio.run(main())