# TimeStamps - QUICKSTART GUIDE

**Ziel**: Projekt in 30 Minuten lauffähig machen

---

## SCHRITT 1: SUPABASE PROJEKT (5 Minuten)

### 1.1 Projekt erstellen
1. Gehe zu https://app.supabase.com/new
2. Klicke "New Project"
3. **WICHTIG**: Region = "Europe (Frankfurt)" wählen
4. Projekt-Name: "zeitralle"
5. Database Password: Sicheres Passwort generieren & speichern

### 1.2 Credentials kopieren
1. Settings → API
2. Kopiere:
   - Project URL → `SUPABASE_URL`
   - anon public → `SUPABASE_ANON_KEY`
   - service_role → `SUPABASE_SERVICE_ROLE_KEY`

3. Settings → Database
4. Kopiere: Connection String → `DATABASE_URL`

---

## SCHRITT 2: ENVIRONMENT SETUP (2 Minuten)

```bash
cd ./zeitralle

# .env Datei erstellen
cp .env.example .env

# Editiere .env mit deinen Supabase Credentials
nano .env  # oder Editor deiner Wahl
```

**Minimal .env für lokale Entwicklung**:
```ini
SUPABASE_URL=https://xxxxx.supabase.co
SUPABASE_ANON_KEY=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
SUPABASE_SERVICE_ROLE_KEY=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
DATABASE_URL=postgresql://postgres:[PASSWORD]@db.xxxxx.supabase.co:5432/postgres
JWT_SECRET=dein-random-secret-mindestens-32-zeichen-lang
ENVIRONMENT=development
```

---

## SCHRITT 3: DATABASE MIGRATIONS (3 Minuten)

```bash
# Supabase CLI installieren (einmalig)
npm install -g supabase

# Mit Projekt verbinden
cd supabase
supabase link --project-ref DEIN_PROJECT_REF

# Migrations ausführen
supabase db push

# Validierung
supabase db diff
# Output sollte sein: "No schema differences detected"
```

**Bei Fehler**: Migrations manuell in Supabase SQL Editor kopieren
1. Öffne https://app.supabase.com/project/_/sql
2. Kopiere Inhalt von `supabase/migrations/20250116_001_initial_schema.sql`
3. Führe aus
4. Wiederhole für `002_rls_policies.sql`

---

## SCHRITT 4: BACKEND STARTEN (5 Minuten)

```bash
cd backend

# Virtual Environment (einmalig)
python -m venv venv

# Aktivieren
source venv/bin/activate  # Linux/Mac/WSL
# ODER: venv\Scripts\activate  # Windows CMD

# Dependencies installieren (einmalig)
pip install -r requirements.txt

# Backend starten
uvicorn app.main:app --reload
```

**Validierung**:
- Öffne http://localhost:8000/health
- Erwartete Antwort: `{"status":"healthy",...}`
- API Docs: http://localhost:8000/api/v1/docs

---

## SCHRITT 5: FRONTEND STARTEN (5 Minuten)

```bash
# Neues Terminal öffnen
cd frontend

# Dependencies installieren (einmalig)
npm install

# Frontend starten
npm run dev
```

**Validierung**:
- Öffne http://localhost:5173
- Login-Screen sollte erscheinen

---

## SCHRITT 6: TEST-USER ERSTELLEN (5 Minuten)

### Option A: SQL Editor (Schnell)

1. Öffne Supabase SQL Editor: https://app.supabase.com/project/_/sql
2. Füge folgendes SQL ein:

```sql
-- 1. Test-Tenant erstellen
INSERT INTO tenants (id, name, slug, is_active) VALUES
('11111111-1111-1111-1111-111111111111', 'Test GmbH', 'test-gmbh', true);

-- 2. Tenant Settings
INSERT INTO tenant_settings (tenant_id, rundung, erlaubte_edit_tage) VALUES
('11111111-1111-1111-1111-111111111111', '5_min', 7);

-- 3. Test-Kolonne
INSERT INTO kolonnen (id, tenant_id, name) VALUES
('33333333-3333-3333-3333-333333333333', '11111111-1111-1111-1111-111111111111', 'Kolonne Test');

-- 4. Admin-User (NOCH OHNE AUTH!)
INSERT INTO mitarbeiter (
    id,
    tenant_id,
    email,
    name,
    rolle,
    kolonne_id,
    is_active
) VALUES (
    '22222222-2222-2222-2222-222222222222',
    '11111111-1111-1111-1111-111111111111',
    'admin@test.local',
    'Admin Test',
    'admin',
    '33333333-3333-3333-3333-333333333333',
    true
);
```

3. Führe aus (Run Button)

### Option B: Supabase Auth User erstellen

1. Gehe zu Supabase Dashboard → Authentication → Users
2. Klicke "Add User"
3. Email: `admin@test.local`
4. Password: `TestPass123!` (nur für lokale Tests!)
5. Email Confirm: Aktivieren
6. Klicke "Create User"

7. Kopiere die User-ID (UUID)
8. Verknüpfe mit Mitarbeiter:

```sql
UPDATE mitarbeiter
SET auth_user_id = 'KOPIERTE_USER_ID'
WHERE email = 'admin@test.local';
```

---

## SCHRITT 7: ERSTE ZEITERFASSUNG (5 Minuten)

1. Frontend öffnen: http://localhost:5173
2. Login mit: `admin@test.local` / `TestPass123!`
3. Dashboard sollte erscheinen
4. Klicke "Kommen" Button
5. Toast-Benachrichtigung: "Erfolgreich gestempelt"
6. Prüfe Historie-Tabelle → Eintrag mit Rundung sichtbar

**Debug bei Problemen**:
```bash
# Backend Logs prüfen
# Terminal mit uvicorn sollte Requests zeigen

# Frontend DevTools öffnen (F12)
# Console → Sollte keine Fehler zeigen
# Network → API Requests prüfen
```

---

## HÄUFIGE PROBLEME & LÖSUNGEN

### Problem 1: "CORS Error" im Frontend

**Ursache**: Backend CORS nicht korrekt konfiguriert

**Lösung**:
```python
# backend/app/core/config.py
BACKEND_CORS_ORIGINS = [
    "http://localhost:5173",
    "http://localhost:3000"
]
```

Restart Backend: `uvicorn app.main:app --reload`

---

### Problem 2: "Database Connection Failed"

**Ursache**: DATABASE_URL falsch oder Supabase Projekt pausiert

**Lösung**:
1. Prüfe `.env` → DATABASE_URL korrekt?
2. Supabase Dashboard → Projekt aktiv? (Auto-Pause nach 1 Woche Inaktivität)
3. Test Connection:
```bash
psql $DATABASE_URL -c "SELECT 1;"
```

---

### Problem 3: "RLS Policy Violation"

**Ursache**: Row Level Security blockiert Zugriff

**Lösung**:
```sql
-- Prüfe ob RLS aktiv ist
SELECT tablename, rowsecurity FROM pg_tables WHERE schemaname = 'public';

-- Falls RLS nicht aktiv, führe aus:
cd supabase
supabase db push  # Migration 002_rls_policies.sql nochmal
```

---

### Problem 4: "JWT Token Invalid"

**Ursache**: JWT_SECRET stimmt nicht überein oder fehlt

**Lösung**:
```bash
# Generiere neuen Secret
openssl rand -hex 32

# Füge in .env ein
JWT_SECRET=<generierter-secret>

# Backend neustarten
```

---

## NÄCHSTE SCHRITTE

### Für Entwicklung:
1. Lies `docs/planning/phase1_tasks.md` → Detaillierte Aufgaben
2. Starte mit **W1-T4** (Authentication Flow)
3. Täglich committen: `git add . && git commit -m "feat: ..."`

### Für Testing:
```bash
# Backend Tests
cd backend
pytest tests/unit/test_rundung.py -v

# Frontend Tests
cd frontend
npm run test
```

### Für Deployment:
1. Lies `docs/DEPLOYMENT.md`
2. Railway Account erstellen
3. Vercel Account erstellen
4. GitHub Actions konfigurieren

---

## SUPPORT

**Bei Problemen**:
1. Prüfe Logs (Backend Terminal + Browser DevTools)
2. Suche in `docs/` nach relevanten Infos
3. Erstelle GitHub Issue: https://github.com/Ralle1976/timestamps/issues

**Wichtige Docs**:
- `README.md` → Projekt-Übersicht
- `docs/planning/phase1_tasks.md` → Was muss gebaut werden?
- `docs/TESTING.md` → Wie teste ich?
- `docs/DEPLOYMENT.md` → Wie deploye ich?

---

## CHEAT SHEET - Wichtigste Commands

```bash
# === DEVELOPMENT ===
# Backend starten
cd backend && source venv/bin/activate && uvicorn app.main:app --reload

# Frontend starten
cd frontend && npm run dev

# === TESTING ===
# Backend Tests
pytest tests/ --cov

# Frontend Tests
npm run test

# === DATABASE ===
# Migrations anwenden
supabase db push

# SQL Editor öffnen
supabase db studio

# === GIT ===
# Änderungen committen
git add .
git commit -m "feat: Beschreibung"
git push

# === DEPLOYMENT ===
# Deploy zu Vercel
vercel --prod

# Deploy zu Railway
railway up
```

---

**FERTIG!** Du solltest jetzt ein lauffähiges TimeStamps-System haben.

**Zeit**: ~30 Minuten
**Nächster Schritt**: Phase 1 Tasks starten (siehe `docs/planning/phase1_tasks.md`)
