# TimeStamps – Deployment-Architektur & Checkliste

**Aktueller Stack:** Self-Hosted **PostgreSQL 16** + **Redis 7** + **FastAPI (Uvicorn)** + **React 18 (Nginx / Caddy)** via Docker Compose.

---

## 1. Empfohlene Wege

1. **Standard Self-Hosting (Caddy mit Auto-TLS & Nacht-Backup):**
   Siehe [`../SELF_HOSTING.md`](../SELF_HOSTING.md) (`scripts/init-env.sh` + `docker-compose.selfhost.yml`; Erst-Admin via `scripts/seed_admin.py`).
2. **Server-Betrieb hinter Host-Nginx (`127.0.0.1` Backends):**
   Siehe [`deployment/RELEASE.md`](deployment/RELEASE.md) (`docker-compose.server.yml` + `deploy.env` + Rehearsal-DB + Migration + Smoke).
3. **Isolierte Demo-Umgebung:**
   Siehe [`../docker-compose.demo.yml`](../docker-compose.demo.yml) (`DEMO_MODE=true` + `scripts/seed_demo.py --reset`).

---

## 2. Preflight-Checkliste vor jedem Produktiv-Deploy

- [ ] Backend Unit & Compatibility Tests grün (`pytest tests/unit/ tests/compatibility/ -o addopts= -p no:cacheprovider`)
- [ ] Zero-Leak-Prüfung bestanden (`python scripts/check_zero_leak.py --mode tree --fail-on-findings`)
- [ ] Frontend Lint, Type-Check, Unit-Tests & Build grün (`npm run lint`, `npx tsc --noEmit`, `npm run test:run`, `npm run build`)
- [ ] Alembic Einzelkopf verifiziert (`alembic heads`)
- [ ] Backup vor DDL erstellt (`scripts/server_backup.sh`)
- [ ] Rehearsal-DB + Migration (inkl. Downgrade/Upgrade-Test) + Rehearsal-Smoke grün
- [ ] Produktions-Migration (`scripts/run_migration.sh`), Container-Swap und Prod-Smoke (`/health`, Login, Kernflows) grün
- [ ] Host-Nginx `client_max_body_size 15m;` konfiguriert (für Bauakte-Uploads bis 10 MB)
