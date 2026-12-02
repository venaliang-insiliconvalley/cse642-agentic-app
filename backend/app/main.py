"""FastAPI app: wires state, inference and storage together and streams over SSE."""
from dotenv import load_dotenv

load_dotenv()

import uuid  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
from contextlib import asynccontextmanager  # noqa: E402

import httpx  # noqa: E402
import psycopg  # noqa: E402
from fastapi import FastAPI, HTTPException, Request, Response, Query  # noqa: E402
from pydantic import BaseModel  # noqa: E402
from sse_starlette.sse import EventSourceResponse  # noqa: E402

from . import state, storage, production  # noqa: E402
from .career.graph import compile_with_memory  # noqa: E402
from .career.llm import CoachContext, load_models, verify_api_key  # noqa: E402
from .inference import ModelError, llm_mode, model_info, stream_answer  # noqa: E402

@asynccontextmanager
async def lifespan(app):
    production.validate()
    yield


app = FastAPI(title="Vena Silicon Valley Guide", lifespan=lifespan)


@app.get("/api/health")
def health(request: Request, response: Response) -> dict:
    response.headers["Cache-Control"] = "no-store"
    if production.enabled():
        production.set_session(request, response)
    return {"ok": True, "db": storage.db_ok(), "llm": llm_mode(), **model_info()}


@app.get("/api/ready")
def ready() -> dict:
    if not storage.db_ok():
        raise HTTPException(503, "Database unavailable.")
    return {"ok": True}


@app.get("/api/chat")
async def chat(request: Request, session_id: str = Query(max_length=100), prompt: str = Query(min_length=1, max_length=2000)):
    if not prompt.strip():
        raise HTTPException(400, "Please enter a question.")
    if production.enabled():
        session_id = production.require_session(request)
        try:
            allowed = storage.reserve_chat(session_id, int(os.getenv("CHAT_DAILY_LIMIT", "100")), int(os.getenv("CHAT_SESSION_MINUTE_LIMIT", "6")))
            if not allowed:
                raise HTTPException(429, "Chat request limit reached. Please try again later.")
            context = storage.recent_messages(session_id)
        except psycopg.Error:
            raise HTTPException(503, "Chat storage is unavailable. Please try again later.") from None
        context.append({"role": "user", "content": prompt})
    else:
        state.add(session_id, "user", prompt)
        context = state.history(session_id)[-12:]
    user_saved = storage.save_message(session_id, "user", prompt)
    if production.enabled() and not user_saved:
        raise HTTPException(503, "Could not save the question. Please try again later.")

    async def events():
        answer = ""
        try:
            async for piece in stream_answer(context):
                answer += piece
                yield {"event": "token", "data": piece}
        except ModelError as exc:
            yield {"event": "failure", "data": str(exc)}
            return
        if not production.enabled():
            state.add(session_id, "assistant", answer)
        assistant_saved = storage.save_message(session_id, "assistant", answer)
        yield {"event": "done", "data": json.dumps({"saved": user_saved and assistant_saved})}

    return EventSourceResponse(events())


# ---------- Session 9: Career Companion intake (LangGraph) ----------

coach_graph = compile_with_memory()  # in-memory checkpointer: restarts forget threads (Session 12 makes it durable)


class CoachTurn(BaseModel):
    thread_id: str | None = None
    model: str = "offline"
    api_key: str = ""  # used for this request only: goes into runtime context, never into State
    resume_text: str = ""
    answer: str | None = None


class ApiKeyCheck(BaseModel):
    api_key: str


@app.get("/api/models")
def models() -> dict:
    return load_models()


@app.post("/api/coach/test-key")
def test_coach_api_key(check: ApiKeyCheck) -> dict:
    if production.enabled():
        raise HTTPException(404, "This development feature is not available in the public preview.")
    try:
        verify_api_key(check.api_key)
    except ValueError as e:
        raise HTTPException(400, str(e)) from None
    except httpx.HTTPStatusError as e:
        raise HTTPException(502, f"OpenRouter could not verify this key (HTTP {e.response.status_code}).") from None
    except httpx.RequestError:
        raise HTTPException(502, "Could not reach OpenRouter to verify this key.") from None
    return {"ok": True}


@app.post("/api/coach")
def coach(turn: CoachTurn) -> dict:
    if production.enabled():
        raise HTTPException(404, "This development feature is not available in the public preview.")
    thread_id = turn.thread_id or str(uuid.uuid4())
    update: dict = {"intake_answers": [turn.answer] if turn.answer is not None else []}
    if turn.resume_text.strip():
        update["resume_text"] = turn.resume_text
    try:
        out = coach_graph.invoke(
            update,
            {"configurable": {"thread_id": thread_id}},
            context=CoachContext(model=turn.model, openrouter_api_key=turn.api_key),
        )
    except ValueError as e:
        raise HTTPException(400, str(e)) from None
    except Exception as e:  # model or network failure: report it without echoing the request
        raise HTTPException(502, f"The model call failed: {type(e).__name__}") from None
    return {
        "thread_id": thread_id,
        "question": out.get("pending_question", ""),
        "path": out.get("intake_path"),
        "profile": out.get("profile"),
        "errors": out.get("errors", []),
    }


production.mount_frontend(app)
