# 🗄️ Supabase Setup für TimeStamps

Vollständige Schritt-für-Schritt Anleitung für die Einrichtung der Supabase-Datenbank.

---

## 📋 Übersicht

**Zeit**: 10-15 Minuten
**Kosten**: Kostenlos (Free Tier: 500MB DB, 2GB Bandwidth/Monat)
**Region**: EU Central (DSGVO-konform)

---

## 1️⃣ Supabase-Projekt erstellen

### Schritt 1.1: Account erstellen/einloggen

1. Gehe zu https://supabase.com
2. Klicke "Start your project"
3. Anmelden mit:
   - GitHub (empfohlen)
   - Google
   - Email

### Schritt 1.2: Organization erstellen

Falls noch keine Organization existiert:

1. Name: z.B. "Meine Firma"
2. Pricing Plan: **Free** (ausreichend für Entwicklung)
3. "Create organization"

### Schritt 1.3: Neues Projekt erstellen

1. Klicke "New Project"
2. Ausfüllen:
   - **Name**: `zeitralle-production` (oder beliebig)
   - **Database Password**: ⚠️ **Sicher generieren & speichern!**
     - Mindestens 20 Zeichen
     - Groß-/Kleinbuchstaben, Zahlen, Sonderzeichen
     - **Gut aufbewahren** - wird später für DATABASE_URL benötigt
   - **Region**: **Europe West (Stockholm)** oder **Europe Central (Frankfurt)**
     - ⚠️ Wichtig für DSGVO-Konformität!
   - **Pricing Plan**: Free

3. Klicke "Create new project"

**Warten**: 2-3 Minuten, bis Datenbank provisioniert ist

---

## 2️⃣ Projekt-Credentials kopieren

### Schritt 2.1: API Settings öffnen

1. Im Projekt-Dashboard: Linke Sidebar → `Settings` (Zahnrad-Icon)
2. → `API`

### Schritt 2.2: Credentials notieren

Kopiere folgende Werte (benötigt für .env Dateien):

#### Project URL
```
https://xxxxxxxxxxxxx.supabase.co
```
**Verwendung**: Frontend + Backend

#### Project API keys

**Anon key (public)** - Kann im Frontend verwendet werden
```
eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InhjZmRmZ...
```
**Verwendung**: Frontend (`VITE_SUPABASE_ANON_KEY`)

**Service Role key** - ⚠️ NUR Backend, NIE im Frontend!
```
eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InhjZmRmZ...
```
**Verwendung**: Backend (`SUPABASE_SERVICE_ROLE_KEY`)

### Schritt 2.3: Database Connection String

1. `Settings` → `Database`
2. Scroll zu "Connection String"
3. Wähle **Transaction mode** (nicht Session mode!)
4. Kopiere:
```
postgresql://postgres.xxxxxxxxxxxxx:[YOUR-PASSWORD]@aws-0-eu-central-1.pooler.supabase.com:6543/postgres
```

⚠️ **Ersetze `[YOUR-PASSWORD]`** mit dem Passwort aus Schritt 1.3!

**Verwendung**: Backend (`DATABASE_URL`)

---

## 3️⃣ Datenbank-Schema deployen

### Methode 1: SQL Editor (empfohlen, einfach)

1. **SQL Editor öffnen**:
   - Linke Sidebar → `SQL Editor`
   - Klicke "+ New query"

2. **Schema-Datei öffnen**:
   ```bash
   # Auf lokalem Rechner
   cat zeitralle/database/schema.sql
   ```

3. **Kompletten Inhalt kopieren** (ca. 400 Zeilen)

4. **In SQL Editor einfügen**

5. **Ausführen**: Klicke "Run" (oder Ctrl+Enter)

6. **Erfolg prüfen**:
   - Unten rechts: "Success. No rows returned"
   - Grüner Haken ✅

7. **Tabellen verifizieren**:
   - Linke Sidebar → `Table Editor`
   - Sollte 9 Tabellen anzeigen:
     - tenants
     - tenant_settings
     - mitarbeiter
     - kolonnen
     - auftraege
     - zeiteintraege
     - antraege
     - audit_log
     - arbeitszeitkonto

### Methode 2: psql CLI (fortgeschritten)

Für Entwickler, die lieber CLI verwenden:

```bash
# 1. PostgreSQL Client installieren (falls nicht vorhanden)
# Mac: brew install postgresql
# Ubuntu: sudo apt install postgresql-client
# Windows: https://www.postgresql.org/download/windows/

# 2. Schema deployen
cd zeitralle/database
psql "postgresql://postgres.[PROJECT-REF]:[PASSWORD]@db.[PROJECT-REF].supabase.co:5432/postgres" \
  -f schema.sql

# 3. Erfolgreich wenn:
# CREATE TABLE
# CREATE POLICY
# ...
# (viele CREATE-Statements)
```

### Methode 3: Supabase CLI (für CI/CD)

```bash
# 1. Supabase CLI installieren
npm install -g supabase

# 2. Login
supabase login

# 3. Projekt verknüpfen
supabase link --project-ref xxxxxxxxxxxxx

# 4. Migrations ausführen
supabase db push --db-url "postgresql://..."
```

---

## 4️⃣ Row Level Security (RLS) verifizieren

RLS ist **kritisch** für Multi-Tenant-Isolation!

### Schritt 4.1: RLS Status prüfen

1. Gehe zu `Table Editor`
2. Für jede Tabelle:
   - Klicke auf Tabellennamen
   - Oben rechts: "RLS enabled" sollte **grün** sein ✅

**Erwartetes Ergebnis**: Alle 9 Tabellen haben RLS aktiviert

### Schritt 4.2: Policies prüfen

Beispiel für `zeiteintraege` Tabelle:

1. `Table Editor` → `zeiteintraege`
2. Oben: Klicke "Policies" Tab
3. Sollte zeigen:
   - `tenant_isolation` Policy
   - `tenant_isolation_insert`
   - `tenant_isolation_update`
   - `tenant_isolation_delete`

---

## 5️⃣ Authentication konfigurieren

### Schritt 5.1: Email Provider aktivieren

1. Linke Sidebar → `Authentication` → `Providers`
2. **Email** Provider:
   - Toggle auf **Enabled** ✅
   - "Confirm email": **Optional** (für Entwicklung: aus, für Production: an)
   - "Secure email change": **Enabled** ✅
   - "Secure password change": **Enabled** ✅

3. Klicke "Save"

### Schritt 5.2: Email Templates anpassen (optional)

Für bessere Benutzererfahrung:

1. `Authentication` → `Email Templates`
2. **Confirm signup**:
   ```
   Willkommen bei TimeStamps!

   Bitte bestätigen Sie Ihre E-Mail-Adresse: {{ .ConfirmationURL }}

   Mit freundlichen Grüßen,
   Ihr TimeStamps Team
   ```

3. **Reset Password**:
   ```
   Passwort zurücksetzen

   Sie haben ein neues Passwort angefordert.
   Klicken Sie hier: {{ .ConfirmationURL }}

   Falls Sie dies nicht angefordert haben, ignorieren Sie diese E-Mail.
   ```

### Schritt 5.3: Auth Settings

`Authentication` → `Settings`:

- **Site URL**: `http://localhost:5173` (Entwicklung)
  - Production: Ihre tatsächliche Domain
- **Redirect URLs**:
  ```
  http://localhost:5173/**
  https://your-production-domain.com/**
  ```

---

## 6️⃣ Testdaten einfügen (optional)

Für sofortiges Testen:

### Test-Tenant erstellen

```sql
-- Im SQL Editor ausführen
INSERT INTO tenants (tenant_id, name, slug, created_at)
VALUES (
  'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
  'Test-Firma GmbH',
  'test-firma',
  NOW()
);

INSERT INTO tenant_settings (tenant_id, rundung_minuten)
VALUES (
  'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
  15
);
```

### Test-Admin-User erstellen

Besser über API:

```bash
curl -X POST http://localhost:8000/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{
    "email": "admin@example.de",
    "password": "SecurePass123!",
    "first_name": "Max",
    "last_name": "Mustermann",
    "tenant_name": "Test-Firma GmbH"
  }'
```

---

## 7️⃣ Environment-Variablen setzen

### Backend (.env)

```bash
cd zeitralle/backend
nano .env  # oder beliebiger Editor
```

Ausfüllen mit Werten aus Schritt 2:

```bash
# Aus Supabase API Settings:
DATABASE_URL=postgresql://postgres.xxxxx:[PASSWORD]@...pooler.supabase.com:6543/postgres
SUPABASE_URL=https://xxxxxxxxxxxxx.supabase.co
SUPABASE_ANON_KEY=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
SUPABASE_SERVICE_ROLE_KEY=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...

# Bereits generiert:
JWT_SECRET=a26ea1595a2315871e66e902b62b0de69e0862b16dc1c8afc1f4766a3ab0e781
```

### Frontend (.env)

```bash
cd zeitralle/frontend
nano .env
```

```bash
VITE_SUPABASE_URL=https://xxxxxxxxxxxxx.supabase.co
VITE_SUPABASE_ANON_KEY=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
VITE_API_BASE_URL=http://localhost:8000
```

---

## 8️⃣ Verbindung testen

### Test 1: Direkte Datenbank-Verbindung

```bash
psql "$DATABASE_URL" -c "SELECT count(*) FROM tenants;"
```

**Erwartete Ausgabe**:
```
 count
-------
     0
(1 row)
```

### Test 2: Backend Health Check

```bash
# Backend muss laufen!
cd zeitralle/backend
uvicorn app.main:app --reload

# In neuem Terminal:
curl http://localhost:8000/ready
```

**Erwartete Ausgabe**:
```json
{
  "status": "ready",
  "database": "connected",
  "timestamp": "2025-11-19T10:30:00Z"
}
```

### Test 3: Frontend → Backend → Supabase

1. Backend starten: `uvicorn app.main:app --reload`
2. Frontend starten: `npm run dev`
3. Browser: http://localhost:5173
4. Registrierung testen (siehe Schritt 6)
5. Login sollte funktionieren ✅

---

## 9️⃣ Monitoring & Logs

### Datenbank-Logs anschauen

1. Supabase Dashboard → `Logs`
2. Filter: `Database` oder `API`
3. Echtzeit-Logs für Debugging

### Metriken

1. `Reports` → `Database`
   - Verbindungen
   - Query Performance
   - Speichernutzung

---

## 🔧 Troubleshooting

### Problem: "connection refused"

**Ursache**: Falsche Connection String oder Firewall

**Lösung**:
```bash
# 1. Connection String prüfen - sollte "pooler.supabase.com" enthalten
echo $DATABASE_URL | grep pooler

# 2. Passwort korrekt?
# Neu generieren: Settings → Database → Reset Database Password

# 3. IPv6 vs IPv4?
# Verwende Transaction Pooler (Port 6543), nicht Direct Connection (Port 5432)
```

### Problem: RLS verhindert Zugriff

**Symptom**: `new row violates row-level security policy`

**Lösung**:
```sql
-- Temporär RLS für Debugging deaktivieren (nur Entwicklung!)
ALTER TABLE tenants DISABLE ROW LEVEL SECURITY;

-- Nach Debugging wieder aktivieren!
ALTER TABLE tenants ENABLE ROW LEVEL SECURITY;
```

### Problem: Email-Bestätigung erforderlich

**Symptom**: User registriert, kann sich nicht einloggen

**Lösung**:
1. `Authentication` → `Providers` → Email
2. "Confirm email": **Deaktivieren** für Entwicklung
3. Oder: Email-Inbox prüfen für Bestätigungs-Link

---

## 📊 Datenbank-Statistiken

Nach Setup sollte Dashboard anzeigen:

- **Tables**: 9
- **Functions**: ~5 (JWT-Helpers)
- **Policies**: 30+ (RLS)
- **Storage**: <1 MB

---

## 🚀 Nächste Schritte

1. ✅ Supabase-Projekt erstellt
2. ✅ Schema deployed
3. ✅ RLS aktiviert
4. ✅ Environment-Variablen gesetzt
5. ✅ Verbindung getestet

**Jetzt bereit für**:
- Lokale Entwicklung (siehe QUICK_START.md)
- API-Endpoints implementieren
- Production-Deployment

---

## 📚 Weitere Ressourcen

- **Supabase Docs**: https://supabase.com/docs
- **PostgreSQL RLS**: https://supabase.com/docs/guides/auth/row-level-security
- **TimeStamps Quick Start**: ./QUICK_START.md
- **Support**: GitHub Issues

---

**Erstellt am**: 2025-11-19
**Version**: 1.0.0
**Projekt**: TimeStamps Multi-Tenant Zeiterfassung
