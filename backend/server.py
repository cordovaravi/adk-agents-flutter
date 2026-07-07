"""FastAPI server bridging the Flutter app and the ADK device agent.

Protocol (same shape in both ADK and offline mode):

  POST /api/chat            {conversation_id, message}
      -> {conversation_id, mode, reply, pending_actions:[{id,name,args,
          permission,permission_label}]}

  POST /api/actions/result  {conversation_id, results:[{id,name,status,data}]}
      -> {conversation_id, mode, reply, pending_actions:[...]}

If ``pending_actions`` is non-empty the client must, for each action, ask the
user for permission, run the matching on-device API, and POST the results back.
The loop repeats until ``pending_actions`` is empty.
"""

from __future__ import annotations

import os
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from device_agent import automation_tools, offline_planner
from device_agent.tools_spec import (
    TOOL_SPECS,
    TOOL_SPECS_BY_NAME,
    action_meta,
)

APP_NAME = "device_mate"
USER_ID = "local-user"


def _has_llm_key() -> bool:
    return bool(
        os.environ.get("GOOGLE_API_KEY")
        or os.environ.get("GEMINI_API_KEY")
        or os.environ.get("GOOGLE_GENAI_USE_VERTEXAI", "").lower() in ("1", "true")
    )


MODE = "adk" if _has_llm_key() else "offline"

app = FastAPI(title="DeviceMate ADK backend", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# --- ADK runtime (only initialised when a model key is present) -------------
_runner = None
_session_service = None
_known_sessions: set[str] = set()


def _get_runner():
    global _runner, _session_service
    if _runner is None:
        from google.adk.runners import Runner
        from google.adk.sessions import InMemorySessionService

        from device_agent.agent import build_agent

        _session_service = InMemorySessionService()
        _runner = Runner(
            agent=build_agent(),
            app_name=APP_NAME,
            session_service=_session_service,
        )
    return _runner


async def _ensure_session(conversation_id: str) -> None:
    if conversation_id in _known_sessions:
        return
    _get_runner()
    await _session_service.create_session(
        app_name=APP_NAME, user_id=USER_ID, session_id=conversation_id
    )
    _known_sessions.add(conversation_id)


async def _drain(conversation_id: str, new_message) -> tuple[str, list[dict[str, Any]]]:
    """Run the agent until it pauses, returning (reply_text, pending_actions)."""
    runner = _get_runner()
    reply_parts: list[str] = []
    pending: list[dict[str, Any]] = []

    async for event in runner.run_async(
        user_id=USER_ID, session_id=conversation_id, new_message=new_message
    ):
        long_running_ids = set(event.long_running_tool_ids or [])
        content = event.content
        if not content or not content.parts:
            continue
        for part in content.parts:
            if getattr(part, "text", None) and event.author != "user":
                reply_parts.append(part.text)
            fc = getattr(part, "function_call", None)
            if fc is not None and (fc.id in long_running_ids or not long_running_ids):
                if fc.name in TOOL_SPECS_BY_NAME:
                    pending.append(
                        {
                            "id": fc.id,
                            "name": fc.name,
                            "args": dict(fc.args or {}),
                            **action_meta(fc.name),
                        }
                    )
    return "\n".join(p.strip() for p in reply_parts if p.strip()), pending


# --- Request/response models ----------------------------------------------
class ChatRequest(BaseModel):
    conversation_id: str
    message: str


class ActionResult(BaseModel):
    id: str
    name: str
    status: str = "ok"  # ok | denied | error
    data: dict[str, Any] = {}


class ActionResultsRequest(BaseModel):
    conversation_id: str
    results: list[ActionResult]


class ExecuteRequest(BaseModel):
    conversation_id: str = "default"
    id: str = ""
    name: str
    args: dict[str, Any] = {}


# --- Endpoints -------------------------------------------------------------
@app.get("/api/health")
def health() -> dict[str, Any]:
    return {"status": "ok", "mode": MODE}


@app.get("/api/tools")
def tools() -> dict[str, Any]:
    return {
        "mode": MODE,
        "tools": [
            {
                "name": s.name,
                "description": s.description,
                "permission": s.permission,
                "permission_label": s.permission_label,
                "params": [
                    {
                        "name": p.name,
                        "type": p.type,
                        "description": p.description,
                        "required": p.required,
                        "default": p.default,
                    }
                    for p in s.params
                ],
            }
            for s in TOOL_SPECS
        ],
    }


@app.post("/api/actions/execute")
async def execute_action(req: ExecuteRequest) -> dict[str, Any]:
    """Run a server-side automation tool after the user approved it on the client.

    Device (client-executed) tools are never routed here.
    """
    spec = TOOL_SPECS_BY_NAME.get(req.name)
    if spec is None or spec.executor != "server":
        return {"id": req.id, "name": req.name, "status": "error", "data": {"error": "Not a server-side tool."}}
    data = await automation_tools.execute(req.name, req.args)
    status = "error" if data.get("status") == "error" else "ok"
    return {"id": req.id, "name": req.name, "status": status, "data": data}


@app.post("/api/chat")
async def chat(req: ChatRequest) -> dict[str, Any]:
    if MODE == "adk":
        from google.genai import types

        await _ensure_session(req.conversation_id)
        msg = types.Content(role="user", parts=[types.Part(text=req.message)])
        reply, pending = await _drain(req.conversation_id, msg)
        if not pending and not reply:
            reply = "Okay!"
        return {
            "conversation_id": req.conversation_id,
            "mode": MODE,
            "reply": reply,
            "pending_actions": pending,
        }

    # Offline mode.
    pending = offline_planner.plan(req.message)
    reply = "" if pending else offline_planner.greeting_reply(req.message)
    if pending:
        reply = "On it — I need your permission to use your device for this."
    return {
        "conversation_id": req.conversation_id,
        "mode": MODE,
        "reply": reply,
        "pending_actions": pending,
    }


@app.post("/api/actions/result")
async def actions_result(req: ActionResultsRequest) -> dict[str, Any]:
    if MODE == "adk":
        from google.genai import types

        await _ensure_session(req.conversation_id)
        parts = []
        for r in req.results:
            response: dict[str, Any] = {"status": r.status}
            response.update(r.data or {})
            parts.append(
                types.Part(
                    function_response=types.FunctionResponse(
                        id=r.id, name=r.name, response=response
                    )
                )
            )
        msg = types.Content(role="user", parts=parts)
        reply, pending = await _drain(req.conversation_id, msg)
        if not pending and not reply:
            reply = "Done."
        return {
            "conversation_id": req.conversation_id,
            "mode": MODE,
            "reply": reply,
            "pending_actions": pending,
        }

    # Offline mode.
    reply = offline_planner.summarize([r.model_dump() for r in req.results])
    return {
        "conversation_id": req.conversation_id,
        "mode": MODE,
        "reply": reply,
        "pending_actions": [],
    }
