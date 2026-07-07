"""Deterministic, no-LLM fallback planner.

When no Gemini/Google API key is configured, the server uses this planner so the
complete agentic loop (user request -> permission -> on-device execution ->
natural reply) still works end to end. It is intentionally simple: it maps the
user's message to one or more device tools using keyword matching, then formats
the returned device data into a friendly reply.

This is a genuine offline mode, not a mock: the same device APIs run on the
device with the same user-permission gating. Only the "reasoning" layer is
rule-based instead of an LLM.
"""

from __future__ import annotations

import re
import uuid
from typing import Any

from .tools_spec import TOOL_SPECS_BY_NAME

# Ordered rules: (compiled keyword regex, tool_name, arg_extractor).
# arg_extractor(message) -> dict of args for the tool.


def _no_args(_message: str) -> dict[str, Any]:
    return {}


def _clipboard_write_args(message: str) -> dict[str, Any]:
    # Try to capture text after "copy" / quotes.
    m = re.search(r"copy\s+(?:this\s+)?[\"']?(.+?)[\"']?\s+(?:to|onto)\s+(?:the\s+)?clipboard", message, re.I)
    if not m:
        m = re.search(r"copy\s+[\"'](.+?)[\"']", message, re.I)
    if not m:
        m = re.search(r"clipboard[:\-]?\s*[\"']?(.+)$", message, re.I)
    text = m.group(1).strip() if m else "Hello from DeviceMate"
    return {"text": text}


def _open_url_args(message: str) -> dict[str, Any]:
    m = re.search(r"(https?://[^\s]+)", message, re.I)
    if m:
        return {"url": m.group(1)}
    m = re.search(r"open\s+([\w.-]+\.[a-z]{2,}(?:/[^\s]*)?)", message, re.I)
    if m:
        return {"url": "https://" + m.group(1)}
    return {"url": "https://flutter.dev"}


def _notification_args(message: str) -> dict[str, Any]:
    m = re.search(r"(?:saying|that says|:)\s*[\"']?(.+)$", message, re.I)
    body = m.group(1).strip().strip("\"'") if m else "This is a test notification from DeviceMate."
    return {"title": "DeviceMate", "body": body}


def _vibrate_args(message: str) -> dict[str, Any]:
    m = re.search(r"(\d+)\s*(ms|milliseconds|seconds|s)\b", message, re.I)
    if m:
        val = int(m.group(1))
        if m.group(2).lower().startswith("s") and m.group(2).lower() != "s" or m.group(2).lower() == "seconds":
            val *= 1000
        elif m.group(2).lower() == "s":
            val *= 1000
        return {"duration_ms": val}
    return {"duration_ms": 400}


_RULES: list[tuple[re.Pattern[str], str, Any]] = [
    (re.compile(r"\b(where am i|my location|gps|latitude|longitude|coordinates)\b", re.I), "get_location", _no_args),
    (re.compile(r"\b(battery|charge|charging|power level)\b", re.I), "get_battery_status", _no_args),
    (re.compile(r"\b(online|offline|network|wifi|wi-fi|internet|connection|connectivity)\b", re.I), "get_network_status", _no_args),
    (re.compile(r"\bcopy\b|\bwrite\b.*\bclipboard\b|\bclipboard\b.*\b(set|put)\b", re.I), "write_clipboard", _clipboard_write_args),
    (re.compile(r"\b(read|paste|what.?s (?:in|on)|show|check).{0,25}clipboard\b", re.I), "read_clipboard", _no_args),
    (re.compile(r"\b(notify|notification|remind me|alert)\b", re.I), "show_notification", _notification_args),
    (re.compile(r"\b(vibrate|buzz|haptic)\b", re.I), "vibrate", _vibrate_args),
    (re.compile(r"\b(open|launch|go to|visit)\b.*(http|www\.|\.com|\.dev|\.org|url|link|website)", re.I), "open_url", _open_url_args),
    (re.compile(r"\b(time|clock|date|what day|timezone|time zone)\b", re.I), "get_current_time", _no_args),
    (re.compile(r"\b(device|phone|platform|model|screen|os version)\b", re.I), "get_device_info", _no_args),
]


def plan(message: str) -> list[dict[str, Any]]:
    """Return a list of pending device actions for the given message."""
    actions: list[dict[str, Any]] = []
    seen: set[str] = set()
    for pattern, tool_name, extractor in _RULES:
        if pattern.search(message) and tool_name not in seen:
            seen.add(tool_name)
            spec = TOOL_SPECS_BY_NAME[tool_name]
            actions.append(
                {
                    "id": f"offline-{uuid.uuid4().hex[:12]}",
                    "name": tool_name,
                    "args": extractor(message),
                    "permission": spec.permission,
                    "permission_label": spec.permission_label,
                }
            )
    return actions


def _fmt_result(name: str, status: str, data: dict[str, Any]) -> str:
    if status == "denied":
        return f"You declined permission for {TOOL_SPECS_BY_NAME[name].permission_label.lower()}, so I couldn't complete that."
    if status == "error":
        return f"I tried to use {name}, but it failed: {data.get('error', 'unknown error')}."

    if name == "get_location":
        return f"You're at latitude {data.get('latitude')}, longitude {data.get('longitude')} (±{data.get('accuracy', '?')}m)."
    if name == "get_battery_status":
        charging = "charging" if data.get("is_charging") else "not charging"
        return f"Battery is at {data.get('level')}% and currently {charging}."
    if name == "get_network_status":
        online = "online" if data.get("online") else "offline"
        return f"The device is {online} over {data.get('type', 'unknown')}."
    if name == "read_clipboard":
        txt = data.get("text", "")
        return f'Your clipboard contains: "{txt}"' if txt else "Your clipboard is empty."
    if name == "write_clipboard":
        return f'Copied "{data.get("text", "")}" to your clipboard.'
    if name == "show_notification":
        return "I've shown the notification on your device."
    if name == "vibrate":
        return f"Buzzed your device for {data.get('duration_ms', '?')}ms."
    if name == "open_url":
        return f"Opened {data.get('url')} on your device."
    if name == "get_current_time":
        return f"It's {data.get('local_time')} ({data.get('timezone', '')})."
    if name == "get_device_info":
        return (
            f"You're on {data.get('platform')} "
            f"({data.get('model', 'unknown model')}), "
            f"OS {data.get('os_version', 'unknown')}."
        )
    return f"Done: {data}"


def summarize(results: list[dict[str, Any]]) -> str:
    """Turn device execution results into a friendly reply."""
    if not results:
        return "Okay!"
    parts = [_fmt_result(r["name"], r.get("status", "ok"), r.get("data", {}) or {}) for r in results]
    return " ".join(parts)


def greeting_reply(message: str) -> str:
    """Reply used when no device action matches the message."""
    tools = ", ".join(sorted(TOOL_SPECS_BY_NAME.keys()))
    return (
        "I'm DeviceMate (offline mode). I can act on your device with your "
        "permission. Try asking things like 'what's my battery level', 'where "
        "am I', 'copy hello to my clipboard', or 'send me a notification'. "
        f"Available capabilities: {tools}."
    )
