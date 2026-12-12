# 🚀 TimeStamps - Quick Start & Deployment Guide

**Multi-Tenant Zeiterfassungssystem**
Version: 1.0.0 | Datum: 2025-11-19

---

## 📋 Inhaltsverzeichnis

1. [Voraussetzungen](#voraussetzungen)
2. [Schnellstart (5 Minuten)](#schnellstart-5-minuten)
3. [Supabase Setup](#supabase-setup)
4. [Lokale Entwicklung](#lokale-entwicklung)
5. [Tests ausführen](#tests-ausführen)
6. [Production Deployment](#production-deployment)
7. [Troubleshooting](#troubleshooting)

---

## ✅ Voraussetzungen

### Software installiert

- **Python 3.11+**: `python --version`
- **Node.js 18+**: `node --version`
- **npm 9+**: `npm --version`
- **PostgreSQL 15+** (oder Supabase Account)
- **Git**: `git --version`

### Optional aber empfohlen

- **Docker**: Für containerisierte Deployments
- **Redis**: Für Rate Limiting (kann auch Docker verwenden)

---

## 🏃 Schnellstart (5 Minuten)

Für **sofortiges lokales Testen** ohne Datenbank:

```bash
# 1. Repository klonen (falls noch nicht geschehen)
git clone https://github.com/Ralle1976/timestamps.git
cd Zeiterfassung

# 2. Backend Tests ausführen (funktioniert sofort!)
cd zeitralle/backend
pip install pytest pytest-asyncio faker factory-boy
pytest tests/unit/test_rundung.py -v

# ✅ 50+ kritische Rundungslogik-Tests laufen sofort!
```

Das war's! Die Unit-Tests laufen ohne Datenbank-Setup.

---

## 📦 Supabase Setup

### Schritt 1: Supabase Projekt erstellen

1. **Registrieren/Einloggen**: https://supabase.com
2. **Neues Projekt erstellen**:
   - Organization: Erstellen oder auswählen
   - Name: `zeitralle-production` (oder beliebig)
   - Database Password: **Sicher speichern!**
   - Region: **EU Central (Frankfurt)** ⚠️ DSGVO-konform!
   - Pricing Plan: Free (bis 500MB Datenbank)

3. **Projekt-Credentials kopieren**:
   - Gehe zu: `Project Settings` → `API`
   - Kopiere:
     - Project URL: `https://xxxxx.supabase.co`
     - Anon (public) key: `eyJhbG...`
     - Service Role key: `eyJhbG...` (NUR für Backend!)

### Schritt 2: Datenbank-Schema deployen

```bash
# 1. SQL-Editor öffnen in Supabase Dashboard
# 2. Inhalt von `zeitralle/database/schema.sql` kopieren
# 3. In SQL-Editor einfügen und ausführen

# Alternativ: Mit psql (lokal)
cd zeitralle/database
psql postgresql://postgres:[PASSWORD]@db.[PROJECT-REF].supabase.co:5432/postgres \
  -f schema.sql
```

**Erwartete Ausgabe**: 9 Tabellen erstellt, RLS Policies aktiviert

### Schritt 3: Auth-Provider konfigurieren

In Supabase Dashboard:
- `Authentication` → `Providers`
- **Email Provider**: Aktivieren
- **Email Templates** anpassen (optional):
  - Confirmation: Willkommensnachricht
  - Password Reset: Passwort-zurücksetzen

---

## 💻 Lokale Entwicklung

### Backend Setup (FastAPI)

```bash
# 1. Backend-Verzeichnis
cd zeitralle/backend

# 2. Virtuelle Umgebung erstellen (empfohlen)
python3 -m venv venv
source venv/bin/activate  # Linux/Mac
# venv\Scripts\activate   # Windows

# 3. Dependencies installieren
pip install -r requirements.txt

# 4. Environment-Variablen konfigurieren
cp .env.example .env
nano .env  # oder mit beliebigem Editor

# 5. Folgende Werte in .env eintragen:
# - DATABASE_URL (von Supabase: Connection String → Transaction)
# - SUPABASE_URL (Project URL)
# - SUPABASE_ANON_KEY (Anon key)
# - SUPABASE_SERVICE_ROLE_KEY (Service Role key)
# - JWT_SECRET (bereits generiert: a26ea1595a2315...)

# 6. Backend starten
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

**Erfolg prüfen**:
```bash
# Health Check
curl http://localhost:8000/health
# Erwartete Antwort: {"status":"healthy","timestamp":"..."}

# API Docs öffnen
open http://localhost:8000/api/v1/docs  # Mac
xdg-open http://localhost:8000/api/v1/docs  # Linux
start http://localhost:8000/api/v1/docs  # Windows
```

### Frontend Setup (React + Vite)

```bash
# 1. Frontend-Verzeichnis (neues Terminal!)
cd zeitralle/frontend

# 2. Dependencies installieren
npm install

# 3. Environment-Variablen konfigurieren
cp .env.example .env
nano .env

# 4. Folgende Werte in .env eintragen:
# VITE_SUPABASE_URL=https://xxxxx.supabase.co
# VITE_SUPABASE_ANON_KEY=eyJhbG...
# VITE_API_BASE_URL=http://localhost:8000

# 5. Frontend starten
npm run dev
```

**Erfolg prüfen**:
- Browser öffnet automatisch: http://localhost:5173
- Login-Seite sollte sichtbar sein

### Erste Schritte

1. **Test-Tenant & Admin-User erstellen**:
   ```bash
   # Backend Terminal
   curl -X POST http://localhost:8000/api/v1/auth/register \
     -H "Content-Type: application/json" \
     -d '{
       "email": "admin@example.de",
       "password": "SecurePass123!",
       "password_confirm": "SecurePass123!",
       "first_name": "Max",
       "last_name": "Mustermann",
       "tenant_name": "Test-Firma GmbH"
     }'
   ```

2. **Im Browser einloggen**:
   - Email: `admin@example.de`
   - Password: `SecurePass123!`

3. **Dashboard erkunden**:
   - Clock-In Button testen
   - Teams erstellen
   - Mitarbeiter hinzufügen

---

## 🧪 Tests ausführen

### Backend Tests

```bash
cd zeitralle/backend

# Alle Unit-Tests (sofort lauffähig!)
pytest tests/unit -v

# Kritische Rundungslogik-Tests (50+ Tests)
pytest tests/unit/test_rundung.py -v

# Mit Coverage-Report
pytest --cov=app --cov-report=html tests/

# Coverage-Report öffnen
open htmlcov/index.html  # Mac
xdg-open htmlcov/index.html  # Linux

# Schnellübersicht
./run_tests.sh coverage
```

### Integration Tests (erfordern DB)

```bash
# Nach Supabase-Setup:
pytest tests/integration -v

# Spezifische Tests
pytest tests/integration/test_auth.py -v
pytest tests/integration/test_zeiterfassung.py -v

# Performance Tests
pytest tests/integration/test_performance.py -v

# GDPR/DSGVO Compliance Tests
pytest tests/integration/test_dsgvo.py -v
```

### Frontend Tests

```bash
cd zeitralle/frontend

# Unit Tests
npm run test

# Mit UI
npm run test:ui

# Type-Check
npm run type-check
```

---

## 🚀 Production Deployment

### Option 1: Vercel (Frontend) + Railway (Backend)

#### Frontend zu Vercel

```bash
# 1. Vercel CLI installieren
npm install -g vercel

# 2. Frontend deployen
cd zeitralle/frontend
vercel

# 3. Environment-Variablen in Vercel Dashboard setzen:
# - VITE_SUPABASE_URL
# - VITE_SUPABASE_ANON_KEY
# - VITE_API_BASE_URL (Railway Backend URL)

# 4. Production Deploy
vercel --prod
```

#### Backend zu Railway

```bash
# 1. Railway CLI installieren
npm install -g @railway/cli

# 2. Login
railway login

# 3. Neues Projekt
railway init

# 4. Backend deployen
cd zeitralle/backend
railway up

# 5. Environment-Variablen setzen (Railway Dashboard):
# - DATABASE_URL
# - SUPABASE_URL
# - SUPABASE_SERVICE_ROLE_KEY
# - JWT_SECRET
# - Alle aus .env.example

# 6. Domain konfigurieren
railway domain
```

### Option 2: Docker Compose (Self-Hosted)

```bash
# 1. Docker Compose File erstellen
cd zeitralle
cat > docker-compose.yml <<EOF
version: '3.8'

services:
  backend:
    build: ./backend
    ports:
      - "8000:8000"
    env_file:
      - ./backend/.env
    depends_on:
      - redis
    restart: unless-stopped

  frontend:
    build: ./frontend
    ports:
      - "80:80"
    env_file:
      - ./frontend/.env
    restart: unless-stopped

  redis:
    image: redis:7-alpine
    ports:
      - "6379:6379"
    restart: unless-stopped

volumes:
  redis-data:
EOF

# 2. Dockerfiles erstellen (Backend)
cat > backend/Dockerfile <<EOF
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app/ ./app/
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
EOF

# 3. Dockerfiles erstellen (Frontend)
cat > frontend/Dockerfile <<EOF
FROM node:18-alpine AS builder
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM nginx:alpine
COPY --from=builder /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
EOF

# 4. Starten
docker-compose up -d

# 5. Logs prüfen
docker-compose logs -f backend
docker-compose logs -f frontend
```

### Option 3: Kubernetes (Enterprise)

Helm-Chart verfügbar in `/k8s/` (in Phase 2).

---

## 🔧 Troubleshooting

### Problem: Backend startet nicht

**Symptom**: `ModuleNotFoundError` oder `ImportError`

**Lösung**:
```bash
# Virtuelle Umgebung aktiviert?
source venv/bin/activate

# Dependencies installiert?
pip install -r requirements.txt

# Python-Version korrekt?
python --version  # Sollte 3.11+ sein
```

### Problem: Datenbank-Verbindung fehlgeschlagen

**Symptom**: `OperationalError: FATAL: password authentication failed`

**Lösung**:
```bash
# 1. DATABASE_URL in .env prüfen
cat backend/.env | grep DATABASE_URL

# 2. Supabase Connection String kopieren:
#    Settings → Database → Connection String → Transaction mode
#    postgresql://postgres.[PROJECT-REF]:[PASSWORD]@...

# 3. Verbindung testen
psql $DATABASE_URL -c "SELECT version();"
```

### Problem: Frontend kann Backend nicht erreichen

**Symptom**: `Network Error` oder `CORS Error`

**Lösung**:
```bash
# 1. Backend läuft?
curl http://localhost:8000/health

# 2. CORS-Origins in backend/.env prüfen
BACKEND_CORS_ORIGINS=["http://localhost:5173","http://localhost:3000"]

# 3. Frontend .env prüfen
VITE_API_BASE_URL=http://localhost:8000  # Kein trailing slash!
```

### Problem: JWT Token ungültig

**Symptom**: `401 Unauthorized` bei geschützten Endpoints

**Lösung**:
```bash
# 1. JWT_SECRET in backend/.env identisch mit Supabase?
echo $JWT_SECRET

# 2. Token abgelaufen? (Standard: 30 Minuten)
# Neu einloggen

# 3. Token im Browser prüfen (DevTools → Application → Local Storage)
```

### Problem: Tests schlagen fehl

**Symptom**: `FAILED tests/...`

**Lösung**:
```bash
# 1. Test-Dependencies installiert?
pip install pytest pytest-asyncio faker factory-boy

# 2. Korrekte Python-Version?
python --version

# 3. Einzelnen Test debuggen
pytest tests/unit/test_rundung.py::test_15min_clock_in_morgens -v -s

# 4. Cache löschen
pytest --cache-clear
```

### Problem: npm install schlägt fehl

**Symptom**: `ERESOLVE unable to resolve dependency tree`

**Lösung**:
```bash
# 1. node_modules löschen
rm -rf node_modules package-lock.json

# 2. Neu installieren
npm install --legacy-peer-deps

# 3. Node-Version prüfen
node --version  # Sollte 18+ sein

# 4. npm aktualisieren
npm install -g npm@latest
```

---

## 📊 Projekt-Status

**Implementierungsgrad**: ~85%

### ✅ Fertig

- Backend: Alle Models, Schemas, API-Struktur
- Frontend: Komplette UI, Komponenten, State Management
- Testing: 210+ Tests, Coverage-Framework
- Security: JWT Auth, RBAC, OWASP Headers
- Dokumentation: Umfassend

### ⏳ Ausstehend

- Supabase Projekt-Setup (5 Min)
- API-Endpoints → DB-Queries verbinden (4-6h)
- Production-Deployment (1-2h)
- E2E-Tests (optional)

---

## 📚 Weitere Dokumentation

| Dokument | Pfad | Beschreibung |
|----------|------|--------------|
| **Backend Tests** | `zeitralle/backend/tests/README.md` | Test-Struktur, Ausführung |
| **Frontend Impl** | `zeitralle/frontend/README.md` | Komponenten, Architektur |
| **Security Updates** | `SECURITY_UPDATES.md` | Dependency-Upgrades |
| **API Docs** | http://localhost:8000/api/v1/docs | Swagger UI (nach Start) |
| **Database Schema** | `zeitralle/database/schema.sql` | Vollständiges DB-Schema |

---

## 🤝 Support & Kontakt

**Entwicklung**: Claude AI Agent (Anthropic)
**Projekt-Owner**: @Ralle1976
**Repository**: https://github.com/Ralle1976/timestamps
**Issues**: https://github.com/Ralle1976/timestamps/issues

---

## 📄 Lizenz

[Ihre Lizenz hier einfügen]

---

**Viel Erfolg mit TimeStamps! 🚀**

Erstellt am: 2025-11-19
Version: 1.0.0
