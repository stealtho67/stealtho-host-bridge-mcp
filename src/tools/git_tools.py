"""Git operation tools — execute git commands on the host."""

import json
import logging

from src.registry import register_tool
from src.host_bridge import call_host_agent

logger = logging.getLogger("stealtho-host-bridge.tools.git")


async def _handle_git(
    args: list[str],
    repo_path: str | None = None,
    timeout: int = 30,
) -> str:
    """Execute a git command on the host."""
    return await call_host_agent(
        endpoint="/git",
        payload={
            "args": args,
            "repo_path": repo_path,
            "timeout": timeout,
        },
    )


async def _handle_git_status(repo_path: str | None = None) -> str:
    """Get git status."""
    return await call_host_agent(
        endpoint="/git",
        payload={
            "args": ["status", "--short"],
            "repo_path": repo_path,
        },
    )


async def _handle_git_log(
    repo_path: str | None = None,
    max_count: int = 10,
    branch: str | None = None,
) -> str:
    """Get git log."""
    args = ["log", f"--max-count={max_count}", "--oneline", "--decorate"]
    if branch:
        args.append(branch)
    return await call_host_agent(
        endpoint="/git",
        payload={
            "args": args,
            "repo_path": repo_path,
        },
    )


async def _handle_git_diff(
    repo_path: str | None = None,
    target: str = "HEAD",
    staged: bool = False,
) -> str:
    """Get git diff."""
    args = ["diff"]
    if staged:
        args.append("--cached")
    args.append(target)
    return await call_host_agent(
        endpoint="/git",
        payload={
            "args": args,
            "repo_path": repo_path,
        },
    )


async def _handle_git_commit(
    repo_path: str,
    message: str,
    add_all: bool = True,
) -> str:
    """Create a git commit."""
    args = []
    if add_all:
        args.extend(["add", "-A"])
    args.extend(["commit", "-m", message])
    return await call_host_agent(
        endpoint="/git",
        payload={
            "args": args,
            "repo_path": repo_path,
        },
    )


async def _handle_git_push(
    repo_path: str,
    remote: str = "origin",
    branch: str | None = None,
    force: bool = False,
) -> str:
    """Push to remote."""
    args = ["push", remote]
    if branch:
        args.append(branch)
    if force:
        args.append("--force")
    return await call_host_agent(
        endpoint="/git",
        payload={
            "args": args,
            "repo_path": repo_path,
        },
    )


async def _handle_git_branch(
    repo_path: str | None = None,
    all_branches: bool = False,
) -> str:
    """List branches."""
    args = ["branch"]
    if all_branches:
        args.append("-a")
    return await call_host_agent(
        endpoint="/git",
        payload={
            "args": args,
            "repo_path": repo_path,
        },
    )


async def _handle_git_clone(
    url: str,
    target_dir: str,
    branch: str | None = None,
    depth: int | None = None,
) -> str:
    """Clone a repository."""
    args = ["clone", url, target_dir]
    if branch:
        args.extend(["-b", branch])
    if depth:
        args.extend(["--depth", str(depth)])
    return await call_host_agent(
        endpoint="/git",
        payload={
            "args": args,
            "repo_path": None,
        },
    )


def register_tools():
    """Register git tools."""

    register_tool(
        name="git_run",
        description="Execute arbitrary git command on the HOST machine. "
                    "Pass git arguments as an array. Example: ['log', '--oneline', '-5']",
        input_schema={
            "type": "object",
            "properties": {
                "args": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Git arguments/commands to run",
                },
                "repo_path": {
                    "type": "string",
                    "description": "Path to git repository (optional, uses current dir)",
                },
                "timeout": {
                    "type": "integer",
                    "description": "Max execution time in seconds (default: 30)",
                    "default": 30,
                },
            },
            "required": ["args"],
        },
        handler=_handle_git,
    )

    register_tool(
        name="git_status",
        description="Show git working tree status (short format).",
        input_schema={
            "type": "object",
            "properties": {
                "repo_path": {
                    "type": "string",
                    "description": "Path to git repository (optional)",
                },
            },
        },
        handler=_handle_git_status,
    )

    register_tool(
        name="git_log",
        description="Show git commit log (oneline format).",
        input_schema={
            "type": "object",
            "properties": {
                "repo_path": {
                    "type": "string",
                    "description": "Path to git repository (optional)",
                },
                "max_count": {
                    "type": "integer",
                    "description": "Max commits to show (default: 10)",
                    "default": 10,
                },
                "branch": {
                    "type": "string",
                    "description": "Branch name to show log for (optional)",
                },
            },
        },
        handler=_handle_git_log,
    )

    register_tool(
        name="git_diff",
        description="Show git diff against a reference.",
        input_schema={
            "type": "object",
            "properties": {
                "repo_path": {
                    "type": "string",
                    "description": "Path to git repository (optional)",
                },
                "target": {
                    "type": "string",
                    "description": "Target ref to diff against (default: HEAD)",
                    "default": "HEAD",
                },
                "staged": {
                    "type": "boolean",
                    "description": "Show staged changes only (default: false)",
                    "default": False,
                },
            },
        },
        handler=_handle_git_diff,
    )

    register_tool(
        name="git_commit",
        description="Stage all changes and create a commit.",
        input_schema={
            "type": "object",
            "properties": {
                "repo_path": {
                    "type": "string",
                    "description": "Path to git repository (required)",
                },
                "message": {
                    "type": "string",
                    "description": "Commit message",
                },
                "add_all": {
                    "type": "boolean",
                    "description": "Auto-stage all changes (default: true)",
                    "default": True,
                },
            },
            "required": ["repo_path", "message"],
        },
        handler=_handle_git_commit,
    )

    register_tool(
        name="git_push",
        description="Push commits to a remote repository.",
        input_schema={
            "type": "object",
            "properties": {
                "repo_path": {
                    "type": "string",
                    "description": "Path to git repository (required)",
                },
                "remote": {
                    "type": "string",
                    "description": "Remote name (default: origin)",
                    "default": "origin",
                },
                "branch": {
                    "type": "string",
                    "description": "Branch to push (optional, uses current)",
                },
                "force": {
                    "type": "boolean",
                    "description": "Force push (default: false)",
                    "default": False,
                },
            },
            "required": ["repo_path"],
        },
        handler=_handle_git_push,
    )

    register_tool(
        name="git_branch",
        description="List git branches.",
        input_schema={
            "type": "object",
            "properties": {
                "repo_path": {
                    "type": "string",
                    "description": "Path to git repository (optional)",
                },
                "all_branches": {
                    "type": "boolean",
                    "description": "Include remote branches (default: false)",
                    "default": False,
                },
            },
        },
        handler=_handle_git_branch,
    )

    register_tool(
        name="git_clone",
        description="Clone a git repository to a local path.",
        input_schema={
            "type": "object",
            "properties": {
                "url": {
                    "type": "string",
                    "description": "Git repository URL",
                },
                "target_dir": {
                    "type": "string",
                    "description": "Local directory to clone into",
                },
                "branch": {
                    "type": "string",
                    "description": "Branch to clone (optional)",
                },
                "depth": {
                    "type": "integer",
                    "description": "Shallow clone depth (optional)",
                },
            },
            "required": ["url", "target_dir"],
        },
        handler=_handle_git_clone,
    )