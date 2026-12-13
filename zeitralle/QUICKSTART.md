# TimeStamps – Quickstart (Lokal mit PostgreSQL 16)

Dieses Dokument beschreibt den lokalen Start ohne Docker-Produktivproxy. Für Server-Deployments siehe [`SELF_HOSTING.md`](SELF_HOSTING.md).

---

## 1. PostgreSQL 16 & Redis 7 starten

Option A — komplett über Docker Compose:

```bash
cd zeitralle
cp .env.example .env
# DB_PASSWORD und JWT_SECRET in .env ausfüllen
docker compose up -d --build
```

Option B — nur DB + Redis via Docker, Backend & Frontend direkt auf dem Host:

```bash
docker run -d --name timestamps-pg -p 5433:5432 \
  -e POSTGRES_USER=zeiterfassung -e POSTGRES_PASSWORD=devpass -e POSTGRES_DB=zeiterfassung \
  postgres:16-alpine
docker run -d --name timestamps-redis -p 6379:6379 redis:7-alpine
```

---

## 2. Backend einrichten & migrieren

```bash
cd zeitralle/backend
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
```

In `zeitralle/backend/.env` prüfen:
```ini
DATABASE_URL=postgresql+asyncpg://zeiterfassung:devpass@localhost:5433/zeiterfassung
JWT_SECRET=<mindestens-32-zeichen-zufallsstring>
REDIS_URL=redis://localhost:6379/0
FRONTEND_URL=http://localhost:5173
BACKEND_CORS_ORIGINS=["http://localhost:5173","http://localhost:3000"]
```

Danach Basis-Schema / Migrationen bis `HEAD` anwenden und starten:

```bash
python -m scripts.testdb.cli setup --yes   # nur bei leerer Test-DB mit Base-SQL
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

Validierung: `http://localhost:8000/health` und `http://localhost:8000/api/v1/docs`.

---

## 3. Frontend starten

```bash
cd zeitralle/frontend
npm ci
npm run dev
```

Frontend läuft auf `http://localhost:5173`.
