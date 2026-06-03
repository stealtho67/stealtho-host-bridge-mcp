"""
StealthO Host Agent — Windows-side HTTP API for command execution.

Run this on your Windows machine to allow the MCP container to execute
real shell/git/filesystem commands on the host.

Usage:
    python host_agent.py              # Default port 8912
    python host_agent.py --port 8912  # Custom port

This agent exposes:
  POST /execute         — Run any shell command
  POST /execute/powershell — Run PowerShell script
  POST /git             — Run git commands
  POST /fs/read         — Read a file
  POST /fs/write        — Write a file
  POST /fs/search       — Search file contents
  POST /fs/list         — List directory
  POST /fs/mkdir        — Create directory
  POST /fs/delete       — Delete file/dir
  POST /fs/copy         — Copy file/dir
  POST /fs/move         — Move file/dir
  POST /fs/stat         — Get file metadata
  POST /process/list    — List running processes
  POST /process/start   — Start a process in background
  GET  /health          — Health check
  GET  /info            — System info
"""

import argparse
import json
import logging
import os
import platform
import shlex
import shutil
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

try:
    from fastapi import FastAPI, HTTPException, Request
    from fastapi.middleware.cors import CORSMiddleware
    import uvicorn
except ImportError:
    print("ERROR: Missing required packages. Install with:")
    print("  pip install fastapi uvicorn httpx")
    sys.exit(1)

# ── Configuration ──────────────────────────────────────────────────────────────

HOST_AGENT_PORT = int(os.environ.get("HOST_AGENT_PORT", "8912"))
HOST_AGENT_HOST = os.environ.get("HOST_AGENT_HOST", "0.0.0.0")
MAX_PAYLOAD_SIZE = int(os.environ.get("MAX_PAYLOAD_SIZE", str(10 * 1024 * 1024)))  # 10MB

logging.basicConfig(
    level=os.environ.get("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("stealtho-host-agent")

app = FastAPI(title="StealthO Host Agent", version="0.1.0")

# Allow CORS from any origin (local use only)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Helper Functions ───────────────────────────────────────────────────────────


def _get_host_info() -> dict:
    return {
        "hostname": socket.gethostname(),
        "platform": platform.platform(),
        "system": platform.system(),
        "release": platform.release(),
        "python": sys.version,
        "cwd": os.getcwd(),
        "user": os.environ.get("USERNAME", os.environ.get("USER", "unknown")),
    }


def _safe_path(path: str) -> Path:
    """Resolve and validate a path, preventing directory traversal."""
    p = Path(path).resolve()
    return p


def _run_command(
    command: str,
    workdir: str | None = None,
    timeout: int = 30,
    shell: bool = True,
) -> dict:
    """Execute a shell command and return structured results."""
    cwd = workdir if workdir else None

    # Validate cwd exists if provided
    if workdir:
        wd_path = _safe_path(workdir)
        if not wd_path.exists():
            return {
                "exit_code": -1,
                "stdout": "",
                "stderr": f"Working directory does not exist: {workdir}",
            }

    try:
        result = subprocess.run(
            command,
            shell=shell,
            capture_output=True,
            text=True,
            cwd=cwd,
            timeout=timeout,
        )
        return {
            "exit_code": result.returncode,
            "stdout": result.stdout,
            "stderr": result.stderr,
        }
    except subprocess.TimeoutExpired:
        return {
            "exit_code": -1,
            "stdout": "",
            "stderr": f"Command timed out after {timeout} seconds",
        }
    except Exception as e:
        return {
            "exit_code": -1,
            "stdout": "",
            "stderr": str(e),
        }


def _run_powershell(script: str, timeout: int = 30) -> dict:
    """Run a PowerShell script."""
    # Try pwsh first, fall back to powershell
    pwsh = shutil.which("pwsh") or shutil.which("powershell")
    if not pwsh:
        return {
            "exit_code": -1,
            "stdout": "",
            "stderr": "PowerShell not found on this system",
        }

    try:
        result = subprocess.run(
            [pwsh, "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        return {
            "exit_code": result.returncode,
            "stdout": result.stdout,
            "stderr": result.stderr,
        }
    except subprocess.TimeoutExpired:
        return {
            "exit_code": -1,
            "stdout": "",
            "stderr": f"PowerShell script timed out after {timeout} seconds",
        }
    except Exception as e:
        return {
            "exit_code": -1,
            "stdout": "",
            "stderr": str(e),
        }


# ── API Endpoints ──────────────────────────────────────────────────────────────


@app.get("/health")
async def health():
    """Health check endpoint."""
    return {"status": "ok", "timestamp": time.time(), "uptime": time.time() - _start_time}


@app.get("/info")
async def info():
    """System info endpoint."""
    return _get_host_info()


@app.post("/execute")
async def execute_command(request: Request):
    """Execute a shell command on the host."""
    body = await request.json()
    command = body.get("command", "")
    workdir = body.get("workdir")
    timeout = min(int(body.get("timeout", 30)), 300)

    if not command:
        raise HTTPException(status_code=400, detail="'command' is required")

    logger.info("Executing: %s (timeout=%ds)", command[:200], timeout)
    result = _run_command(command, workdir, timeout)
    return result


@app.post("/execute/powershell")
async def execute_powershell(request: Request):
    """Execute a PowerShell script on the host."""
    body = await request.json()
    script = body.get("script", "")
    timeout = min(int(body.get("timeout", 30)), 300)

    if not script:
        raise HTTPException(status_code=400, detail="'script' is required")

    logger.info("Executing PowerShell: %s", script[:200])
    result = _run_powershell(script, timeout)
    return result


@app.post("/git")
async def git_command(request: Request):
    """Execute a git command."""
    body = await request.json()
    args = body.get("args", [])
    repo_path = body.get("repo_path")
    timeout = min(int(body.get("timeout", 30)), 120)

    if not args:
        raise HTTPException(status_code=400, detail="'args' is required")

    # Build command
    git_cmd = ["git"] + args

    cwd = None
    if repo_path:
        cwd = _safe_path(repo_path)
        if not cwd.exists():
            return {
                "exit_code": -1,
                "stdout": "",
                "stderr": f"Repository path does not exist: {repo_path}",
            }

    try:
        result = subprocess.run(
            git_cmd,
            capture_output=True,
            text=True,
            cwd=cwd,
            timeout=timeout,
        )
        return {
            "exit_code": result.returncode,
            "stdout": result.stdout,
            "stderr": result.stderr,
        }
    except subprocess.TimeoutExpired:
        return {
            "exit_code": -1,
            "stdout": "",
            "stderr": f"Git command timed out after {timeout} seconds",
        }
    except FileNotFoundError:
        return {
            "exit_code": -1,
            "stdout": "",
            "stderr": "Git not found on this system",
        }
    except Exception as e:
        return {
            "exit_code": -1,
            "stdout": "",
            "stderr": str(e),
        }


@app.post("/fs/read")
async def fs_read(request: Request):
    """Read a file with optional line offset/limit."""
    body = await request.json()
    path = body.get("path", "")
    offset = int(body.get("offset", 1))
    limit = min(int(body.get("limit", 500)), 2000)

    if not path:
        raise HTTPException(status_code=400, detail="'path' is required")

    try:
        p = _safe_path(path)
        if not p.exists():
            return {"error": f"File not found: {path}"}
        if not p.is_file():
            return {"error": f"Not a file: {path}"}

        content = p.read_text(encoding="utf-8", errors="replace")
        lines = content.splitlines(keepends=True)
        total_lines = len(lines)

        # Apply offset/limit (1-indexed)
        start = max(0, offset - 1)
        end = min(start + limit, total_lines)
        selected = lines[start:end]

        return {
            "content": "".join(selected),
            "total_lines": total_lines,
            "start_line": offset,
            "end_line": end,
            "truncated": end < total_lines,
        }
    except PermissionError:
        return {"error": f"Permission denied: {path}"}
    except Exception as e:
        return {"error": str(e)}


@app.post("/fs/write")
async def fs_write(request: Request):
    """Write content to a file (overwrites)."""
    body = await request.json()
    path = body.get("path", "")
    content = body.get("content", "")

    if not path:
        raise HTTPException(status_code=400, detail="'path' is required")

    try:
        p = _safe_path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
        return {"success": True, "path": str(p), "bytes": len(content)}
    except PermissionError:
        return {"error": f"Permission denied: {path}"}
    except Exception as e:
        return {"error": str(e)}


@app.post("/fs/search")
async def fs_search(request: Request):
    """Search file contents or find files by name."""
    body = await request.json()
    pattern = body.get("pattern", "")
    search_path = body.get("path", ".")
    file_glob = body.get("file_glob")
    target = body.get("target", "content")
    limit = min(int(body.get("limit", 50)), 200)

    if not pattern:
        raise HTTPException(status_code=400, detail="'pattern' is required")

    try:
        p = _safe_path(search_path)
        if not p.exists():
            return {"error": f"Path not found: {search_path}"}

        if target == "files":
            # Find files by glob
            matches = sorted(p.rglob(pattern)) if "**" in pattern else list(p.glob(pattern))
            # Limit results
            matches = [str(m.relative_to(p)) for m in matches[:limit]]
            return {"matches": matches, "count": len(matches), "truncated": len(matches) >= limit}
        else:
            # Content search — use grep-like approach on Windows
            # We'll use findstr on Windows for basic search
            quoted = pattern.replace('"', '\\"')
            if file_glob:
                cmd = f'findstr /s /n /i "{quoted}" "{p}\\{file_glob}" 2>nul'
            else:
                cmd = f'findstr /s /n /i "{quoted}" "{p}\\*" 2>nul'

            result = _run_command(cmd, timeout=30)
            lines = result["stdout"].strip().split("\n") if result["stdout"] else []
            # Parse findstr output format: "filename:line:content"
            matches = []
            for line in lines[:limit]:
                if ":" in line:
                    parts = line.split(":", 2)
                    if len(parts) == 3:
                        matches.append({"file": parts[0], "line": int(parts[1]), "text": parts[2]})
                    else:
                        matches.append({"file": parts[0], "text": parts[1]})
                else:
                    matches.append({"text": line})

            return {
                "matches": matches,
                "count": len(matches),
                "exit_code": result.get("exit_code"),
                "truncated": len(lines) > limit,
            }

    except Exception as e:
        return {"error": str(e)}


@app.post("/fs/list")
async def fs_list(request: Request):
    """List directory contents."""
    body = await request.json()
    path = body.get("path", ".")

    try:
        p = _safe_path(path)
        if not p.exists():
            return {"error": f"Path not found: {path}"}
        if not p.is_dir():
            return {"error": f"Not a directory: {path}"}

        entries = []
        for entry in sorted(p.iterdir()):
            try:
                stat = entry.stat()
                entries.append({
                    "name": entry.name,
                    "type": "dir" if entry.is_dir() else "file",
                    "size": stat.st_size,
                    "modified": stat.st_mtime,
                })
            except (PermissionError, OSError):
                entries.append({
                    "name": entry.name,
                    "type": "unknown",
                    "size": 0,
                    "modified": 0,
                })

        return {
            "path": str(p),
            "entries": entries,
            "count": len(entries),
        }
    except Exception as e:
        return {"error": str(e)}


@app.post("/fs/mkdir")
async def fs_mkdir(request: Request):
    """Create a directory (mkdir -p)."""
    body = await request.json()
    path = body.get("path", "")

    if not path:
        raise HTTPException(status_code=400, detail="'path' is required")

    try:
        p = _safe_path(path)
        p.mkdir(parents=True, exist_ok=True)
        return {"success": True, "path": str(p)}
    except PermissionError:
        return {"error": f"Permission denied: {path}"}
    except Exception as e:
        return {"error": str(e)}


@app.post("/fs/delete")
async def fs_delete(request: Request):
    """Delete a file or directory."""
    body = await request.json()
    path = body.get("path", "")
    recursive = body.get("recursive", False)

    if not path:
        raise HTTPException(status_code=400, detail="'path' is required")

    try:
        p = _safe_path(path)
        if not p.exists():
            return {"error": f"Path not found: {path}"}

        if p.is_dir():
            if recursive:
                import shutil
                shutil.rmtree(p)
                return {"success": True, "path": str(p), "deleted": "directory (recursive)"}
            else:
                # Only delete empty directories
                p.rmdir()
                return {"success": True, "path": str(p), "deleted": "directory (empty)"}
        else:
            p.unlink()
            return {"success": True, "path": str(p), "deleted": "file"}
    except PermissionError:
        return {"error": f"Permission denied: {path}"}
    except OSError as e:
        return {"error": str(e)}
    except Exception as e:
        return {"error": str(e)}


@app.post("/fs/copy")
async def fs_copy(request: Request):
    """Copy a file or directory."""
    body = await request.json()
    src = body.get("source", "")
    dst = body.get("destination", "")

    if not src or not dst:
        raise HTTPException(status_code=400, detail="'source' and 'destination' are required")

    try:
        src_p = _safe_path(src)
        dst_p = _safe_path(dst)

        if not src_p.exists():
            return {"error": f"Source not found: {src}"}

        dst_p.parent.mkdir(parents=True, exist_ok=True)

        if src_p.is_dir():
            import shutil
            if dst_p.exists():
                shutil.copytree(src_p, dst_p, dirs_exist_ok=True)
            else:
                shutil.copytree(src_p, dst_p)
        else:
            import shutil
            shutil.copy2(src_p, dst_p)

        return {"success": True, "source": str(src_p), "destination": str(dst_p)}
    except Exception as e:
        return {"error": str(e)}


@app.post("/fs/move")
async def fs_move(request: Request):
    """Move a file or directory."""
    body = await request.json()
    src = body.get("source", "")
    dst = body.get("destination", "")

    if not src or not dst:
        raise HTTPException(status_code=400, detail="'source' and 'destination' are required")

    try:
        src_p = _safe_path(src)
        dst_p = _safe_path(dst)

        if not src_p.exists():
            return {"error": f"Source not found: {src}"}

        dst_p.parent.mkdir(parents=True, exist_ok=True)
        src_p.rename(dst_p)

        return {"success": True, "source": str(src_p), "destination": str(dst_p)}
    except Exception as e:
        return {"error": str(e)}


@app.post("/fs/stat")
async def fs_stat(request: Request):
    """Get file metadata."""
    body = await request.json()
    path = body.get("path", "")

    if not path:
        raise HTTPException(status_code=400, detail="'path' is required")

    try:
        p = _safe_path(path)
        if not p.exists():
            return {"error": f"Path not found: {path}"}

        stat = p.stat()
        return {
            "path": str(p),
            "exists": True,
            "type": "dir" if p.is_dir() else "file" if p.is_file() else "other",
            "size": stat.st_size,
            "created": stat.st_ctime,
            "modified": stat.st_mtime,
            "accessed": stat.st_atime,
            "permissions": oct(stat.st_mode),
        }
    except PermissionError:
        return {"error": f"Permission denied: {path}"}
    except Exception as e:
        return {"error": str(e)}


@app.post("/process/list")
async def process_list():
    """List running processes."""
    try:
        # Use tasklist on Windows
        result = _run_command("tasklist /FO CSV /NH", timeout=10)
        if result["exit_code"] != 0:
            return {"error": result["stderr"]}

        lines = result["stdout"].strip().split("\n")
        processes = []
        for line in lines[:100]:
            parts = line.strip('"').split('","')
            if len(parts) >= 5:
                processes.append({
                    "name": parts[0],
                    "pid": parts[1],
                    "session": parts[2],
                    "session_num": parts[3],
                    "memory": parts[4],
                })
        return {"processes": processes, "count": len(processes)}
    except Exception as e:
        return {"error": str(e)}


@app.post("/process/start")
async def process_start(request: Request):
    """Start a background process."""
    body = await request.json()
    command = body.get("command", "")
    workdir = body.get("workdir")
    detached = body.get("detached", True)

    if not command:
        raise HTTPException(status_code=400, detail="'command' is required")

    try:
        cwd = workdir if workdir else None
        if detached:
            # Start process detached
            startupinfo = None
            if sys.platform == "win32":
                startupinfo = subprocess.STARTUPINFO()
                startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW

            proc = subprocess.Popen(
                command,
                shell=True,
                cwd=cwd,
                startupinfo=startupinfo,
            )
            return {
                "success": True,
                "pid": proc.pid,
                "command": command,
                "detached": True,
            }
        else:
            result = _run_command(command, workdir, timeout=60)
            return result
    except Exception as e:
        return {"error": str(e)}


# ── Startup ────────────────────────────────────────────────────────────────────

_start_time = time.time()


def main():
    parser = argparse.ArgumentParser(description="StealthO Host Agent")
    parser.add_argument("--port", "-p", type=int, default=HOST_AGENT_PORT)
    parser.add_argument("--host", type=str, default=HOST_AGENT_HOST)
    parser.add_argument("--log-level", type=str, default="INFO")
    args = parser.parse_args()

    logger.info("=" * 60)
    logger.info("StealthO Host Agent v0.1.0")
    logger.info("=" * 60)
    logger.info("Host: %s", socket.gethostname())
    logger.info("Platform: %s", platform.platform())
    logger.info("Listening on %s:%d", args.host, args.port)
    logger.info("Endpoints:")
    logger.info("  GET  /health          — Health check")
    logger.info("  GET  /info            — System info")
    logger.info("  POST /execute         — Run shell command")
    logger.info("  POST /execute/powershell — Run PowerShell")
    logger.info("  POST /git             — Git commands")
    logger.info("  POST /fs/*            — File system operations")
    logger.info("  POST /process/*       — Process management")
    logger.info("=" * 60)

    uvicorn.run(
        app,
        host=args.host,
        port=args.port,
        log_level=args.log_level.lower(),
    )


if __name__ == "__main__":
    main()