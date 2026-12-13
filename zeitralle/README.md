# TimeStamps (v1.0.0)

**Self-hosted Zeiterfassung, Auftrags-/Einsatzplanung, Bauakte & Compliance** — komplett auf **PostgreSQL 16 + Redis 7 + FastAPI + React/TypeScript**.

---

## Schnellstart

- **Produktion / Self-Hosting (5-Minuten-Setup mit Caddy TLS & Nacht-Backup):** Siehe [`SELF_HOSTING.md`](SELF_HOSTING.md)
- **Lokale Docker-Entwicklung:** `cp .env.example .env` → `docker compose up -d --build`
- **Isolierte Demo:** `docker compose -f docker-compose.demo.yml up -d --build` + `scripts/seed_demo.py --reset`
- **Server-Release-Runbook (Rehearsal-DB + Migration + Smoke):** Siehe [`docs/deployment/RELEASE.md`](docs/deployment/RELEASE.md)

---

## Tests & Prüfungen

```bash
# Backend Tests (aus zeitralle/backend, .env.test.example nach .env kopieren)
cp .env.test.example .env
python -m tests.contract_check
pytest tests/unit/ tests/compatibility/ -o addopts= -p no:cacheprovider

# Frontend Checks (aus zeitralle/frontend)
npm ci
npm run lint
npx tsc --noEmit
npm run test:run
npm run build
```

---

## Verzeichnisstruktur (`zeitralle/`)

- `backend/` — FastAPI API, SQLAlchemy-Modelle, Services, Alembic-Migrationen (`migrations/versions/` & `migrations/base_sql/`), Pytest-Suite
- `frontend/` — React 18 + Vite + Tailwind CSS PWA inkl. Theme-Presets, OSM/Leaflet-Karten, Bauakte & Playwright E2E
- `scripts/` — Self-Hosting-Bootstrap (`init-env.sh`), GoBD-Backup & Restore-Gate, Rehearsal-DB, Release-Smoke & Zero-Leak-Scanner (`check_zero_leak.py`)
- `nginx/` — Reverse-Proxy-Konfigurationen (`timestamps.example.conf`, `nginx.conf`)
- `docs/` — Architektur-, Compliance-, Security- und Deployment-Dokumentation
