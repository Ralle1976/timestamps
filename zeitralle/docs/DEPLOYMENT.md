# TimeStamps - Deployment-Checkliste & Launch-Plan

## DEPLOYMENT-ARCHITEKTUR

```
┌─────────────────────────────────────────────────────────────┐
│                        PRODUCTION                           │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐ │
│  │   Vercel     │───▶│   Railway    │───▶│  Supabase    │ │
│  │  (Frontend)  │    │  (Backend)   │    │ (Database)   │ │
│  │              │    │              │    │              │ │
│  │ React + PWA  │    │ FastAPI      │    │ PostgreSQL   │ │
│  │ CDN Global   │    │ EU-Server    │    │ EU-Frankfurt │ │
│  └──────────────┘    └──────────────┘    └──────────────┘ │
│         │                    │                    │         │
│         └────────────────────┴────────────────────┘         │
│                           │                                 │
│                     ┌─────▼─────┐                          │
│                     │   Sentry  │  Monitoring              │
│                     └───────────┘                          │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

---

## PRE-DEPLOYMENT CHECKLISTE

### 1. INFRASTRUKTUR-SETUP

#### 1.1 Supabase Projekt (MUSS vor Backend!)

**Zeitbedarf**: 30 Minuten

```bash
# Schritt 1: Supabase Projekt erstellen
# → https://app.supabase.com/new

# WICHTIG: Region wählen!
Region: Europe (Frankfurt) - eu-central-1

# Schritt 2: Projekt-Credentials notieren
SUPABASE_URL=https://xxxxxxxxxxxxx.supabase.co
SUPABASE_ANON_KEY=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
SUPABASE_SERVICE_ROLE_KEY=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...

# Schritt 3: Database Password setzen
# Settings → Database → Database Password → Reset
DATABASE_PASSWORD=<sicheres-passwort-generieren>

# Schritt 4: Connection String kopieren
DATABASE_URL=postgresql://postgres:[PASSWORD]@db.xxxxx.supabase.co:5432/postgres
```

**Checkliste**:
- [ ] Projekt erstellt (EU Region)
- [ ] Credentials in .env gespeichert
- [ ] Database Password gesetzt
- [ ] Connection String validiert

---

#### 1.2 Supabase Migrations ausführen

```bash
# Lokal: Supabase CLI installieren
npm install -g supabase

# Mit Projekt verbinden
supabase link --project-ref xxxxxxxxxxxxx

# Migrations pushen
cd zeitralle/supabase
supabase db push

# Validieren
supabase db diff  # Sollte keine Unterschiede zeigen
```

**Checkliste**:
- [ ] Migration 001_initial_schema.sql angewendet
- [ ] Migration 002_rls_policies.sql angewendet
- [ ] Migration 003_audit_triggers.sql angewendet
- [ ] Migration 004_indexes.sql angewendet
- [ ] RLS aktiviert & getestet
- [ ] Test-User angelegt

**SQL-Validierung**:
```sql
-- Prüfe ob alle Tabellen existieren
SELECT table_name FROM information_schema.tables
WHERE table_schema = 'public'
ORDER BY table_name;

-- Erwartete Tabellen:
-- antrag, arbeitszeitkonto, audit_log, auftraege,
-- kolonnen, mitarbeiter, tenant_settings, tenants, zeiteintrag

-- Prüfe RLS Status
SELECT tablename, rowsecurity
FROM pg_tables
WHERE schemaname = 'public';

-- Alle sollten rowsecurity = true haben!
```

---

#### 1.3 Railway Projekt (Backend)

**Zeitbedarf**: 20 Minuten

```bash
# Schritt 1: Railway Account erstellen
# → https://railway.app/new

# Schritt 2: Neues Projekt erstellen
railway login
railway init

# Schritt 3: Environment Variables setzen
railway variables set DATABASE_URL="postgresql://..."
railway variables set SUPABASE_URL="https://..."
railway variables set SUPABASE_ANON_KEY="eyJ..."
railway variables set SUPABASE_SERVICE_ROLE_KEY="eyJ..."
railway variables set JWT_SECRET="<generierter-secret-32-chars>"
railway variables set ENVIRONMENT="production"

# Schritt 4: Deploy Backend
cd zeitralle/backend
railway up

# Schritt 5: Domain notieren
railway domain
# Ergebnis: https://zeitralle-backend.up.railway.app
```

**Checkliste**:
- [ ] Railway Projekt erstellt
- [ ] Alle Environment Variables gesetzt
- [ ] Backend deployed
- [ ] Health Check erfolgreich: `curl https://[domain]/health`
- [ ] API Docs erreichbar: `https://[domain]/api/v1/docs`

---

#### 1.4 Vercel Projekt (Frontend)

**Zeitbedarf**: 15 Minuten

```bash
# Schritt 1: Vercel Account erstellen
# → https://vercel.com/new

# Schritt 2: GitHub Repository verknüpfen
# Vercel Dashboard → Import Project → GitHub → zeitralle

# Schritt 3: Build Settings konfigurieren
Framework Preset: Vite
Root Directory: frontend
Build Command: npm run build
Output Directory: dist

# Schritt 4: Environment Variables
VITE_SUPABASE_URL=https://xxxxxxxxxxxxx.supabase.co
VITE_SUPABASE_ANON_KEY=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
VITE_API_URL=https://zeitralle-backend.up.railway.app

# Schritt 5: Deploy
vercel --prod
```

**Checkliste**:
- [ ] Vercel Projekt erstellt
- [ ] GitHub Integration aktiv
- [ ] Environment Variables gesetzt
- [ ] Build erfolgreich
- [ ] Frontend erreichbar: `https://zeitralle.vercel.app`
- [ ] PWA Manifest validiert
- [ ] Service Worker registriert

---

### 2. CI/CD PIPELINE

#### 2.1 GitHub Actions Setup

```yaml
# .github/workflows/deploy-production.yml

name: Deploy to Production

on:
  push:
    branches:
      - main

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - name: Run Backend Tests
        run: |
          cd backend
          pip install -r requirements.txt
          pytest tests/ --cov
      - name: Run Frontend Tests
        run: |
          cd frontend
          npm ci
          npm run test
          npm run build

  deploy-backend:
    needs: test
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - name: Deploy to Railway
        run: |
          railway up --service backend
        env:
          RAILWAY_TOKEN: ${{ secrets.RAILWAY_TOKEN }}

  deploy-frontend:
    needs: test
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - name: Deploy to Vercel
        uses: amondnet/vercel-action@v20
        with:
          vercel-token: ${{ secrets.VERCEL_TOKEN }}
          vercel-org-id: ${{ secrets.VERCEL_ORG_ID }}
          vercel-project-id: ${{ secrets.VERCEL_PROJECT_ID }}
```

**Secrets in GitHub hinterlegen**:
- [ ] RAILWAY_TOKEN
- [ ] VERCEL_TOKEN
- [ ] VERCEL_ORG_ID
- [ ] VERCEL_PROJECT_ID

---

### 3. MONITORING & LOGGING

#### 3.1 Sentry Integration

```bash
# Backend: Sentry Python SDK
pip install sentry-sdk[fastapi]

# backend/app/main.py
import sentry_sdk

sentry_sdk.init(
    dsn=os.getenv("SENTRY_DSN"),
    environment=os.getenv("ENVIRONMENT"),
    traces_sample_rate=1.0 if os.getenv("ENVIRONMENT") == "development" else 0.1,
)
```

```typescript
// Frontend: Sentry React SDK
npm install @sentry/react @sentry/tracing

// frontend/src/main.tsx
import * as Sentry from "@sentry/react";

Sentry.init({
  dsn: import.meta.env.VITE_SENTRY_DSN,
  environment: import.meta.env.MODE,
  tracesSampleRate: 1.0,
  integrations: [new Sentry.BrowserTracing()],
});
```

**Checkliste**:
- [ ] Sentry Projekt erstellt
- [ ] DSN in Environment Variables
- [ ] Error Tracking aktiv
- [ ] Performance Monitoring aktiv
- [ ] Alerts konfiguriert

---

#### 3.2 Logging & Alerting

**Strukturiertes Logging (Structlog)**:
```python
# backend/app/core/config.py
import structlog

structlog.configure(
    processors=[
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.JSONRenderer()
    ],
    logger_factory=structlog.stdlib.LoggerFactory(),
    cache_logger_on_first_use=True,
)
```

**Alerts (via Sentry/PagerDuty)**:
- [ ] Alert bei API Response Time >2s
- [ ] Alert bei Error Rate >1%
- [ ] Alert bei Failed Logins >10/min
- [ ] Alert bei Rundungsfehler
- [ ] Alert bei DB Connection Fehler

---

### 4. SECURITY HARDENING

#### 4.1 Environment Variables (NIEMALS hardcoden!)

```bash
# .env.production (NICHT in Git!)

# Supabase
SUPABASE_URL=https://xxxxxxxxxxxxx.supabase.co
SUPABASE_ANON_KEY=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
SUPABASE_SERVICE_ROLE_KEY=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...

# Database
DATABASE_URL=postgresql://postgres:[PASSWORD]@db.xxxxx.supabase.co:5432/postgres

# JWT
JWT_SECRET=<mindestens-32-zeichen-random-string>
JWT_ALGORITHM=HS256
JWT_ACCESS_TOKEN_EXPIRE_MINUTES=30

# Backend
API_V1_PREFIX=/api/v1
ENVIRONMENT=production
BACKEND_CORS_ORIGINS=["https://zeitralle.vercel.app"]

# Monitoring
SENTRY_DSN=https://<SENTRY_KEY>@<ORG>.ingest.sentry.io/xxxxx
LOG_LEVEL=INFO
```

**Checkliste**:
- [ ] Alle Secrets in Environment Variables (nicht in Code!)
- [ ] .env.production NICHT in Git
- [ ] Secrets rotiert (nicht aus .env.example kopiert)
- [ ] Production Secrets != Development Secrets

---

#### 4.2 Security Headers (bereits in middleware.py)

```python
# Validieren dass alle Headers gesetzt sind:
curl -I https://zeitralle-backend.up.railway.app/health

# Erwartete Headers:
X-Content-Type-Options: nosniff
X-Frame-Options: DENY
X-XSS-Protection: 1; mode=block
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

**Checkliste**:
- [ ] HTTPS erzwungen (HTTP → HTTPS Redirect)
- [ ] Security Headers aktiv
- [ ] CORS korrekt konfiguriert (nur erlaubte Origins)
- [ ] Rate Limiting aktiv (100 req/min)

---

#### 4.3 Dependency Security Scan

```bash
# Backend: Safety
pip install safety
safety check --json

# Frontend: npm audit
npm audit --production

# Snyk (automatisch via GitHub Actions)
npm install -g snyk
snyk test
```

**Checkliste**:
- [ ] Keine kritischen Vulnerabilities
- [ ] Dependabot aktiviert (GitHub)
- [ ] Automatische Security Updates

---

### 5. DATABASE BACKUP

#### 5.1 Supabase Automatic Backups

**Supabase Pro Plan**:
- Daily Backups (automatisch)
- Point-in-Time Recovery (PITR) bis 7 Tage

**Checkliste**:
- [ ] Supabase Pro Plan aktiviert (ab 100 User)
- [ ] Automatic Backups validiert
- [ ] Recovery getestet (Restore in Test-Projekt)

---

#### 5.2 Manuelles Backup-Script

```bash
# scripts/backup_db.sh

#!/bin/bash
set -e

DATE=$(date +%Y-%m-%d_%H-%M-%S)
BACKUP_DIR="/backups/zeitralle"
BACKUP_FILE="$BACKUP_DIR/zeitralle_$DATE.sql"

echo "Starting backup at $DATE..."

# PostgreSQL Dump via Supabase
pg_dump "$DATABASE_URL" > "$BACKUP_FILE"

# Komprimieren
gzip "$BACKUP_FILE"

# Upload zu S3/Backblaze B2
aws s3 cp "$BACKUP_FILE.gz" s3://zeitralle-backups/

# Alte Backups löschen (>90 Tage)
find $BACKUP_DIR -name "*.sql.gz" -mtime +90 -delete

echo "Backup completed: $BACKUP_FILE.gz"
```

**Cron Job (täglich 02:00 Uhr)**:
```bash
0 2 * * * /opt/zeitralle/scripts/backup_db.sh >> /var/log/zeitralle-backup.log 2>&1
```

**Checkliste**:
- [ ] Backup-Script getestet
- [ ] S3 Bucket erstellt (oder Backblaze B2)
- [ ] Cron Job aktiv
- [ ] Restore-Prozess dokumentiert & getestet

---

## LAUNCH CHECKLISTE (v1.0)

### Phase 1: PRE-LAUNCH (T-7 Tage)

**MUSS erledigt sein**:
- [ ] Alle P0 Features implementiert & getestet
- [ ] Test Coverage >= 80%
- [ ] Keine kritischen Bugs (Severity 1)
- [ ] Security Scan bestanden (0 Critical/High)
- [ ] DSGVO-Compliance validiert
- [ ] Backup & Recovery getestet
- [ ] Monitoring & Alerting aktiv
- [ ] Performance Tests bestanden (Lighthouse >90)

**Dokumentation**:
- [ ] README.md vollständig
- [ ] API-Dokumentation (OpenAPI)
- [ ] User-Guide (Basic)
- [ ] Admin-Guide (Setup, Kolonnen, Genehmigungen)
- [ ] Datenschutzerklärung
- [ ] Impressum

---

### Phase 2: SOFT LAUNCH (T-3 Tage)

**Beta-User Gruppe** (5-10 Test-User aus echtem Unternehmen):
- [ ] Beta-Einladungen verschickt
- [ ] Onboarding-Call durchgeführt
- [ ] Beta-User können sich registrieren
- [ ] Zeiterfassung funktioniert
- [ ] CSV-Export generiert
- [ ] Feedback-Formular bereitgestellt

**Monitoring intensiviert**:
- [ ] Sentry Alerts auf Email + Slack
- [ ] Daily Health-Checks
- [ ] User-Feedback sammeln

**Go/No-Go Decision Point**:
- [ ] Keine kritischen Bugs in 3 Tagen Beta
- [ ] User Feedback positiv (>80% zufrieden)
- [ ] Performance akzeptabel (<2s Ladezeit)

---

### Phase 3: PUBLIC LAUNCH (T-0)

**Launch-Day Checklist**:
- [ ] Alle Beta-Bugs gefixt
- [ ] Production Environment validiert
- [ ] Database Migration erfolgreich
- [ ] CDN Caches geleert
- [ ] Service Worker aktualisiert
- [ ] Monitoring Dashboard offen

**Communication**:
- [ ] Launch-Announcement (Email, Website, Social Media)
- [ ] Support-Email aktiv (support@zeitralle.de)
- [ ] FAQ veröffentlicht
- [ ] Video-Tutorial hochgeladen

**Rollback-Plan bereit**:
```bash
# Falls kritischer Bug nach Launch
# 1. Frontend: Vercel Rollback zu vorheriger Version
vercel rollback

# 2. Backend: Railway Rollback
railway rollback

# 3. Database: Restore aus Backup (falls Schema-Fehler)
pg_restore -d $DATABASE_URL backup.sql
```

---

### Phase 4: POST-LAUNCH (T+7 Tage)

**Monitoring**:
- [ ] Tägliche Error-Rate Analyse
- [ ] User-Registrierungen tracken
- [ ] Performance-Metriken überwachen
- [ ] Sentry Issues priorisieren & fixen

**User Support**:
- [ ] Support-Tickets beantworten (<24h Response Time)
- [ ] FAQ erweitern basierend auf Fragen
- [ ] Bug-Reports sammeln & priorisieren

**Iteration**:
- [ ] Top 3 Bugs fixen
- [ ] Quick Wins implementieren (basierend auf User-Feedback)
- [ ] Phase 2 Features planen

---

## PRODUCTION READINESS SCORE

**Bewertung jedes Bereichs von 0-10, MINIMUM 8/10 für Launch**:

| Bereich                  | Score | Notes                          |
|--------------------------|-------|--------------------------------|
| Code Quality             | __/10 | Coverage, Linting, Type-Safety |
| Security                 | __/10 | OWASP, Dependencies, Secrets   |
| Performance              | __/10 | API <500ms, Frontend <2s       |
| Testing                  | __/10 | Unit, Integration, E2E         |
| Monitoring               | __/10 | Sentry, Logs, Alerts           |
| Documentation            | __/10 | Code, API, User-Guides         |
| Infrastructure           | __/10 | Redundancy, Backups, Scaling   |
| DSGVO/Legal              | __/10 | Compliance, Privacy Policy     |
| **TOTAL**                | __/80 | **MIN 64/80 für Launch**       |

---

## DEPLOYMENT COMMANDS (Quick Reference)

```bash
# === DEVELOPMENT ===
# Backend starten
cd backend && uvicorn app.main:app --reload

# Frontend starten
cd frontend && npm run dev

# === STAGING ===
# Deploy zu Staging
railway up --environment staging
vercel --env preview

# === PRODUCTION ===
# Deploy zu Production
railway up --environment production
vercel --prod

# === ROLLBACK ===
# Rollback Frontend
vercel rollback

# Rollback Backend
railway rollback

# === MONITORING ===
# Logs anzeigen (Backend)
railway logs --tail

# Logs anzeigen (Frontend)
vercel logs zeitralle

# Health Check
curl https://zeitralle-backend.up.railway.app/health
curl https://zeitralle.vercel.app

# === DATABASE ===
# Migrations ausführen
supabase db push

# Backup erstellen
./scripts/backup_db.sh

# Backup wiederherstellen
pg_restore -d $DATABASE_URL backup.sql
```

---

## SUPPORT & ESCALATION

**Support-Levels**:
- **L1 (User-Fragen)**: FAQ, Email-Support (support@zeitralle.de)
- **L2 (Bugs)**: GitHub Issues, Sentry Alerts
- **L3 (Kritische Ausfälle)**: PagerDuty, Direkte Entwickler-Eskalation

**Kritische Incident-Response**:
1. **Erkennung**: Sentry Alert oder User-Report
2. **Triage**: Severity einschätzen (Critical/High/Medium/Low)
3. **Kommunikation**: Status-Page aktualisieren (status.zeitralle.de)
4. **Lösung**: Hotfix oder Rollback
5. **Post-Mortem**: Incident-Report schreiben, Learnings dokumentieren

**SLA-Ziele**:
- **Uptime**: 99.5% (maximal 3.6h Downtime/Monat)
- **Response Time**: <2s (p95)
- **Support Response**: <24h (Business Days)

---

## ERFOLGSKRITERIEN (nach 30 Tagen)

**Product Metrics**:
- [ ] 50+ aktive User
- [ ] 1000+ Zeiteinträge erfasst
- [ ] <5% Fehlerrate bei Zeiterfassung
- [ ] >80% User nutzen App täglich

**Technical Metrics**:
- [ ] Uptime >99%
- [ ] API Response Time <500ms (p95)
- [ ] Frontend Load Time <2s (p95)
- [ ] 0 Critical Security Issues

**Business Metrics**:
- [ ] 3+ zahlende Kunden (Tenants)
- [ ] >8/10 User Satisfaction Score
- [ ] <10% Churn Rate

**Wenn Erfolgskriterien erreicht**: Phase 2 starten!
