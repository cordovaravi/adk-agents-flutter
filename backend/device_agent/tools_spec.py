"""Shared specification of the on-device "agentic APIs".

This single source of truth describes every capability the agent can invoke on
the user's device. It is consumed by:

* ``device_agent.agent`` -- to build the ADK ``LongRunningFunctionTool`` set that
  the Gemini-powered agent can call.
* ``offline_planner`` -- a no-LLM fallback router used when no model API key is
  configured, so the full request -> permission -> device-execution -> reply
  loop still works end to end.
* ``server`` -- to validate tool names coming back from the client.

Every tool is a *long running* function tool: the backend never executes the
action itself. Instead it emits a request that the Flutter client fulfils on the
physical device, but only after the user grants permission.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class ToolParam:
    name: str
    type: str
    description: str
    required: bool = True
    default: Any = None


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    # Human readable permission the client must request before executing.
    permission: str
    # Short label shown in the consent dialog, e.g. "Location".
    permission_label: str
    params: list[ToolParam] = field(default_factory=list)


# The catalogue of agentic device APIs. Keep descriptions LLM-friendly: they are
# sent to the model verbatim as the tool description.
TOOL_SPECS: list[ToolSpec] = [
    ToolSpec(
        name="get_device_info",
        description=(
            "Get information about the user's device such as platform, model, "
            "operating system version and screen size."
        ),
        permission="device_info",
        permission_label="Device information",
    ),
    ToolSpec(
        name="get_battery_status",
        description=(
            "Read the current battery level (0-100) and whether the device is "
            "charging."
        ),
        permission="battery",
        permission_label="Battery status",
    ),
    ToolSpec(
        name="get_network_status",
        description=(
            "Check the device network connectivity: whether it is online and "
            "the connection type (wifi, mobile, ethernet or none)."
        ),
        permission="network",
        permission_label="Network status",
    ),
    ToolSpec(
        name="get_location",
        description=(
            "Get the device's current GPS location as latitude and longitude. "
            "Use this whenever the user asks where they are or wants something "
            "based on their current position."
        ),
        permission="location",
        permission_label="Location (GPS)",
    ),
    ToolSpec(
        name="read_clipboard",
        description="Read the current text contents of the device clipboard.",
        permission="clipboard_read",
        permission_label="Read clipboard",
    ),
    ToolSpec(
        name="write_clipboard",
        description="Copy the given text onto the device clipboard.",
        permission="clipboard_write",
        permission_label="Write to clipboard",
        params=[
            ToolParam("text", "string", "The text to place on the clipboard."),
        ],
    ),
    ToolSpec(
        name="show_notification",
        description=(
            "Display a local system notification on the device with a title and "
            "body message."
        ),
        permission="notifications",
        permission_label="Show notifications",
        params=[
            ToolParam("title", "string", "The notification title."),
            ToolParam("body", "string", "The notification body text."),
        ],
    ),
    ToolSpec(
        name="vibrate",
        description="Make the device vibrate for a given number of milliseconds.",
        permission="vibrate",
        permission_label="Vibrate device",
        params=[
            ToolParam(
                "duration_ms",
                "integer",
                "Vibration duration in milliseconds.",
                required=False,
                default=400,
            ),
        ],
    ),
    ToolSpec(
        name="open_url",
        description=(
            "Open a URL (web page, tel:, mailto:, or app deep link) using the "
            "device's default handler."
        ),
        permission="open_url",
        permission_label="Open a link / app",
        params=[
            ToolParam("url", "string", "The URL or URI to open."),
        ],
    ),
    ToolSpec(
        name="get_current_time",
        description=(
            "Get the current local date, time and timezone reported by the "
            "device clock."
        ),
        permission="time",
        permission_label="Read device time",
    ),
]


TOOL_SPECS_BY_NAME: dict[str, ToolSpec] = {spec.name: spec for spec in TOOL_SPECS}


def permission_for(tool_name: str) -> str:
    spec = TOOL_SPECS_BY_NAME.get(tool_name)
    return spec.permission if spec else "unknown"


def permission_label_for(tool_name: str) -> str:
    spec = TOOL_SPECS_BY_NAME.get(tool_name)
    return spec.permission_label if spec else tool_name
