"""Apply versioned SQL migrations before the production server starts."""
import hashlib
import os
from pathlib import Path

import psycopg


def migrate() -> None:
    directory = Path(os.getenv("MIGRATIONS_DIR", "/app/migrations"))
    files = sorted(directory.glob("*.sql"))
    if not files:
        raise RuntimeError("No database migrations found.")
    with psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=10) as conn:
        # One transaction and a shared lock make simultaneous starts safe.
        conn.execute("select pg_advisory_xact_lock(642598)")
        conn.execute("create table if not exists public.schema_migrations (name text primary key, checksum text not null, applied_at timestamptz not null default now())")
        for file in files:
            sql = file.read_text(encoding="utf-8")
            digest = hashlib.sha256(sql.replace("\r\n", "\n").encode()).hexdigest()
            applied = conn.execute("select checksum from public.schema_migrations where name=%s", (file.name,)).fetchone()
            if applied:
                if applied[0] != digest:
                    raise RuntimeError(f"Applied migration was modified: {file.name}")
                continue
            conn.execute(sql)
            conn.execute("insert into public.schema_migrations (name, checksum) values (%s, %s)", (file.name, digest))
            print(f"Applied migration: {file.name}", flush=True)


if __name__ == "__main__":
    try:
        migrate()
    except Exception:
        # Connection exceptions may include credentials; never echo their text.
        raise SystemExit("Database initialization failed. Check database settings and migration files.") from None
