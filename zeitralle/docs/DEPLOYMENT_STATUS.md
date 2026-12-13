# TimeStamps – Deployment-Status & Betriebspfade

Dieses Dokument dokumentiert die aktive Self-Hosted-Betriebstopologie von **TimeStamps** (ohne produktive Geheimwerte, IPs oder Hostnamen).

---

## Aktive Komponenten

| Komponente | Technologie | Hinweise |
|---|---|---|
| Datenbank | PostgreSQL 16 (`postgres:16-alpine`) | Persistentes Volume, tägliches GoBD-`pg_dump`-Backup + Restore-Gate |
| Cache / Rate-Limit | Redis 7 (`redis:7-alpine`) | Zentrales Rate-Limiting über Uvicorn-Worker |
| Backend API | FastAPI (Python 3.12, SQLAlchemy async, Alembic) | Least-Privilege-DB-Rolle (`harden_db_role.sh`) |
| Frontend | React 18 + Vite + Tailwind CSS | Statisches Build-Artefakt über Nginx |
| Reverse Proxy | Host-Nginx oder Caddy | TLS 1.2/1.3, `X-Forwarded-For`-Härtung, `client_max_body_size 15m;` |

---

## Release-Prozess

Siehe [`deployment/RELEASE.md`](deployment/RELEASE.md) (Sync → Build → Backup → Rehearsal-DB → Rehearsal-Migration → Rehearsal-Smoke → Prod-Migration → Container-Swap → Prod-Smoke → Cleanup).
