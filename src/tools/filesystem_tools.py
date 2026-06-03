"""Filesystem tools — read/write/search files on the host."""

import json
import logging

from src.registry import register_tool
from src.host_bridge import call_host_agent

logger = logging.getLogger("stealtho-host-bridge.tools.filesystem")


async def _handle_read_file(path: str, offset: int = 1, limit: int = 500) -> str:
    """Read a file from the host."""
    return await call_host_agent(
        endpoint="/fs/read",
        payload={
            "path": path,
            "offset": offset,
            "limit": limit,
        },
    )


async def _handle_write_file(path: str, content: str) -> str:
    """Write content to a file on the host."""
    return await call_host_agent(
        endpoint="/fs/write",
        payload={
            "path": path,
            "content": content,
        },
    )


async def _handle_search_files(
    pattern: str,
    path: str = ".",
    file_glob: str | None = None,
    target: str = "content",
    limit: int = 50,
) -> str:
    """Search files on the host."""
    return await call_host_agent(
        endpoint="/fs/search",
        payload={
            "pattern": pattern,
            "path": path,
            "file_glob": file_glob,
            "target": target,
            "limit": limit,
        },
    )


async def _handle_list_dir(path: str = ".") -> str:
    """List directory contents on the host."""
    return await call_host_agent(
        endpoint="/fs/list",
        payload={"path": path},
    )


async def _handle_make_dir(path: str) -> str:
    """Create a directory on the host."""
    return await call_host_agent(
        endpoint="/fs/mkdir",
        payload={"path": path},
    )


async def _handle_delete(path: str, recursive: bool = False) -> str:
    """Delete a file or directory on the host."""
    return await call_host_agent(
        endpoint="/fs/delete",
        payload={
            "path": path,
            "recursive": recursive,
        },
    )


async def _handle_copy(src: str, dst: str) -> str:
    """Copy a file or directory on the host."""
    return await call_host_agent(
        endpoint="/fs/copy",
        payload={
            "source": src,
            "destination": dst,
        },
    )


async def _handle_move(src: str, dst: str) -> str:
    """Move a file or directory on the host."""
    return await call_host_agent(
        endpoint="/fs/move",
        payload={
            "source": src,
            "destination": dst,
        },
    )


async def _handle_stat(path: str) -> str:
    """Get file/directory metadata on the host."""
    return await call_host_agent(
        endpoint="/fs/stat",
        payload={"path": path},
    )


def register_tools():
    """Register filesystem tools."""

    register_tool(
        name="host_read_file",
        description="Read a file from the HOST filesystem with line numbers. "
                    "Use offset and limit for pagination.",
        input_schema={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Absolute path to the file on the host",
                },
                "offset": {
                    "type": "integer",
                    "description": "Starting line number (1-indexed, default: 1)",
                    "default": 1,
                },
                "limit": {
                    "type": "integer",
                    "description": "Max lines to return (default: 500, max: 2000)",
                    "default": 500,
                },
            },
            "required": ["path"],
        },
        handler=_handle_read_file,
    )

    register_tool(
        name="host_write_file",
        description="Write or overwrite a file on the HOST filesystem. "
                    "Creates parent directories automatically.",
        input_schema={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Absolute path to the file on the host",
                },
                "content": {
                    "type": "string",
                    "description": "Full content to write to the file",
                },
            },
            "required": ["path", "content"],
        },
        handler=_handle_write_file,
    )

    register_tool(
        name="host_search_files",
        description="Search file contents or find files by name on the HOST. "
                    "target='content' for grep-style, target='files' for find-by-name.",
        input_schema={
            "type": "object",
            "properties": {
                "pattern": {
                    "type": "string",
                    "description": "Regex pattern (content search) or glob (file search)",
                },
                "path": {
                    "type": "string",
                    "description": "Directory to search in (default: current dir)",
                    "default": ".",
                },
                "file_glob": {
                    "type": "string",
                    "description": "Filter by file pattern in content mode (e.g., '*.py')",
                },
                "target": {
                    "type": "string",
                    "description": "'content' to search inside files, 'files' to find by name",
                    "default": "content",
                    "enum": ["content", "files"],
                },
                "limit": {
                    "type": "integer",
                    "description": "Max results (default: 50)",
                    "default": 50,
                },
            },
            "required": ["pattern"],
        },
        handler=_handle_search_files,
    )

    register_tool(
        name="host_list_dir",
        description="List directory contents on the HOST filesystem.",
        input_schema={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Directory path to list (default: current dir)",
                    "default": ".",
                },
            },
        },
        handler=_handle_list_dir,
    )

    register_tool(
        name="host_mkdir",
        description="Create a directory on the HOST filesystem (mkdir -p equivalent).",
        input_schema={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Directory path to create",
                },
            },
            "required": ["path"],
        },
        handler=_handle_make_dir,
    )

    register_tool(
        name="host_delete",
        description="Delete a file or directory from the HOST.",
        input_schema={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path to delete",
                },
                "recursive": {
                    "type": "boolean",
                    "description": "Delete directories recursively (default: false)",
                    "default": False,
                },
            },
            "required": ["path"],
        },
        handler=_handle_delete,
    )

    register_tool(
        name="host_copy",
        description="Copy a file or directory on the HOST.",
        input_schema={
            "type": "object",
            "properties": {
                "source": {
                    "type": "string",
                    "description": "Source path",
                },
                "destination": {
                    "type": "string",
                    "description": "Destination path",
                },
            },
            "required": ["source", "destination"],
        },
        handler=_handle_copy,
    )

    register_tool(
        name="host_move",
        description="Move/rename a file or directory on the HOST.",
        input_schema={
            "type": "object",
            "properties": {
                "source": {
                    "type": "string",
                    "description": "Source path",
                },
                "destination": {
                    "type": "string",
                    "description": "Destination path",
                },
            },
            "required": ["source", "destination"],
        },
        handler=_handle_move,
    )

    register_tool(
        name="host_stat",
        description="Get file/directory metadata on the HOST (size, modified time, type).",
        input_schema={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path to stat",
                },
            },
            "required": ["path"],
        },
        handler=_handle_stat,
    )