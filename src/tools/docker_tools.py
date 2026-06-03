"""Docker control tools — manage Docker containers from within the container.
These run natively in-container since the Docker socket is mounted."""

import asyncio
import json
import logging

from src.registry import register_tool

logger = logging.getLogger("stealtho-host-bridge.tools.docker")

DOCKER_BIN = "/usr/bin/docker"


async def _run_docker(args: list[str]) -> str:
    """Run a docker command and return output."""
    try:
        proc = await asyncio.create_subprocess_exec(
            DOCKER_BIN,
            *args,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=60)
        return json.dumps({
            "exit_code": proc.returncode,
            "stdout": stdout.decode("utf-8", errors="replace"),
            "stderr": stderr.decode("utf-8", errors="replace"),
        })
    except asyncio.TimeoutError:
        return json.dumps({"error": "Docker command timed out"})
    except FileNotFoundError:
        return json.dumps({"error": "Docker binary not found in container"})
    except Exception as e:
        return json.dumps({"error": str(e)})


async def _handle_docker_ps(all_containers: bool = False) -> str:
    """List Docker containers."""
    args = ["ps"]
    if all_containers:
        args.append("-a")
    args.extend(["--format", "{{.ID}}\t{{.Image}}\t{{.Status}}\t{{.Names}}"])
    return await _run_docker(args)


async def _handle_docker_images() -> str:
    """List Docker images."""
    return await _run_docker([
        "images", "--format", "{{.Repository}}:{{.Tag}}\t{{.ID}}\t{{.Size}}"
    ])


async def _handle_docker_logs(
    container: str,
    tail: int = 50,
    follow: bool = False,
) -> str:
    """Get container logs."""
    args = ["logs", f"--tail={tail}"]
    if follow:
        args.append("--follow")
    args.append(container)
    return await _run_docker(args)


async def _handle_docker_start(container: str) -> str:
    """Start a container."""
    return await _run_docker(["start", container])


async def _handle_docker_stop(container: str) -> str:
    """Stop a container."""
    return await _run_docker(["stop", container])


async def _handle_docker_restart(container: str) -> str:
    """Restart a container."""
    return await _run_docker(["restart", container])


async def _handle_docker_exec(
    container: str,
    command: list[str],
) -> str:
    """Execute a command in a running container."""
    return await _run_docker(["exec", container] + command)


async def _handle_docker_inspect(target: str) -> str:
    """Inspect a container or image."""
    return await _run_docker(["inspect", target])


async def _handle_docker_run(
    image: str,
    command: list[str] | None = None,
    rm: bool = True,
) -> str:
    """Run a Docker container."""
    args = ["run"]
    if rm:
        args.append("--rm")
    args.append(image)
    if command:
        args.extend(command)
    return await _run_docker(args)


def register_tools():
    """Register Docker control tools."""

    register_tool(
        name="docker_ps",
        description="List Docker containers on the host. "
                    "Uses the mounted Docker socket for real container visibility.",
        input_schema={
            "type": "object",
            "properties": {
                "all_containers": {
                    "type": "boolean",
                    "description": "Include stopped containers (default: false)",
                    "default": False,
                },
            },
        },
        handler=_handle_docker_ps,
    )

    register_tool(
        name="docker_images",
        description="List available Docker images.",
        input_schema={
            "type": "object",
            "properties": {},
        },
        handler=_handle_docker_images,
    )

    register_tool(
        name="docker_logs",
        description="Get logs from a running container.",
        input_schema={
            "type": "object",
            "properties": {
                "container": {
                    "type": "string",
                    "description": "Container name or ID",
                },
                "tail": {
                    "type": "integer",
                    "description": "Number of lines to show from the end (default: 50)",
                    "default": 50,
                },
                "follow": {
                    "type": "boolean",
                    "description": "Follow log output (default: false)",
                    "default": False,
                },
            },
            "required": ["container"],
        },
        handler=_handle_docker_logs,
    )

    register_tool(
        name="docker_start",
        description="Start a stopped Docker container.",
        input_schema={
            "type": "object",
            "properties": {
                "container": {
                    "type": "string",
                    "description": "Container name or ID",
                },
            },
            "required": ["container"],
        },
        handler=_handle_docker_start,
    )

    register_tool(
        name="docker_stop",
        description="Stop a running Docker container.",
        input_schema={
            "type": "object",
            "properties": {
                "container": {
                    "type": "string",
                    "description": "Container name or ID",
                },
            },
            "required": ["container"],
        },
        handler=_handle_docker_stop,
    )

    register_tool(
        name="docker_restart",
        description="Restart a Docker container.",
        input_schema={
            "type": "object",
            "properties": {
                "container": {
                    "type": "string",
                    "description": "Container name or ID",
                },
            },
            "required": ["container"],
        },
        handler=_handle_docker_restart,
    )

    register_tool(
        name="docker_exec",
        description="Execute a command inside a running container.",
        input_schema={
            "type": "object",
            "properties": {
                "container": {
                    "type": "string",
                    "description": "Container name or ID",
                },
                "command": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Command and arguments to execute",
                },
            },
            "required": ["container", "command"],
        },
        handler=_handle_docker_exec,
    )

    register_tool(
        name="docker_inspect",
        description="Inspect a Docker container or image (full JSON metadata).",
        input_schema={
            "type": "object",
            "properties": {
                "target": {
                    "type": "string",
                    "description": "Container name/ID or image name to inspect",
                },
            },
            "required": ["target"],
        },
        handler=_handle_docker_inspect,
    )

    register_tool(
        name="docker_run",
        description="Run a new Docker container (one-shot).",
        input_schema={
            "type": "object",
            "properties": {
                "image": {
                    "type": "string",
                    "description": "Docker image to run",
                },
                "command": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Command to execute in the container (optional)",
                },
                "rm": {
                    "type": "boolean",
                    "description": "Auto-remove container after exit (default: true)",
                    "default": True,
                },
            },
            "required": ["image"],
        },
        handler=_handle_docker_run,
    )