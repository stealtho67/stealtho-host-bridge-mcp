<div align="center">

# StealthO Host Bridge — MCP Server

**Execute real Windows commands from any MCP-compatible AI agent — via a Docker-isolated, plugin-extensible MCP server.**

[![MIT License](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Docker](https://img.shields.io/badge/docker-ready-2496ED?logo=docker)](https://hub.docker.com/r/stealtho/host-bridge-mcp)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python)](https://python.org)
[![MCP](https://img.shields.io/badge/MCP-compatible-FF6B35)](https://modelcontextprotocol.io)

</div>

---

## Overview

The **StealthO Host Bridge** is an open-source [Model Context Protocol (MCP)](https://modelcontextprotocol.io) server that bridges the gap between Docker-isolated AI agents and your native Windows environment. It replaces unreliable agent handoffs with a clean, structured protocol.

- 🐳 **MCP Server** runs inside Docker with zero host dependencies
- 🪟 **Host Agent** runs on your Windows machine, executing real commands
- 🔧 **Plugin system** — drop a `.py` file into `src/tools/` to add new tools
- 🔌 **Dual transport** — stdio (CLI agents) and SSE (network agents)
- 📦 **29+ built-in tools** — shell, git, filesystem, Docker, and process management

---

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│  Docker Container (stealtho/host-bridge-mcp)             │
│                                                          │
│  ┌─────────────────────────────────────────────────┐    │
│  │  MCP Server (FastMCP)                           │    │
│  │  • 29+ tools with JSON Schema                   │    │
│  │  • Dynamic plugin loader (drop .py into tools/) │    │
│  │  • stdio mode (CLI agents)                      │    │
│  │  • SSE mode (port 8910, network agents)         │    │
│  └──────────┬──────────────────────────────────────┘    │
│             │                                            │
│  ┌──────────▼──────────┐   ┌─────────────────────────┐  │
│  │ Docker socket        │   │ HTTP → host.docker.int. │  │
│  │ (in-container tools) │   │ (host agent proxy)      │  │
│  └─────────────────────┘   └───────────┬─────────────┘  │
└─────────────────────────────────────────┼───────────────┘
                                          │
                             ┌────────────▼──────────────┐
                             │  Host Agent (Windows)      │
                             │  • Executes real commands  │
                             │  • Git on Windows          │
                             │  • Filesystem operations   │
                             │  • PowerShell/cmd          │
                             │  • Process management      │
                             └───────────────────────────┘
```

---

## Quick Start

### Prerequisites

- Docker Desktop (or any Docker runtime)
- Python 3.11+ on your Windows host
- An MCP-compatible agent (Claude Code, Hermes, OpenCode, Codex, Cursor, etc.)

### 1. Start the Host Agent (Windows)

```batch
cd stealtho-host-bridge-mcp
start-host-agent.bat
```

Or manually:

```bash
python host-agent\host_agent.py --port 8912
```

The host agent starts an HTTP API on `localhost:8912` that the Docker container uses to execute commands on your Windows machine.

### 2. Start the MCP Server (Docker)

```bash
docker run -i --rm \
  -e HOST_AGENT_URL=http://host.docker.internal:8912 \
  -v /var/run/docker.sock:/var/run/docker.sock \
  stealtho/host-bridge-mcp:latest
```

Or build locally:

```bash
docker build -t stealtho/host-bridge-mcp .
docker run -i --rm -e HOST_AGENT_URL=http://host.docker.internal:8912 stealtho/host-bridge-mcp
```

### 3. Connect any MCP Agent

Connect your MCP-compatible agent using one of these transports:

#### stdio
```json
{
  "mcpServers": {
    "stealtho-host-bridge": {
      "command": "docker",
      "args": ["run", "-i", "--rm", "-e", "HOST_AGENT_URL=http://host.docker.internal:8912", "stealtho/host-bridge-mcp:latest"]
    }
  }
}
```

#### SSE
```
http://localhost:8910/sse
```

---

## Available Tools (29+)

### Host Shell — executes on YOUR Windows machine

| Tool | Description |
|------|-------------|
| `host_shell` | Execute any shell command on Windows |
| `host_shell_powershell` | Execute PowerShell script on Windows |

### Host Git — runs git on YOUR machine

| Tool | Description |
|------|-------------|
| `git_run` | Arbitrary git command |
| `git_status` | Working tree status |
| `git_log` | Commit log |
| `git_diff` | Show diff |
| `git_commit` | Stage + commit |
| `git_push` | Push to remote |
| `git_branch` | List branches |
| `git_clone` | Clone repository |

### Host Filesystem — reads/writes YOUR files

| Tool | Description |
|------|-------------|
| `host_read_file` | Read file with pagination |
| `host_write_file` | Write / overwrite file |
| `host_search_files` | Grep or find files |
| `host_list_dir` | List directory contents |
| `host_mkdir` | Create directory (mkdir -p) |
| `host_delete` | Delete file or directory |
| `host_copy` | Copy file or directory |
| `host_move` | Move / rename file or directory |
| `host_stat` | Get file metadata |

### Docker — in-container, via mounted socket

| Tool | Description |
|------|-------------|
| `docker_ps` | List containers |
| `docker_images` | List images |
| `docker_logs` | Container logs |
| `docker_start` | Start a container |
| `docker_stop` | Stop a container |
| `docker_restart` | Restart a container |
| `docker_exec` | Execute command in container |
| `docker_inspect` | Full container metadata |
| `docker_run` | One-shot container run |

---

## Adding a New Tool

The plugin system makes adding tools trivially easy:

1. **Create** a file in `src/tools/your_tools.py`
2. **Export** a `register_tools()` function
3. **Call** `register_tool(name, description, input_schema, handler)` from the registry

**Example:**

```python
from src.registry import register_tool

async def my_handler(url: str) -> str:
    import httpx
    async with httpx.AsyncClient() as client:
        r = await client.get(url)
        return r.text

def register_tools():
    register_tool(
        name="fetch_url",
        description="Fetch a URL and return its content",
        input_schema={
            "type": "object",
            "properties": {
                "url": {
                    "type": "string",
                    "description": "URL to fetch",
                },
            },
            "required": ["url"],
        },
        handler=my_handler,
    )
```

That's it! The tool is automatically discoverable and registered on next container start — no configuration files to edit, no imports to add.

---

## Connect any MCP Agent

The StealthO Host Bridge is compatible with **any** MCP-compatible agent, including:

| Agent | stdio | SSE | Notes |
|-------|-------|-----|-------|
| **Claude Code** | ✅ | ✅ | Native MCP support |
| **Hermes** | ✅ | ✅ | Full tool compatibility |
| **OpenCode** | ✅ | ✅ | Stdio recommended |
| **Codex CLI** | ✅ | ❌ | Stdio only |
| **Cursor** | ❌ | ✅ | SSE via port 8910 |
| **Continue.dev** | ❌ | ✅ | SSE via port 8910 |
| **Custom agents** | ✅ | ✅ | Build your own with any MCP SDK |

### Client Configuration

Connect through your agent's MCP configuration:

**Claude Code / Hermes (CLI)**
```bash
claude mcp add stealtho-host-bridge -- docker run -i --rm \
  -e HOST_AGENT_URL=http://host.docker.internal:8912 \
  stealtho/host-bridge-mcp:latest
```

**Cursor / Continue.dev (SSE)**
```json
{
  "mcpServers": {
    "stealtho-host-bridge": {
      "url": "http://localhost:8910/sse"
    }
  }
}
```

---

## Host Agent API

The Windows host agent exposes a RESTful API for the Docker container to proxy commands through:

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/health` | GET | Health check |
| `/info` | GET | System information |
| `/execute` | POST | Run shell command |
| `/execute/powershell` | POST | Run PowerShell script |
| `/git` | POST | Run git command |
| `/fs/read` | POST | Read file |
| `/fs/write` | POST | Write file |
| `/fs/search` | POST | Search files |
| `/fs/list` | POST | List directory |
| `/fs/mkdir` | POST | Create directory |
| `/fs/delete` | POST | Delete file/dir |
| `/fs/copy` | POST | Copy file/dir |
| `/fs/move` | POST | Move file/dir |
| `/fs/stat` | POST | File metadata |
| `/process/list` | POST | List processes |
| `/process/start` | POST | Start background process |

---

## Security Model

- **Isolated MCP server** — runs inside a Docker container with no direct host access
- **Host agent is opt-in** — only runs when you explicitly start it on Windows
- **Localhost-only by default** — bind the host agent to `127.0.0.1` for tighter security
- **No secrets in container** — all authentication passes through environment variables
- **Command-level control** — the host agent executes whatever command it receives; secure your network accordingly

---

## Contributing

Contributions are welcome! Here's how you can help:

1. **Fork** the repository
2. **Create** a feature branch (`git checkout -b feature/amazing-tool`)
3. **Add** your tool in `src/tools/`
4. **Commit** your changes (`git commit -m 'Add amazing tool'`)
5. **Push** to the branch (`git push origin feature/amazing-tool`)
6. **Open** a Pull Request

Please ensure your code passes existing tests and includes tests for new functionality.

---

## License

MIT License — see [LICENSE](LICENSE) for details.

---

<div align="center">
Built with ❤️ as part of the <a href="https://github.com/stealtho67">StealthO</a> open-source ecosystem.
</div>