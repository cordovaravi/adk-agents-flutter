# adk-agents-flutter — DeviceMate

An **agentic device assistant** built with Google's [Agent Development Kit (ADK)](https://adk.dev)
and a cross-platform **Flutter** app. The agent can take real actions on the
user's device — reading battery, GPS location, clipboard, network status, showing
notifications, vibrating, opening links and more — **but every action is gated by
explicit user permission**.

```
┌──────────────────────┐      chat / results (HTTP)      ┌───────────────────────────┐
│   Flutter app (app/) │  ────────────────────────────▶  │  ADK backend (backend/)   │
│                      │                                 │                           │
│  • Chat UI           │   1. user asks something        │  • LlmAgent (Gemini)      │
│  • Permission dialog │   2. agent requests a device    │  • LongRunningFunctionTool│
│  • DeviceService     │      action (long-running tool) │    per device capability  │
│    (real device APIs)│   3. app asks permission + runs │  • FastAPI bridge         │
│                      │   4. app returns the result     │  • Offline fallback       │
└──────────────────────┘                                 └───────────────────────────┘
```

## Why "agentic APIs with user permission"

Each device capability is exposed to the agent as an ADK
[`LongRunningFunctionTool`](https://adk.dev/tools-custom/function-tools/). The
backend never touches the device: when the agent decides to use a tool, the ADK
runner *pauses* and the call is handed to the Flutter client (human-in-the-loop).
The app then:

1. Shows a **permission consent dialog** ("The agent wants to use: Location").
2. If allowed, triggers the real OS/browser permission and runs the device API.
3. Sends the result back so the agent can continue and summarise.

## Repository layout

| Path | Description |
| --- | --- |
| `backend/` | Python ADK agent + FastAPI bridge |
| `backend/device_agent/agent.py` | The Gemini `LlmAgent` and its device tools |
| `backend/device_agent/tools_spec.py` | Single source of truth for the device capabilities |
| `backend/device_agent/offline_planner.py` | Deterministic no-LLM fallback router |
| `backend/server.py` | HTTP endpoints (`/api/chat`, `/api/actions/result`) |
| `app/` | Flutter app (web + Android + iOS) |
| `app/lib/device/device_service.dart` | Executes the device APIs |
| `app/lib/main.dart` | Chat UI + permission dialog + agentic loop |

## Running locally

### 1. Backend

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
# Optional: enable the real Gemini agent
cp .env.example .env   # then add GOOGLE_API_KEY
uvicorn server:app --host 0.0.0.0 --port 8000
```

Without a `GOOGLE_API_KEY`/`GEMINI_API_KEY` the backend automatically runs in
**offline mode** (a rule-based planner), so the full permission → device-action →
reply loop still works end to end. With a key it uses the Gemini-powered ADK
agent.

### 2. Flutter app

```bash
cd app
flutter pub get
flutter run -d chrome            # or a connected Android/iOS device
# point the app at a non-default backend with:
# flutter run -d chrome --dart-define API_BASE=http://localhost:8000
```

## Capabilities

There are two kinds of tools, both gated by the same user-permission consent
dialog. Sensitive server tools are flagged `danger` and shown with an extra
warning.

**Device tools** (run on the user's device, `executor: client`):
`get_device_info`, `get_battery_status`, `get_network_status`, `get_location`,
`read_clipboard`, `write_clipboard`, `show_notification`, `vibrate`, `open_url`,
`get_current_time`.

**Server automation "Jarvis" tools** (run on the backend, `executor: server`):
`run_command` (execute code / builds / any CLI, sandboxed), `write_file`,
`read_file`, `list_files`, `scrape_url`, `http_request` (call any API/webhook),
`web_search` (DuckDuckGo, no key), `watch_url` + `check_watches` (monitor pages
for changes).

`run_command` and file I/O are confined to a sandbox workspace
(`backend/.jarvis_workspace/`, override with `JARVIS_WORKSPACE`).

### Adding a capability

1. Add a `ToolSpec` in `backend/device_agent/tools_spec.py` (set `executor` and
   `danger`).
2. Add the tool function in `backend/device_agent/agent.py`.
3. Implement it: server tools in `backend/device_agent/automation_tools.py`;
   device tools in `app/lib/device/device_service.dart`.
4. (Optional) Add an offline routing rule in `offline_planner.py`.

## Protocol

```
POST /api/chat            {conversation_id, message}
    -> {mode, reply, pending_actions:[{id,name,args,executor,danger,permission,permission_label}]}
POST /api/actions/execute {conversation_id, id, name, args}   # server tools, after approval
    -> {id, name, status, data}
POST /api/actions/result  {conversation_id, results:[{id,name,status,data}]}
    -> {mode, reply, pending_actions:[...]}
```
