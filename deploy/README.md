# Production release and local verification

The production image combines the compiled React frontend and FastAPI backend.
One origin serves `/`, `/ask`, `/assets/*`, and `/api/*`. It does not run Vite or
Uvicorn reload. It runs as an unprivileged user and reads secrets at runtime.
The original `docker-compose.yml` remains the development setup on port 5173.

## Local production preview

The local release uses port **15173**, a separate Compose project, and its own
database volume. It does not migrate or replace your development database.

1. Copy `.env.production.example` to `.env.production` if the local file does not
   already exist. Fill `POSTGRES_PASSWORD` and `SESSION_SECRET` using separate
   random values (at least 32 characters, URL-safe). Preserve these values on
   subsequent starts. This file is ignored by Git and the image build.
2. Keep the OpenAI key in the existing, ignored `backend/.env`. Never put it in
   `.env.production.example`, the Dockerfile, Git, or a frontend `VITE_` variable.
3. From the repository root, run in PowerShell:

```powershell
$env:PATH = "$env:LOCALAPPDATA/Programs/DockerDesktop/resources/bin;$env:PATH"
docker compose --env-file .env.production -f compose.production.yml up -d --build --wait
```

Open **http://localhost:15173** and **http://localhost:15173/ask**.
Use `localhost` consistently so the browser's session cookie stays on one host.
This preview binds only to `127.0.0.1`; it is not a public deployment.

```powershell
# Status
docker compose --env-file .env.production -f compose.production.yml ps
# Stop while keeping the database
docker compose --env-file .env.production -f compose.production.yml stop
# Start again
docker compose --env-file .env.production -f compose.production.yml up -d --wait
```

Do not use `down -v` if you want to keep the database. A database password change
in `.env.production` does not update an already initialized Postgres volume.

## Startup and database initialization

`deploy/start.sh` applies versioned SQL migrations, then starts Uvicorn using the
hosting provider's `PORT` (default 8080). Migrations run in one transaction under a
Postgres advisory lock. An application-owned ledger records filenames/checksums;
restarts do not reapply migrations. Do not edit an applied migration; add a new one.
Database failure prevents startup rather than serving a partially initialized app.

`/api/ready` returns 200 only when the messages table is accessible, otherwise 503.
Use this as the hosting health check. `/api/health` provides browser chat status
and establishes the browser session cookie.

## Sessions and public-preview limits

- Production ignores the client-supplied conversation ID and uses a server-signed,
  HttpOnly, SameSite=Strict cookie. Keep `SESSION_SECRET` stable across restarts and
  replicas. By default the cookie requires HTTPS.
- The local Compose override sets `COOKIE_SECURE=false` only for local HTTP.
  Set it to **true** on a public HTTPS service.
- Recent model context is restored from Postgres (up to 12 messages and 12,000
  characters). The UI does not yet display the full historical transcript.
- Each input is limited to 2,000 characters. Model output limits remain in
  `backend/config/models.yaml` (currently 800 tokens).
- `CHAT_DAILY_LIMIT=100` caps model attempts per UTC day for the entire deployment.
  `CHAT_SESSION_MINUTE_LIMIT=6` caps attempts per browser session per UTC minute.
  Postgres makes both counters atomic and persistent across replicas/restarts.
  Failed model attempts also count. A database outage blocks new production chats.
- These are request/token safeguards, **not an exact dollar spending cap**. Configure
  provider billing controls and monitor usage before sharing a public link. Browser
  resets can bypass a per-session limit but cannot bypass the global daily ceiling.
- This is an anonymous class preview, not a full account/login system. The legacy
  Career Companion `/coach` UI and key-taking endpoints stay in development and are
  unavailable in this production preview.
- Questions/replies are stored in the deployment database; the chat UI discloses
  storage and cloud-model processing. There is no public message-history endpoint.
  Contact collection and knowledge retrieval are not part of this release step.

## Render configuration for the next deployment step

Do not use the development Dockerfiles or development Compose file on the host.
Create a Postgres database and a **Docker Web Service** in the same region.
Select the reviewed Git branch after the code has been pushed.

| Setting | Value |
| --- | --- |
| Build context / root directory | Repository root (leave Render root directory blank) |
| Dockerfile path | `./Dockerfile.production` |
| Docker command | Leave blank; the image provides startup/migrations |
| Health check | `/api/ready` |
| `DATABASE_URL` | Managed database connection string, with provider-required TLS settings |
| `OPENAI_API_KEY` | Paste privately into the hosting environment settings |
| `SESSION_SECRET` | Generate a separate random secret of at least 32 characters |
| `COOKIE_SECURE` | `true` |
| `CHAT_DAILY_LIMIT` | `100` initially; tune for the class pilot |
| `CHAT_SESSION_MINUTE_LIMIT` | `6` initially |

`APP_ENV=production` and `FRONTEND_DIST=/app/public` are set by the image. Render
supplies `PORT`. Configure runtime secrets in the host dashboard; do not add secret
build arguments. Use an empty cloud database first: local records are not copied.
Do not expose Postgres to website visitors. Review the host's current service and
database prices/expiry rules before creating resources. No cloud resource is
created by building or running this local image.

Root `.dockerignore` excludes local `.env` files and private/reference directories.
The final image copies only backend runtime code, model configuration, migrations,
and compiled public frontend files. A future curated knowledge base needs an
explicit ingestion/deployment design; `my_knowledge` is not copied into the image.

## Acceptance checks

1. `/` and `/ask` render and refresh correctly; JS/CSS assets return 200.
2. `/api/ready` returns 200; unknown `/api/*`, `/.env`, and missing assets return 404.
3. An actual short model question streams to the browser and saves both messages.
4. Restarting web/database preserves messages, model context and valid signed cookies.
5. Offline tests reject missing/forged cookies, cross-site calls, oversized inputs,
   exhausted quotas and unavailable databases before model invocation.
6. The final image runs as UID 10001 and contains no local environment files or keys.

Automated backend checks: `cd backend; uv run pytest`. The existing intake/key-leak
tests remain unchanged. Local release verification does not establish that a cloud
deployment, managed TLS, backups, or external account provisioning has been tested.
