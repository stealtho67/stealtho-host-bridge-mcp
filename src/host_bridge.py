"""Host bridge client — communicates with the Windows host agent via HTTP."""

import json
import logging

import httpx

from src.config import HOST_AGENT_URL, HOST_AGENT_TIMEOUT

logger = logging.getLogger("stealtho-host-bridge.host_bridge")


async def call_host_agent(
    endpoint: str,
    payload: dict,
    timeout: int | None = None,
) -> str:
    """Call the Windows host agent API and return the response as a JSON string."""
    url = f"{HOST_AGENT_URL.rstrip('/')}{endpoint}"
    effective_timeout = timeout or HOST_AGENT_TIMEOUT

    try:
        async with httpx.AsyncClient(timeout=effective_timeout) as client:
            response = await client.post(url, json=payload)
            response.raise_for_status()
            data = response.json()
            return json.dumps(data, indent=2)

    except httpx.ConnectError:
        logger.error("Cannot connect to host agent at %s", url)
        return json.dumps({
            "error": f"Cannot connect to host agent at {url}. "
                     f"Make sure host_agent.py is running on Windows.",
            "hints": [
                f"Start the host agent: python host-agent\\host_agent.py",
                "Or check that HOST_AGENT_URL is correct",
            ],
        })
    except httpx.TimeoutException:
        return json.dumps({
            "error": f"Host agent request timed out after {effective_timeout}s",
        })
    except httpx.HTTPStatusError as e:
        return json.dumps({
            "error": f"Host agent returned HTTP {e.response.status_code}",
            "detail": str(e),
        })
    except Exception as e:
        logger.error("Host agent error: %s", e, exc_info=True)
        return json.dumps({"error": str(e)})


async def check_host_agent_health() -> str:
    """Check if the host agent is reachable."""
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            response = await client.get(f"{HOST_AGENT_URL}/health")
            response.raise_for_status()
            data = response.json()
            return json.dumps({"status": "connected", "host_info": data})
    except Exception as e:
        return json.dumps({
            "status": "disconnected",
            "error": str(e),
            "hint": "Start host_agent.py on Windows"
        })