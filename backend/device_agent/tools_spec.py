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
    # Where the action actually runs:
    #   "client" -> executed on the user's device (Flutter DeviceService)
    #   "server" -> executed on the backend (automation_tools)
    executor: str = "client"
    # Whether this is a powerful/sensitive action that should show an extra
    # warning in the consent dialog (e.g. running code, sending data).
    danger: bool = False
    # High level grouping for the UI.
    category: str = "device"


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
    # --- Server-side automation ("Jarvis") tools ---------------------------
    # These run on the backend, not the device. They are still gated by the
    # same user-permission consent flow, and the sensitive ones are flagged
    # `danger` so the app shows an extra warning.
    ToolSpec(
        name="run_command",
        description=(
            "Run a shell command on the automation server and return its stdout, "
            "stderr and exit code. Use this to execute code, run builds, install "
            "packages, or run any CLI tool. Commands run inside a sandbox working "
            "directory."
        ),
        permission="run_command",
        permission_label="Run a command / code",
        executor="server",
        danger=True,
        category="automation",
        params=[
            ToolParam("command", "string", "The shell command to execute."),
            ToolParam(
                "timeout",
                "integer",
                "Max seconds to allow the command to run.",
                required=False,
                default=60,
            ),
        ],
    ),
    ToolSpec(
        name="write_file",
        description=(
            "Create or overwrite a text file (e.g. source code) in the sandbox "
            "workspace. Use before running code."
        ),
        permission="write_file",
        permission_label="Write a file",
        executor="server",
        danger=True,
        category="automation",
        params=[
            ToolParam("path", "string", "Relative path of the file to write."),
            ToolParam("content", "string", "The full text content to write."),
        ],
    ),
    ToolSpec(
        name="read_file",
        description="Read the contents of a text file from the sandbox workspace.",
        permission="read_file",
        permission_label="Read a file",
        executor="server",
        category="automation",
        params=[
            ToolParam("path", "string", "Relative path of the file to read."),
        ],
    ),
    ToolSpec(
        name="list_files",
        description="List files and folders in the sandbox workspace.",
        permission="list_files",
        permission_label="List files",
        executor="server",
        category="automation",
        params=[
            ToolParam(
                "path",
                "string",
                "Relative directory to list (defaults to the workspace root).",
                required=False,
                default=".",
            ),
        ],
    ),
    ToolSpec(
        name="scrape_url",
        description=(
            "Fetch a web page and return its title and readable text content. Use "
            "this to scrape or read a website."
        ),
        permission="scrape_url",
        permission_label="Scrape a web page",
        executor="server",
        category="automation",
        params=[
            ToolParam("url", "string", "The URL of the page to fetch."),
            ToolParam(
                "max_chars",
                "integer",
                "Maximum characters of text to return.",
                required=False,
                default=4000,
            ),
        ],
    ),
    ToolSpec(
        name="http_request",
        description=(
            "Make an HTTP request to any API or webhook and return the response. "
            "Use this to send data, call REST APIs, post messages, or read JSON."
        ),
        permission="http_request",
        permission_label="Call an API / send data",
        executor="server",
        danger=True,
        category="automation",
        params=[
            ToolParam("url", "string", "The request URL."),
            ToolParam(
                "method",
                "string",
                "HTTP method: GET, POST, PUT, PATCH or DELETE.",
                required=False,
                default="GET",
            ),
            ToolParam(
                "headers",
                "object",
                "Optional request headers as a JSON object.",
                required=False,
                default=None,
            ),
            ToolParam(
                "body",
                "string",
                "Optional request body (string or JSON string).",
                required=False,
                default=None,
            ),
        ],
    ),
    ToolSpec(
        name="web_search",
        description=(
            "Search the web and return a list of result titles, URLs and "
            "snippets."
        ),
        permission="web_search",
        permission_label="Search the web",
        executor="server",
        category="automation",
        params=[
            ToolParam("query", "string", "The search query."),
            ToolParam(
                "max_results",
                "integer",
                "Maximum number of results to return.",
                required=False,
                default=5,
            ),
        ],
    ),
    ToolSpec(
        name="watch_url",
        description=(
            "Start watching a web page for changes. Records a snapshot now; call "
            "check_watches later to see what changed."
        ),
        permission="watch_url",
        permission_label="Watch a page for changes",
        executor="server",
        category="automation",
        params=[
            ToolParam("url", "string", "The URL to watch."),
        ],
    ),
    ToolSpec(
        name="check_watches",
        description=(
            "Re-check all watched pages and report which have changed since they "
            "were last seen."
        ),
        permission="check_watches",
        permission_label="Check watched pages",
        executor="server",
        category="automation",
    ),
]


TOOL_SPECS_BY_NAME: dict[str, ToolSpec] = {spec.name: spec for spec in TOOL_SPECS}


def permission_for(tool_name: str) -> str:
    spec = TOOL_SPECS_BY_NAME.get(tool_name)
    return spec.permission if spec else "unknown"


def permission_label_for(tool_name: str) -> str:
    spec = TOOL_SPECS_BY_NAME.get(tool_name)
    return spec.permission_label if spec else tool_name


def executor_for(tool_name: str) -> str:
    spec = TOOL_SPECS_BY_NAME.get(tool_name)
    return spec.executor if spec else "client"


def danger_for(tool_name: str) -> bool:
    spec = TOOL_SPECS_BY_NAME.get(tool_name)
    return spec.danger if spec else False


def action_meta(tool_name: str) -> dict[str, Any]:
    """Metadata bundle attached to every pending action returned to the client."""
    spec = TOOL_SPECS_BY_NAME.get(tool_name)
    if not spec:
        return {
            "permission": "unknown",
            "permission_label": tool_name,
            "executor": "client",
            "danger": False,
            "category": "device",
        }
    return {
        "permission": spec.permission,
        "permission_label": spec.permission_label,
        "executor": spec.executor,
        "danger": spec.danger,
        "category": spec.category,
    }
