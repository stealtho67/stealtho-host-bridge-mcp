"""Configuration for the StealthO Host Bridge MCP server."""

import os

# Host agent connection
HOST_AGENT_URL = os.environ.get(
    "HOST_AGENT_URL",
    "http://host.docker.internal:8912"  # Docker→host bridge
)
HOST_AGENT_TIMEOUT = int(os.environ.get("HOST_AGENT_TIMEOUT", "30"))

# Allowed command prefixes (security filter)
ALLOWED_COMMAND_PREFIXES = os.environ.get(
    "ALLOWED_COMMAND_PREFIXES",
    "git,powershell,pwsh,cmd,dir,ls,cd,pwd,node,npm,dotnet,gh,curl,wget,type,cat,echo,copy,move,del,rm,mkdir,whoami,hostname,ipconfig,netstat,Get-,Invoke-,Select-"
).split(",")

# Maximum command length
MAX_COMMAND_LENGTH = int(os.environ.get("MAX_COMMAND_LENGTH", "10000"))

# Workspace root (mounted volume)
WORKSPACE_ROOT = os.environ.get("WORKSPACE_ROOT", "/workspace")

# Allowed workspace paths for filesystem tools
ALLOWED_FS_PATHS = [
    WORKSPACE_ROOT,
    os.environ.get("AI_WORKSPACE", "/c/AI-Agent-Workspace"),
]

# Server mode
SERVER_MODE = os.environ.get("SERVER_MODE", "stdio")  # stdio or sse
SSE_PORT = int(os.environ.get("SSE_PORT", "8910"))

# Logging
LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO")