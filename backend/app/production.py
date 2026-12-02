"""Production-only browser sessions and bounded public chat usage."""
import hashlib
import hmac
import os
import re
import uuid
from pathlib import Path

from fastapi import HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

COOKIE = "vena_session"


def enabled() -> bool:
    return os.getenv("APP_ENV") == "production"


def validate() -> None:
    if not enabled():
        return
    if len(os.getenv("SESSION_SECRET", "")) < 32:
        raise RuntimeError("Production requires SESSION_SECRET with at least 32 characters.")
    if not os.getenv("DATABASE_URL"):
        raise RuntimeError("Production requires DATABASE_URL.")
    dist = Path(os.getenv("FRONTEND_DIST", "/app/public"))
    if not (dist / "index.html").is_file():
        raise RuntimeError("Production frontend build is missing.")
    for name, default in (("CHAT_DAILY_LIMIT", 100), ("CHAT_SESSION_MINUTE_LIMIT", 6)):
        if int(os.getenv(name, default)) < 1:
            raise RuntimeError(f"{name} must be positive.")


def _signature(value: str) -> str:
    return hmac.new(os.environ["SESSION_SECRET"].encode(), value.encode(), hashlib.sha256).hexdigest()


def session(request: Request) -> str | None:
    token = request.cookies.get(COOKIE, "")
    if not re.fullmatch(r"[0-9a-f-]{36}\.[0-9a-f]{64}", token):
        return None
    value, _, signature = token.partition(".")
    if not hmac.compare_digest(_signature(value), signature):
        return None
    try:
        return str(uuid.UUID(value))
    except ValueError:
        return None


def set_session(request: Request, response) -> None:
    if session(request):
        return
    value = str(uuid.uuid4())
    response.set_cookie(
        COOKIE, f"{value}.{_signature(value)}", httponly=True,
        secure=os.getenv("COOKIE_SECURE", "true").lower() == "true",
        samesite="strict", max_age=86400, path="/",
    )


def require_session(request: Request) -> str:
    # Do not trust user-supplied forwarding headers or session IDs for isolation.
    if request.headers.get("sec-fetch-site") == "cross-site":
        raise HTTPException(403, "Please use the chat on this website.")
    value = session(request)
    if not value:
        raise HTTPException(403, "Please refresh the page to start a chat session.")
    return value


def mount_frontend(app) -> None:
    dist_setting = os.getenv("FRONTEND_DIST")
    if not dist_setting:
        return
    dist = Path(dist_setting)
    app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

    async def page():
        return FileResponse(dist / "index.html", headers={"Cache-Control": "no-cache"})

    for path in ("/", "/ask"):
        app.add_api_route(path, page, methods=["GET"], include_in_schema=False)
