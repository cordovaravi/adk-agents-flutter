# AGENTS.md

Project: **adk-agents-flutter / DeviceMate** — an ADK (Agent Development Kit)
agent that performs on-device actions, driven from a Flutter app, with every
action gated by user permission. See `README.md` for architecture and standard
commands.

## Services

| Service | Path | Run command | Port |
| --- | --- | --- | --- |
| ADK backend (FastAPI) | `backend/` | `"$HOME/adk-venv/bin/uvicorn" server:app --host 0.0.0.0 --port 8000` (run from `backend/`) | 8000 |
| Flutter app (web) | `app/` | `flutter run -d web-server --web-port 8080 --web-hostname 0.0.0.0` (run from `app/`) | 8080 |

The Flutter web app calls the backend at `http://localhost:8000` by default.
Override with `--dart-define API_BASE=<url>`.

## Cursor Cloud specific instructions

- **Toolchains live outside the repo** (installed once, captured in the VM
  snapshot): Flutter SDK at `~/flutter` (already on `PATH` via `~/.bashrc`), and a
  Python venv with `google-adk` + FastAPI at `~/adk-venv`. Use
  `"$HOME/adk-venv/bin/python"` / `uvicorn` for the backend; do not rely on system
  `pip` (Ubuntu is PEP-668 externally-managed).
- **Runnable target in the cloud is Flutter web** (Chrome is available; there is
  no Android SDK / emulator). Android & iOS are code-complete (permissions are
  declared in `AndroidManifest.xml` / `Info.plist`) but cannot be built here.
- **Backend mode is automatic**: with no `GOOGLE_API_KEY`/`GEMINI_API_KEY` the
  server runs a deterministic **offline** planner (keyword → tool) so the full
  request → permission → device-action → reply loop works without any external
  service. Set `GOOGLE_API_KEY` (in `backend/.env` or the environment) to switch
  to the real Gemini-powered ADK `LlmAgent`. Check the active mode at
  `GET /api/health`.
- **Web permission gotchas**: geolocation, notifications and clipboard only work
  in a secure context — `http://localhost` counts, a bare IP does not. Some of
  these (clipboard write, notifications) require a user gesture, so trigger them
  from a click, not programmatically. In headless-ish cloud Chrome, geolocation
  may error even when allowed; the app handles this gracefully.
- **Two permission layers**: the in-app "Allow device action?" dialog is the
  agent-level consent gate and is always shown; the underlying OS/browser
  permission (e.g. geolocation) is a second prompt triggered by the plugin.
- **Two tool categories** share one consent flow. `executor: "client"` tools run
  on the device (`app/lib/device/device_service.dart`); `executor: "server"` tools
  ("Jarvis" automation: `run_command`, file I/O, `scrape_url`, `http_request`,
  `web_search`, `watch_url`/`check_watches`) run on the backend
  (`backend/device_agent/automation_tools.py`) and are invoked by the client via
  `POST /api/actions/execute` **only after** the user approves them. Tools flagged
  `danger` get an extra warning in the dialog.
- **Sandbox**: `run_command` and file tools are confined to
  `backend/.jarvis_workspace/` (git-ignored; override with `JARVIS_WORKSPACE`).
  `run_command` runs real shell commands on the backend with a timeout — safe in
  this dev VM, but note it is genuinely powerful.
- **Adding a capability** means editing these in sync:
  `backend/device_agent/tools_spec.py` (spec, with `executor`/`danger`) +
  `agent.py` (ADK tool function) + the implementation (server:
  `automation_tools.py`; device: `device_service.dart`). The offline planner
  (`offline_planner.py`) also needs a rule if you want it routable without an LLM.
- The `web`-server device serves at `0.0.0.0:8080`; `GET /` returns 200 (a `HEAD`
  request returns 404 — that's expected, not a failure).
