"""Server-side automation tools -- the "Jarvis" powers.

These execute on the backend (unlike the device tools, which run on the user's
device). They are still gated by the same user-permission consent flow: the
Flutter client only calls ``/api/actions/execute`` (which routes here) after the
user approves the action in the consent dialog.

Everything file/command related is confined to a sandbox workspace directory so
the agent has a safe place to write and run code.
"""

from __future__ import annotations

import asyncio
import json
import os
import shlex
from pathlib import Path
from typing import Any

import httpx
from bs4 import BeautifulSoup

# Sandbox workspace where the agent can freely write and run code.
WORKSPACE = Path(
    os.environ.get("JARVIS_WORKSPACE", str(Path(__file__).resolve().parent.parent / ".jarvis_workspace"))
).resolve()
WORKSPACE.mkdir(parents=True, exist_ok=True)

_USER_AGENT = "DeviceMate-Jarvis/1.0 (+https://adk.dev)"

# In-memory registry for `watch_url` / `check_watches`.
_WATCHES: dict[str, dict[str, Any]] = {}


def _safe_path(rel: str) -> Path:
    """Resolve a path *inside* the workspace, refusing escapes."""
    target = (WORKSPACE / rel).resolve()
    if target != WORKSPACE and WORKSPACE not in target.parents:
        raise ValueError(f"Path '{rel}' escapes the sandbox workspace.")
    return target


async def run_command(command: str, timeout: int = 60) -> dict[str, Any]:
    proc = await asyncio.create_subprocess_shell(
        command,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        cwd=str(WORKSPACE),
    )
    try:
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout)
    except asyncio.TimeoutError:
        proc.kill()
        await proc.wait()
        return {"status": "error", "error": f"Command timed out after {timeout}s", "command": command}

    def _dec(b: bytes) -> str:
        text = b.decode("utf-8", errors="replace")
        return text if len(text) <= 6000 else text[:6000] + "\n…(truncated)"

    return {
        "command": command,
        "exit_code": proc.returncode,
        "stdout": _dec(stdout),
        "stderr": _dec(stderr),
    }


async def write_file(path: str, content: str) -> dict[str, Any]:
    target = _safe_path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return {"path": str(target.relative_to(WORKSPACE)), "bytes": len(content.encode("utf-8"))}


async def read_file(path: str) -> dict[str, Any]:
    target = _safe_path(path)
    if not target.is_file():
        return {"status": "error", "error": f"No such file: {path}"}
    text = target.read_text(encoding="utf-8", errors="replace")
    truncated = len(text) > 8000
    return {"path": path, "content": text[:8000], "truncated": truncated}


async def list_files(path: str = ".") -> dict[str, Any]:
    target = _safe_path(path)
    if not target.exists():
        return {"status": "error", "error": f"No such directory: {path}"}
    entries = []
    for child in sorted(target.iterdir()):
        entries.append(
            {
                "name": child.name,
                "type": "dir" if child.is_dir() else "file",
                "size": child.stat().st_size if child.is_file() else None,
            }
        )
    return {"path": path, "entries": entries, "count": len(entries)}


async def scrape_url(url: str, max_chars: int = 4000) -> dict[str, Any]:
    async with httpx.AsyncClient(follow_redirects=True, timeout=15) as client:
        resp = await client.get(url, headers={"User-Agent": _USER_AGENT})
    soup = BeautifulSoup(resp.text, "html.parser")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    title = (soup.title.string or "").strip() if soup.title else ""
    text = " ".join(soup.get_text(separator=" ").split())
    return {
        "url": str(resp.url),
        "status_code": resp.status_code,
        "title": title,
        "text": text[:max_chars],
        "truncated": len(text) > max_chars,
    }


async def http_request(
    url: str,
    method: str = "GET",
    headers: Any = None,
    body: Any = None,
) -> dict[str, Any]:
    if isinstance(headers, str) and headers.strip():
        try:
            headers = json.loads(headers)
        except json.JSONDecodeError:
            headers = None
    req_headers = {"User-Agent": _USER_AGENT}
    if isinstance(headers, dict):
        req_headers.update({str(k): str(v) for k, v in headers.items()})

    content = body if isinstance(body, (str, bytes)) or body is None else json.dumps(body)
    async with httpx.AsyncClient(follow_redirects=True, timeout=20) as client:
        resp = await client.request(
            method.upper(), url, headers=req_headers, content=content
        )
    text = resp.text
    return {
        "url": str(resp.url),
        "method": method.upper(),
        "status_code": resp.status_code,
        "headers": dict(resp.headers),
        "body": text[:6000] + ("\n…(truncated)" if len(text) > 6000 else ""),
    }


async def web_search(query: str, max_results: int = 5) -> dict[str, Any]:
    """Search the web using DuckDuckGo's HTML endpoint (no API key needed)."""
    async with httpx.AsyncClient(follow_redirects=True, timeout=15) as client:
        resp = await client.post(
            "https://html.duckduckgo.com/html/",
            data={"q": query},
            headers={"User-Agent": _USER_AGENT},
        )
    soup = BeautifulSoup(resp.text, "html.parser")
    results = []
    for result in soup.select(".result")[: max_results * 2]:
        link = result.select_one(".result__a")
        snippet = result.select_one(".result__snippet")
        if not link:
            continue
        results.append(
            {
                "title": link.get_text(" ", strip=True),
                "url": link.get("href", ""),
                "snippet": snippet.get_text(" ", strip=True) if snippet else "",
            }
        )
        if len(results) >= max_results:
            break
    return {"query": query, "results": results, "count": len(results)}


async def watch_url(url: str) -> dict[str, Any]:
    snap = await scrape_url(url, max_chars=100000)
    content = snap.get("text", "")
    _WATCHES[url] = {"hash": hash(content), "title": snap.get("title", ""), "len": len(content)}
    return {"url": url, "watching": True, "snapshot_chars": len(content)}


async def check_watches() -> dict[str, Any]:
    if not _WATCHES:
        return {"watched": 0, "changes": [], "message": "No pages are being watched yet."}
    changes = []
    for url, prev in list(_WATCHES.items()):
        snap = await scrape_url(url, max_chars=100000)
        content = snap.get("text", "")
        new_hash = hash(content)
        changed = new_hash != prev["hash"]
        if changed:
            _WATCHES[url] = {"hash": new_hash, "title": snap.get("title", ""), "len": len(content)}
        changes.append({"url": url, "changed": changed, "title": snap.get("title", "")})
    return {"watched": len(_WATCHES), "changes": changes}


# Dispatch table used by the server's /api/actions/execute endpoint.
_HANDLERS = {
    "run_command": run_command,
    "write_file": write_file,
    "read_file": read_file,
    "list_files": list_files,
    "scrape_url": scrape_url,
    "http_request": http_request,
    "web_search": web_search,
    "watch_url": watch_url,
    "check_watches": check_watches,
}


async def execute(name: str, args: dict[str, Any]) -> dict[str, Any]:
    """Run a server-side automation tool by name with the given args."""
    handler = _HANDLERS.get(name)
    if handler is None:
        return {"status": "error", "error": f"Unknown server tool: {name}"}
    try:
        result = await handler(**(args or {}))
        result.setdefault("status", "ok")
        return result
    except TypeError as e:
        return {"status": "error", "error": f"Bad arguments for {name}: {e}"}
    except Exception as e:  # noqa: BLE001 - surface any tool failure to the agent
        return {"status": "error", "error": f"{type(e).__name__}: {e}"}
