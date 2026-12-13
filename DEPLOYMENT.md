# TimeStamps – Deployment-Leitfaden (Self-Hosted PostgreSQL 16)

TimeStamps läuft **100 % eigenständig** auf einem Linux-Host (Docker Compose mit PostgreSQL 16, Redis 7, FastAPI und React/Nginx bzw. Caddy). Externe Cloud-BaaS-Dienste werden nicht verwendet.

---

## Deployment-Profile im Überblick

| Profil | Compose-Datei | Einsatzzweck |
|---|---|---|
| **Standard Self-Hosting (mit automatischem HTTPS)** | [`zeitralle/docker-compose.selfhost.yml`](zeitralle/docker-compose.selfhost.yml) | Empfohlen für eigene Firmenserver (Caddy TLS, Backups, PostgreSQL 16, Redis 7) |
| **Dediziertes Server-Deployment (Host-Nginx)** | [`zeitralle/docker-compose.server.yml`](zeitralle/docker-compose.server.yml) | Server hinter externem Host-Nginx (`127.0.0.1:5174` / `127.0.0.1:8001`), siehe [`zeitralle/docs/deployment/RELEASE.md`](zeitralle/docs/deployment/RELEASE.md) |
| **Isolierte Demo-Umgebung** | [`zeitralle/docker-compose.demo.yml`](zeitralle/docker-compose.demo.yml) | Getrennte Demo-Instanz mit `DEMO_MODE=true` und `scripts/seed_demo.py --reset` |
| **Lokale Entwicklung** | [`zeitralle/docker-compose.yml`](zeitralle/docker-compose.yml) | Lokaler Voll-Stack unter `http://localhost:5173` & `http://localhost:8000` |

---

## Erforderliche Konfigurationsvariablen

Vollständige Vorlagen liegen in [`zeitralle/.env.example`](zeitralle/.env.example) und [`zeitralle/backend/.env.example`](zeitralle/backend/.env.example):

- `DB_PASSWORD`: Passwort der PostgreSQL-16-Datenbank
- `JWT_SECRET`: Kryptografisch zufälliger HS256-Schlüssel (mind. 32 Zeichen; nie im laufenden Betrieb unbedacht rotieren)
- `SETTINGS_ENCRYPTION_KEY`: 44-stelliger Fernet-Schlüssel für verschlüsselte Mandanten-SMTP-Passwörter (`scripts/ensure_settings_key.sh`)
- `FRONTEND_URL` & `BACKEND_CORS_ORIGINS`: Öffentliche Ziel-Domain (z. B. `https://zeit.example.com`)
- `VITE_API_BASE_URL`: Build-Argument für das Frontend (leer für Same-Origin-Proxy oder `https://zeit.example.com`)
- Optional `SMTP_*`, `EMAIL_FROM`, `VAPID_*`

---

## Rehearsal- & Release-Ablauf für Produktiv-Updates

Vor jedem Produktiv-Update gelten verbindlich die Phasen aus [`zeitralle/docs/deployment/RELEASE.md`](zeitralle/docs/deployment/RELEASE.md):

1. **Repo-Sync & Docker-Build** (`docker compose -f docker-compose.server.yml build`)
2. **GoBD-Vollbackup** (`zeitralle/scripts/server_backup.sh`)
3. **Rehearsal-DB & Migrations-Probe** (`zeitralle/scripts/rehearsal_db.sh` + `REHEARSAL=1 scripts/run_migration.sh` + Schema-Drift-/SQL-Objekt-Check)
4. **Rehearsal-Smoke-Test** (`e2e_smoke.py`)
5. **Produktive Migration (`scripts/run_migration.sh`) + Container-Swap + Prod-Smoke**
6. **Least-Privilege-DB-Rolle & Backup-Restore-Test** (`scripts/harden_db_role.sh`, `scripts/server_restore_test.sh`)

> Hinweis für Host-Nginx (Bauakte / Dateiuploads bis 10 MB): In der Nginx-Server-Konfiguration mindestens `client_max_body_size 15m;` setzen (Vorlage: [`zeitralle/nginx/timestamps.example.conf`](zeitralle/nginx/timestamps.example.conf)).
