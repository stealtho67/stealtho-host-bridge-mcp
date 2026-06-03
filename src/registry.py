"""Dynamic tool registry — discovers and loads tool plugins from src/tools/."""

import importlib
import logging
import pkgutil
from pathlib import Path
from typing import Any, Callable

logger = logging.getLogger("stealtho-host-bridge.registry")

_tool_entries: dict[str, dict] = {}  # name -> {handler, input_schema, description}


def discover_tools():
    """Discover and load all tool modules from src/tools/."""
    global _tool_entries

    tools_pkg_path = Path(__file__).resolve().parent / "tools"
    if not tools_pkg_path.exists():
        logger.warning("Tools directory not found: %s", tools_pkg_path)
        return

    # Walk all .py files in tools/
    for importer, modname, ispkg in pkgutil.iter_modules(
        [str(tools_pkg_path)]
    ):
        if modname.startswith("_"):
            continue
        try:
            module = importlib.import_module(f"src.tools.{modname}")
            if hasattr(module, "register_tools"):
                module.register_tools()
                logger.info("Loaded tool module: %s", modname)
            else:
                logger.debug("Tool module %s has no register_tools()", modname)
        except Exception as e:
            logger.error("Failed to load tool module %s: %s", modname, e, exc_info=True)


def register_tool(
    name: str,
    description: str,
    input_schema: dict[str, Any],
    handler: Callable,
):
    """Register a single tool with the registry."""
    if name in _tool_entries:
        logger.warning("Tool '%s' already registered — skipping duplicate", name)
        return

    # Attach metadata to the handler so the server can read it
    handler._input_schema = input_schema
    handler._description = description

    _tool_entries[name] = {
        "handler": handler,
        "input_schema": input_schema,
        "description": description,
    }
    logger.debug("Registered tool: %s", name)


def get_handler(name: str) -> Callable | None:
    """Get the handler for a given tool name."""
    entry = _tool_entries.get(name)
    return entry["handler"] if entry else None


def get_input_schema(name: str) -> dict | None:
    """Get input schema for a tool."""
    entry = _tool_entries.get(name)
    return entry["input_schema"] if entry else None


def get_description(name: str) -> str | None:
    """Get description for a tool."""
    entry = _tool_entries.get(name)
    return entry["description"] if entry else None


def registered_tools() -> list[str]:
    """Get list of registered tool names."""
    return list(_tool_entries.keys())


def registered_entries() -> dict[str, dict]:
    """Get all registered tool entries with metadata."""
    return {
        name: {
            "description": entry["description"],
            "input_schema": entry["input_schema"],
        }
        for name, entry in _tool_entries.items()
    }