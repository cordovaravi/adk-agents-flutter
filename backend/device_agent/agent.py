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

# Wrap each as a long-running tool so the runner pauses for on-device execution.
DEVICE_TOOLS = [LongRunningFunctionTool(func=fn) for fn in DEVICE_TOOL_FUNCS]


AGENT_INSTRUCTION = (
    "You are DeviceMate, an assistant that can take real actions on the user's "
    "device through a set of tools. Every tool runs on the user's physical "
    "device and the device app will ask the user to grant permission before it "
    "runs. To fulfil a request, call the most appropriate tool(s). Do not make "
    "up device data such as battery level, location or clipboard contents -- "
    "always call the relevant tool to obtain it. After you receive tool "
    "results, give the user a concise, friendly summary of what happened. If the "
    "user denied permission, acknowledge that politely and do not retry unless "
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
