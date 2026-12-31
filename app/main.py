import asyncio
import hmac
import logging
import os
import uuid
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import FileResponse, JSONResponse

from .safety import has_injection, redact
from .schemas import AssistantResponse, Needs, RequirementRequest
from .sessions import Sessions
from .tools_client import McpTools
from .workflow import build

log = logging.getLogger("assistant")
UI = Path(__file__).resolve().parent.parent / "static" / "index.html"


def create_app(tools=None, db_path=None):
    store = Sessions(db_path or os.getenv("SESSION_DB", "sessions.db"))
    graph = build(tools or McpTools())
    locks = [asyncio.Lock() for _ in range(64)]  # fixed size; per process, run one worker
    key = os.getenv("APP_API_KEY", "")
    app = FastAPI(title="CXone Implementation Assistant", version="1.0.0")

    def auth(x_api_key: str = Header(default="")):
        if key and not hmac.compare_digest(x_api_key.encode(), key.encode()):
            raise HTTPException(401, "invalid or missing API key")

    @app.exception_handler(Exception)
    async def unexpected(request, exc):
        request_id = uuid.uuid4().hex
        log.error("request %s failed: %s", request_id, type(exc).__name__)
        return JSONResponse({"detail": "internal error", "request_id": request_id}, 500)

    @app.get("/", include_in_schema=False)
    def ui():
        return FileResponse(UI)

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.post("/v1/requirements", response_model=AssistantResponse, dependencies=[Depends(auth)])
    async def submit(body: RequirementRequest):
        if has_injection(body.message):
            raise HTTPException(422, "message contains a suspicious instruction")
        sid = body.session_id or uuid.uuid4().hex
        async with locks[hash(sid) % len(locks)]:
            session = store.get(sid)
            if body.session_id and session is None:
                raise HTTPException(404, "unknown session")
            session = session or {"needs": {}, "history": []}
            message = redact(body.message)[0]
            out = await graph.ainvoke({"message": message, "needs": Needs(**session["needs"])})
            response = AssistantResponse(
                session_id=sid, request_id=uuid.uuid4().hex, needs=out["needs"], **out["result"]
            )
            session["needs"] = out["needs"].model_dump()
            session["history"] = [
                *session["history"],
                {"request_id": response.request_id, "message": message, "status": response.status},
            ][-50:]
            store.save(sid, session)
        return response

    @app.get("/v1/sessions/{session_id}", dependencies=[Depends(auth)])
    def history(session_id: str):
        if (session := store.get(session_id)) is None:
            raise HTTPException(404, "unknown session")
        return session

    return app
