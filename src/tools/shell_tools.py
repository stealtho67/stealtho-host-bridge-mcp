"""Shell execution tools — run commands via host agent or locally."""

import asyncio
import json
import logging
import subprocess
from typing import Any

from src.registry import register_tool
from src.host_bridge import call_host_agent

logger = logging.getLogger("stealtho-host-bridge.tools.shell")


async def _handle_shell_exec(
    command: str,
    workdir: str | None = None,
    timeout: int = 30,
    use_host: bool = True,
) -> str:
    """Execute a shell command either via host agent or locally in-container."""
    if use_host:
        return await call_host_agent(
            endpoint="/execute",
            payload={
                "command": command,
                "workdir": workdir,
                "timeout": timeout,
            },
        )

    # Local fallback — runs inside container (limited)
    try:
        proc = await asyncio.create_subprocess_shell(
            command,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=workdir,
        )
        stdout, stderr = await asyncio.wait_for(
            proc.communicate(), timeout=timeout
        )
        return json.dumps({
            "exit_code": proc.returncode,
            "stdout": stdout.decode("utf-8", errors="replace"),
            "stderr": stderr.decode("utf-8", errors="replace"),
        })
    except asyncio.TimeoutError:
        return json.dumps({"error": f"Command timed out after {timeout}s"})
    except Exception as e:
        return json.dumps({"error": str(e)})


def register_tools():
    """Register shell execution tools."""

    register_tool(
        name="host_shell",
        description="Execute any shell command on the HOST machine (Windows). "
                    "Runs via PowerShell. Returns stdout, stderr, and exit code. "
                    "Use this for: running scripts, managing files, starting processes, "
                    "any command that needs real host access.",
        input_schema={
            "type": "object",
            "properties": {
                "command": {
                    "type": "string",
                    "description": "The shell command to execute (PowerShell or cmd syntax)",
                },
                "workdir": {
                    "type": "string",
                    "description": "Working directory for the command (optional)",
                },
                "timeout": {
                    "type": "integer",
                    "description": "Max execution time in seconds (default: 30, max: 300)",
                    "default": 30,
                },
            },
            "required": ["command"],
        },
        handler=_handle_shell_exec,
    )

    register_tool(
        name="host_shell_powershell",
        description="Execute a PowerShell command on the HOST machine. "
                    "Full PowerShell 5.1+/7+ access. Use for: system administration, "
                    "COM objects, .NET interop, registry access, WMI queries.",
        input_schema={
            "type": "object",
            "properties": {
                "script": {
                    "type": "string",
                    "description": "PowerShell script to execute",
                },
                "timeout": {
                    "type": "integer",
                    "description": "Max execution time in seconds (default: 30, max: 300)",
                    "default": 30,
                },
            },
            "required": ["script"],
        },
        handler=_handle_host_powershell,
    )


async def _handle_host_powershell(
    script: str,
    timeout: int = 30,
) -> str:
    """Execute a PowerShell command on the host."""
    return await call_host_agent(
        endpoint="/execute/powershell",
        payload={
            "script": script,
            "timeout": timeout,
        },
    )