"""Storage layer: saves messages to local Supabase (Postgres). Failures never break the chat."""
import logging
import os
from datetime import datetime, timedelta, timezone

import psycopg

log = logging.getLogger("uvicorn.error")

DB_URL = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@127.0.0.1:54322/postgres")


def save_message(session_id: str, role: str, content: str) -> bool:
    try:
        with psycopg.connect(DB_URL, connect_timeout=2) as conn:
            conn.execute(
                "insert into public.messages (session_id, role, content) values (%s, %s, %s)",
                (session_id, role, content),
            )
        return True
    except psycopg.Error:
        log.warning("[storage] message could not be saved")
        return False


def db_ok() -> bool:
    """True when the database answers. Used by /api/health."""
    try:
        with psycopg.connect(DB_URL, connect_timeout=2) as conn:
            conn.execute("select 1 from public.messages limit 1")
        return True
    except psycopg.Error:
        return False


def recent_messages(session_id: str) -> list[dict]:
    """Restore bounded context for one server-authenticated conversation."""
    with psycopg.connect(DB_URL, connect_timeout=5) as conn:
        rows = conn.execute(
            "select role, content from public.messages where session_id=%s order by id desc limit 12",
            (session_id,),
        ).fetchall()
    result = []
    remaining = 12000
    for role, content in rows:
        if len(content) > remaining:
            break
        result.append({"role": role, "content": content})
        remaining -= len(content)
    return list(reversed(result))


def reserve_chat(session_id: str, daily_limit: int, minute_limit: int) -> bool:
    """Reserve a model attempt atomically; fail closed on database errors.

    The global daily ceiling is shared by all browsers. Attempts count even when
    inference fails. This bounds request volume, not an exact dollar amount.
    """
    now = datetime.now(timezone.utc)
    day = now.replace(hour=0, minute=0, second=0, microsecond=0)
    minute = now.replace(second=0, microsecond=0)
    buckets = [(f"day:{day.isoformat()}", daily_limit, day + timedelta(days=1)),
               (f"minute:{session_id}:{minute.isoformat()}", minute_limit, minute + timedelta(minutes=1))]
    with psycopg.connect(DB_URL, connect_timeout=5) as conn:
        conn.execute("select pg_advisory_xact_lock(642599)")
        conn.execute("delete from public.chat_usage where expires_at <= %s", (now,))
        for bucket, limit, _ in buckets:
            row = conn.execute("select requests from public.chat_usage where bucket=%s", (bucket,)).fetchone()
            if row and row[0] >= limit:
                return False
        for bucket, _, expires in buckets:
            conn.execute("insert into public.chat_usage (bucket, requests, expires_at) values (%s, 1, %s) on conflict (bucket) do update set requests=chat_usage.requests+1", (bucket, expires))
    return True
