"""HTTP client for MCP server tools."""
import json
import urllib.request
import urllib.error
from typing import Any

from .config import MCP_SERVER_URL


def _request(path: str, body: dict | None = None) -> dict:
    url = f"{MCP_SERVER_URL.rstrip('/')}{path}"
    if body is None:
        req = urllib.request.Request(url, method="GET")
        req.add_header("Accept", "application/json")
    else:
        data = json.dumps(body).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=data,
            method="POST",
            headers={"Content-Type": "application/json", "Accept": "application/json"},
        )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        return {"error": f"HTTP {e.code}: {e.reason}"}
    except urllib.error.URLError as e:
        return {"error": f"Ошибка соединения с MCP сервером: {e.reason}"}
    except json.JSONDecodeError as e:
        return {"error": f"Неверный ответ сервера: {e}"}


def get_tools() -> list[dict]:
    """Fetch MCP tool definitions from server."""
    data = _request("/mcp/tools")
    return data.get("tools", [])


def call_tool(tool_name: str, arguments: dict[str, Any]) -> dict:
    """
    Call MCP tool by name with arguments.
    Returns {"result": ...} on success or {"error": "..."} on failure.
    """
    data = _request("/mcp/call", {"tool": tool_name, "arguments": arguments or {}})
    if "error" in data and data["error"]:
        return {"error": data["error"]}
    return {"result": data.get("result")}
