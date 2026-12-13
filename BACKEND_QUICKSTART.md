# TimeStamps Backend API – Quick Start

Das TimeStamps-Backend basiert auf **FastAPI**, **SQLAlchemy 2.0 async (`asyncpg`)**, **Alembic**, **PostgreSQL 16** und **Redis 7**.

---

## 1. Lokale Einrichtung

```bash
cd zeitralle/backend
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.test.example .env
```

Passe für lokale DB-Tests `DATABASE_URL` in `.env` auf eine laufende PostgreSQL-16-Instanz an:

```ini
DATABASE_URL=postgresql+asyncpg://zeiterfassung:<PASSWORT>@localhost:5433/zeiterfassung
JWT_SECRET=<mindestens-32-zeichen-zufall>
```

---

## 2. Migrationen & Dev-Server

```bash
# Alembic-Migrationen bis HEAD ausführen
alembic upgrade head

# API-Server starten
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

- OpenAPI / Swagger UI: `http://127.0.0.1:8000/api/v1/docs`
- Health Check: `http://127.0.0.1:8000/health`

---

## 3. Wichtige API-Bereiche (`/api/v1`)

| Prefix | Funktion |
|---|---|
| `/auth`, `/mfa`, `/passkeys`, `/password-reset` | Eigenes HS256-JWT-Auth, Refresh-Rotation, TOTP-2FA, WebAuthn-Passkeys, Reset |
| `/zeiterfassung`, `/zeitbuchungen`, `/korrekturen` | Kommen/Gehen/Pause, Auftrags-/Leistungsbuchung, GoBD-Storno & Nachkorrektur |
| `/auftraege`, `/auftraege/{id}/standorte`, `/gps` | Auftragsverwaltung, Multi-Pin OSM-Geofencing (Grün/Gelb/Rot), Route-Timeline |
| `/bauakte`, `/regieberichte` | Baustellen-Dokumente (Multi-Upload, Ordner, GoBD-Storno/Audit), digitale Regieberichte |
| `/kolonnen`, `/teams`, `/planer`, `/schichtplan` | Kolonnen, Multi-Kolonnen, Kapazitätsplaner, Schichtzyklen, Live-Monitor |
| `/arbeitszeitkonto`, `/antraege`, `/abwesenheiten`, `/monatsabschluesse` | ArbZG/JArbSchG/MiLoG-Prüfung, Urlaub/Krank (§5 EFZG), Monatsabschluss |
| `/export`, `/datev`, `/lohn-export`, `/audit`, `/gdpr` | GoBD-Z1/Z2/Z3-ZIP, DATEV LODAS/LuG, unveränderliche Audit-Hash-Chain, Art.-15-DSGVO |

---

## 4. Tests & Qualitäts-Checks

```bash
# Contract-Checks (Router/Service/Repository-Schichten)
python -m tests.contract_check

# Unit- & Compatibility-Tests
pytest tests/unit/ tests/compatibility/ -o addopts= -p no:cacheprovider
```
