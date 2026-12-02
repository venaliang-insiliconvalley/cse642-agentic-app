#!/bin/sh
set -eu
python -m app.migrate
# One process; no reload. Do not log GET query strings containing chat questions.
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8080}" --workers 1 --no-access-log
