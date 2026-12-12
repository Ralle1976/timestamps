# Deployment Information

## Server: <APP-SERVER> (<SERVER-IP>)
## Domain: https://zeit.example.com
## Workspace: /opt/zeiterfassung/repo
## Database: Supabase (<LEGACY-PROJECT-ID>)
## Last Updated: 2026-08-17

## Status: ✅ LIVE

- **Frontend:** https://zeit.example.com → 127.0.0.1:5174 (container nginx)
- **Backend:** https://zeit.example.com/api/v1 → 127.0.0.1:8001 (FastAPI)
- **Health:** https://zeit.example.com/health → 200
- **Auth:** `/api/v1/*` endpoints require Bearer-JWT with `tenant_id` claim
- **SSL:** Let's Encrypt cert via certbot (auto-renewal active)
- **Reverse Proxy:** Host-nginx (shared with 12 other domains on this server)

## Stack on server

- `/opt/zeiterfassung/repo/` — git clone of main (live: `auto/session-2026-08-04-*`)
- `/opt/zeiterfassung/zeitralle/.env` — secrets (gitignored, 19 keys)
- `/opt/zeiterfassung/zeitralle/docker-compose.server.yml` — loopback-only deployment
- `/opt/zeiterfassung/data/` — persistent volume for backend
- `/etc/nginx/sites-available/zeiterfassung` — host-vhost (managed alongside other domains)

## Container layout

```
zeiterfassung-backend  →  127.0.0.1:8001:8000  (FastAPI)
zeiterfassung-frontend →  127.0.0.1:5174:80    (nginx serving SPA)
```

Neither container binds 80/443 directly — the host-nginx handles TLS and routing.
This matches the pattern used by reiselog, thai-spa, qr-portal, and other projects.

## How to deploy (server-side)

```bash
ssh root@<SERVER-IP>
cd /opt/zeiterfassung/repo
git fetch origin && git reset --hard origin/main
cd zeitralle
docker compose -f docker-compose.server.yml --env-file .env up -d --build
docker logs zeiterfassung-backend --tail=20
curl http://127.0.0.1:8001/health  # 200 expected
```

After backend changes, only the backend container needs to be rebuilt:
```bash
docker compose -f docker-compose.server.yml --env-file .env up -d --build backend
```

## Environment Variables

See `zeitralle/backend/.env.example` for the full list. Critical keys:

- `DATABASE_URL` (Supabase Postgres async-DSN)
- `JWT_SECRET` (HS256 shared secret)
- `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`
- `VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY` (baked at frontend build time)
- `VITE_API_URL=https://zeit.example.com/api/v1`
- `BACKEND_CORS_ORIGINS=["https://zeit.example.com"]`

## Outstanding technical debt

- **Supabase Custom Claims Hook** still not configured → without it, real Supabase JWTs
  lack `tenant_id` and the backend returns 401. Implementation documented in
  `CHANGELOG_AUTH_MIDDLEWARE.md` (was the original "Auth Bug" mentioned on 28.03.2026).
- Frontend on port 5173 (the existing nginx `location /` proxy) was kept to avoid
  breaking anything else; the new container listens on 5174 because that's what
  the freshly-rolled frontend image binds.
- Disk usage on host: 81% (377 GB free of 2 TB) — be careful with Docker build cache.
- 4 stale migration files in `backend/app/db/database.py` AsyncPG/NullPool handling
  need a real migration setup (Alembic is referenced but never run).

## Notes on the original "Auth Bug"

The bug report from 28.03.2026 turned out to have **three cascading root causes**,
not one. Each would have made the entire API invisible by itself:

1. **`schemas/__init__.py`** referenced 3 non-existent class names
   (NotificationResponse, RemediationResponse, DataBreachListResponse),
   causing the full router-import chain to fail.
   → fixed in commit `9c59f8c`.

2. **`app/main.py`** wrapped the api_router import in `try/except ImportError: api_router = None`.
   This silently swallowed *every* future API-side import error, making them invisible
   at deploy time. Removed the swallow in commit `eeda93b`.

3. **`db/database.py`** passed `pool_size`/`max_overflow` to `create_async_engine` while
   also enabling `NullPool` in production → `TypeError` on app startup → container
   restart loop. Made conditional in commit `eeda93b`.

4. **`requirements.txt`** missing `email-validator`, needed by Pydantic `EmailStr`
   in user schemas. Added in commit `eeda93b`.
