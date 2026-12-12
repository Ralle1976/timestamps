# TimeStamps - Deployment-Status & URLs

## AKTUELLE STATUS

### ❌ NOCH NICHT DEPLOYED

Das Projekt wurde bisher nur lokal entwickelt. Für Production-Deployment müssen folgende Schritte durchgeführt werden:

---

## DEPLOYMENT-SCHRITT-FÜR-SCHRITT ANLEITUNG

### 1. Supabase Database (ERST!)

```bash
# 1. Supabase Projekt erstellen
# → https://app.supabase.com/new
# WICHTIG: Region = Europe (Frankfurt)

# 2. Credentials kopieren
SUPABASE_URL=https://xxxxxxxxxxxxx.supabase.co
SUPABASE_ANON_KEY=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
SUPABASE_SERVICE_ROLE_KEY=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
DATABASE_URL=postgresql://postgres:[PASSWORD]@db.xxxxx.supabase.co:5432/postgres

# 3. Migrations ausführen
cd ./zeitralle/supabase
supabase link --project-ref DEIN_PROJECT_REF
supabase db push
```

**Dauer:** ~30 Minuten
**Kosten:** Kostenlos (Free Tier bis 500MB)

---

### 2. Backend auf Railway

```bash
# 1. Railway CLI installieren
npm install -g @railway/cli

# 2. Login
railway login

# 3. Projekt initialisieren
cd ./zeitralle/backend
railway init

# 4. Environment Variables setzen
railway variables set DATABASE_URL="postgresql://..."
railway variables set SUPABASE_URL="https://..."
railway variables set SUPABASE_ANON_KEY="eyJ..."
railway variables set SUPABASE_SERVICE_ROLE_KEY="eyJ..."
railway variables set JWT_SECRET="<generierter-secret>"
railway variables set ENVIRONMENT="production"

# 5. Deploy
railway up

# 6. Domain notieren
railway domain
# Ergebnis: https://zeitralle-backend.up.railway.app
```

**Dauer:** ~20 Minuten
**Kosten:** Kostenlos bis 512MB RAM ($5/Monat für mehr)
**URL nach Deploy:** `https://zeitralle-backend.up.railway.app`

---

### 3. Frontend auf Vercel

```bash
# 1. Vercel CLI installieren
npm install -g vercel

# 2. Login
vercel login

# 3. Projekt initialisieren
cd ./zeitralle/frontend
vercel

# 4. Fragen beantworten:
# - Set up and deploy? Yes
# - Project name: zeitralle
# - Directory: ./
# - Build command: npm run build
# - Output directory: dist

# 5. Environment Variables setzen
# (In Vercel Dashboard oder via CLI)
VITE_SUPABASE_URL=https://...
VITE_SUPABASE_ANON_KEY=eyJ...

# 6. Deployen
vercel --prod

# 7. URL notieren
# Ergebnis: https://zeitralle.vercel.app
```

**Dauer:** ~15 Minuten
**Kosten:** Kostenlos (Hobby Tier)
**URL nach Deploy:** `https://zeitralle.vercel.app`

---

## DEPLOYMENT-URLS (NACH ERFOLGREICHEM DEPLOY)

| Komponente | URL | Status |
|------------|-----|--------|
| Frontend | https://zeitralle.vercel.app | ❌ Noch nicht deployed |
| Backend API | https://zeitralle-backend.up.railway.app | ❌ Noch nicht deployed |
| API Docs | https://zeitralle-backend.up.railway.app/api/v1/docs | ❌ Noch nicht deployed |
| Health Check | https://zeitralle-backend.up.railway.app/health | ❌ Noch nicht deployed |
| Database | https://app.supabase.com | ❌ Projekt noch nicht erstellt |

---

## ALTERNATIVE: LOKAL ZUGÄNGLICH MACHEN (SSH TUNNEL)

Falls Ralle das Projekt lokal auf dem VPS laufen lassen will:

### Backend lokal starten:
```bash
ssh -i ~/.ssh/vps_key root@76.13.151.205
cd /var/www/zeiterfassung/zeitralle/backend
source venv/bin/activate
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

### Frontend lokal starten:
```bash
ssh -i ~/.ssh/vps_key root@76.13.151.205
cd /var/www/zeiterfassung/zeitralle/frontend
npm run dev -- --host 0.0.0.0 --port 5173
```

### SSH Tunnel für lokalen Zugriff:
```bash
# Terminal 1: Backend Tunnel
ssh -i ~/.ssh/vps_key -L 8000:localhost:8000 root@76.13.151.205

# Terminal 2: Frontend Tunnel
ssh -i ~/.ssh/vps_key -L 5173:localhost:5173 root@76.13.151.205
```

Dann im Browser:
- Frontend: http://localhost:5173
- Backend: http://localhost:8000
- API Docs: http://localhost:8000/api/v1/docs

---

## EMPFEHLUNG

### Für Produktion (empfohlen):
1. Supabase Projekt erstellen
2. Backend auf Railway deployen
3. Frontend auf Vercel deployen
4. URLs oben eintragen
5. Testen & Go-Live!

### Für schnelles Testen (Alternativ):
1. Lokal auf VPS starten
2. SSH Tunnel für Zugriff
3. Von lokalem Browser testen

---

## WICHTIGE FILES FÜR DEPLOYMENT

### Frontend:
- `./zeitralle/frontend/vite.config.ts` (Vite config)
- `./zeitralle/frontend/.env.example` (Env vars)

### Backend:
- `./zeitralle/backend/.env.example` (Env vars)
- `./zeitralle/backend/requirements.txt` (Dependencies)

### Database:
- `./zeitralle/supabase/migrations/` (SQL Migrations)

---

**Stand:** 01.03.2026 | 12:30 UTC
**Status:** Bereit für Deployment — Noch nicht deployed

**Nächster Schritt:** Supabase Projekt erstellen oder lokalen Test starten?
