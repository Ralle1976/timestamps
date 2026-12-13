# TimeStamps – Quick Start & Lokaler Einstieg

**Mandantenfähiges Zeiterfassungs-, Auftrags- und Einsatzplanungssystem**
Architektur: React 18 (Vite + Tailwind CSS) + FastAPI (Python 3.12) + PostgreSQL 16 + Redis 7

---

## Voraussetzungen

- **Docker & Docker Compose v2** (für den kompletten lokalen Stack / Self-Hosting)
- **Python 3.11+** (für direkte Backend-Entwicklung & `pytest`)
- **Node.js 22+ / 24** & **npm** (für Frontend-Entwicklung, `vitest`, `eslint`, Vite Build)

---

## 1. Schnellstart mit Docker Compose (PostgreSQL 16 + Redis 7 + App)

```bash
cd zeitralle
cp .env.example .env
# In .env mindestens DB_PASSWORD und JWT_SECRET setzen (oder ./scripts/init-env.sh nutzen)
docker compose up -d --build
```

Nach dem Start erreichbar unter:
- **Frontend:** `http://localhost:5173`
- **Backend API & Swagger:** `http://localhost:8000/api/v1/docs`
- **Health Check:** `http://localhost:8000/health`

---

## 2. Backend lokal ausführen & testen

```bash
cd zeitralle/backend
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.test.example .env
# Datenbank-Migrationen ausführen (PostgreSQL vorausgesetzt):
alembic upgrade head

# Unit- & Compatibility-Tests (laufen ohne Live-DB):
pytest tests/unit/ tests/compatibility/ -o addopts= -p no:cacheprovider

# Entwicklungsserver starten:
uvicorn app.main:app --reload --port 8000
```

---

## 3. Frontend lokal ausführen & testen

```bash
cd zeitralle/frontend
npm ci
npm run dev           # Vite Dev Server auf http://localhost:5173
npm run lint          # ESLint (--max-warnings 0)
npx tsc --noEmit      # TypeScript-Prüfung
npm run test:run      # Vitest Unit-Tests
npm run build         # Produktions-Build + CSS-Budget-Check
```

---

## Weiterführende Anleitungen

- **5-Minuten-Self-Hosting (Server + HTTPS + Backups):** [`zeitralle/SELF_HOSTING.md`](zeitralle/SELF_HOSTING.md)
- **Backend-API Einstieg:** [`BACKEND_QUICKSTART.md`](BACKEND_QUICKSTART.md)
- **Produktions-Deployment:** [`DEPLOYMENT.md`](DEPLOYMENT.md)
