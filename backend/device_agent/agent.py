"""ADK agent definition for the on-device agentic APIs.

The agent is a Gemini-powered ``LlmAgent`` whose tools are all
``LongRunningFunctionTool`` instances. None of the tool functions perform real
work on the server: they return a ``pending`` status which causes the ADK runner
to pause and surface the call to the client. The Flutter app then asks the user
for permission, runs the real device API, and sends the result back so the agent
can continue.

See https://adk.dev/tools-custom/function-tools/ (Long Running Function Tools)
for the human-in-the-loop pattern this implements.
"""

from __future__ import annotations

import os
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.tools import LongRunningFunctionTool


# --- Device tool functions -------------------------------------------------
# Each function's signature + docstring is what the LLM sees. The body only
# returns an acknowledgement; the actual execution happens on the device.

_PENDING = {"status": "pending", "detail": "Awaiting on-device execution with user permission."}


def get_device_info() -> dict[str, Any]:
    """Get information about the user's device (platform, model, OS version, screen size)."""
    return dict(_PENDING)


def get_battery_status() -> dict[str, Any]:
    """Read the current battery level (0-100) and whether the device is charging."""
    return dict(_PENDING)


def get_network_status() -> dict[str, Any]:
    """Check network connectivity: whether the device is online and the connection type."""
    return dict(_PENDING)


def get_location() -> dict[str, Any]:
    """Get the device's current GPS location as latitude and longitude."""
    return dict(_PENDING)


def read_clipboard() -> dict[str, Any]:
    """Read the current text contents of the device clipboard."""
    return dict(_PENDING)


def write_clipboard(text: str) -> dict[str, Any]:
    """Copy the given text onto the device clipboard.

    Args:
        text (str): The text to place on the clipboard.
    """
    return dict(_PENDING)


def show_notification(title: str, body: str) -> dict[str, Any]:
    """Display a local system notification on the device.

    Args:
        title (str): The notification title.
        body (str): The notification body text.
    """
    return dict(_PENDING)


def vibrate(duration_ms: int = 400) -> dict[str, Any]:
    """Make the device vibrate.

    Args:
        duration_ms (int): Vibration duration in milliseconds. Defaults to 400.
    """
    return dict(_PENDING)


def open_url(url: str) -> dict[str, Any]:
    """Open a URL or app deep link using the device's default handler.

    Args:
        url (str): The URL or URI to open (http(s):, tel:, mailto:, ...).
    """
    return dict(_PENDING)


def get_current_time() -> dict[str, Any]:
    """Get the current local date, time and timezone reported by the device clock."""
    return dict(_PENDING)


# --- Server-side automation ("Jarvis") tool functions ----------------------
# These execute on the backend after the user approves them; the bodies here
# only acknowledge the call so the runner pauses for consent.


def run_command(command: str, timeout: int = 60) -> dict[str, Any]:
    """Run a shell command on the server and return stdout, stderr and exit code.

    Use this to execute code, run builds, install packages or run any CLI tool.

    Args:
        command (str): The shell command to execute.
        timeout (int): Max seconds to allow the command to run. Defaults to 60.
    """
    return dict(_PENDING)


def write_file(path: str, content: str) -> dict[str, Any]:
    """Create or overwrite a text file (e.g. source code) in the sandbox workspace.

    Args:
        path (str): Relative path of the file to write.
        content (str): The full text content to write.
    """
    return dict(_PENDING)


def read_file(path: str) -> dict[str, Any]:
    """Read the contents of a text file from the sandbox workspace.

    Args:
        path (str): Relative path of the file to read.
    """
    return dict(_PENDING)


def list_files(path: str = ".") -> dict[str, Any]:
    """List files and folders in the sandbox workspace.

    Args:
        path (str): Relative directory to list. Defaults to the workspace root.
    """
    return dict(_PENDING)


def scrape_url(url: str, max_chars: int = 4000) -> dict[str, Any]:
    """Fetch a web page and return its title and readable text content.

    Args:
        url (str): The URL of the page to fetch.
        max_chars (int): Maximum characters of text to return. Defaults to 4000.
    """
    return dict(_PENDING)


def http_request(
    url: str, method: str = "GET", headers: dict = None, body: str = None
) -> dict[str, Any]:
    """Make an HTTP request to any API or webhook and return the response.

    Use this to send data, call REST APIs, post messages, or read JSON.

    Args:
        url (str): The request URL.
        method (str): HTTP method (GET, POST, PUT, PATCH, DELETE). Defaults to GET.
        headers (dict): Optional request headers.
        body (str): Optional request body (string or JSON string).
    """
    return dict(_PENDING)


def web_search(query: str, max_results: int = 5) -> dict[str, Any]:
    """Search the web and return result titles, URLs and snippets.

    Args:
        query (str): The search query.
        max_results (int): Maximum number of results. Defaults to 5.
    """
    return dict(_PENDING)


def watch_url(url: str) -> dict[str, Any]:
    """Start watching a web page for changes (snapshots it now).

    Args:
        url (str): The URL to watch.
    """
    return dict(_PENDING)


def check_watches() -> dict[str, Any]:
    """Re-check all watched pages and report which changed since last seen."""
    return dict(_PENDING)


DEVICE_TOOL_FUNCS = [
    get_device_info,
    get_battery_status,
    get_network_status,
    get_location,
    read_clipboard,
    write_clipboard,
    show_notification,
    vibrate,
    open_url,
    get_current_time,
]

# Server-side automation ("Jarvis") tools that run on the backend.
SERVER_TOOL_FUNCS = [
    run_command,
    write_file,
    read_file,
    list_files,
    scrape_url,
    http_request,
    web_search,
    watch_url,
    check_watches,
]

ALL_TOOL_FUNCS = DEVICE_TOOL_FUNCS + SERVER_TOOL_FUNCS

# Wrap each as a long-running tool so the runner pauses for user consent before
# the action runs (on the device or on the server).
DEVICE_TOOLS = [LongRunningFunctionTool(func=fn) for fn in ALL_TOOL_FUNCS]


AGENT_INSTRUCTION = (
    "You are DeviceMate/Jarvis, a capable automation assistant that can act on "
    "the user's behalf. You have two kinds of tools:\n"
    "1. Device tools that run on the user's physical device (battery, location, "
    "clipboard, notifications, network, vibration, opening links, device info, "
    "time).\n"
    "2. Server automation tools that run on the backend: run_command (execute "
    "code / builds / any CLI), write_file/read_file/list_files (work with code "
    "and files in a sandbox), scrape_url and web_search (research the web), "
    "http_request (call any API or webhook to send/read data), and "
    "watch_url/check_watches (monitor pages for changes).\n\n"
    "Every tool requires the user's explicit permission, which the app requests "
    "before the action runs. Break complex requests into a sequence of tool "
    "calls -- for example, to 'write and run a program' first call write_file "
    "then run_command; to 'summarise a website' call scrape_url. Never fabricate "
    "results: always call the relevant tool to obtain real data. After receiving "
    "tool results, give a concise, friendly summary. If the user denies "
    "permission or a tool errors, explain what happened and do not retry unless "
    "asked."
)

MODEL_NAME = os.environ.get("ADK_MODEL", "gemini-2.0-flash")


def build_agent() -> LlmAgent:
    """Construct the ADK device agent."""
    return LlmAgent(
        model=MODEL_NAME,
        name="device_mate",
        description=(
            "An agent that performs on-device actions (location, battery, "
            "clipboard, notifications, and more) with user permission."
        ),
        instruction=AGENT_INSTRUCTION,
        tools=DEVICE_TOOLS,
    )


# Module-level agent instance (used by `adk` CLI tooling that expects
# `root_agent`).
root_agent = build_agent()
