# TimeStamps - Multi-Agent Orchestrierungs-Roadmap

## Projekt-Übersicht

**Projektziel**: Multi-Tenant Zeiterfassungs-Web-App (PWA) mit EU-DSGVO-Compliance
**Tech-Stack**: React + Vite (Frontend), Python FastAPI (Backend), PostgreSQL 16 PostgreSQL (Database)
**Entwicklungsprinzip**: Maximale Agent-Parallelität mit MCP-Plugin-Integration (Gemini, Codex)
**Qualitätsrichtlinie**: Keine Datei >500 Zeilen, modulare Struktur, testgetrieben

---

## Agent-Orchestrierungs-Strategie

### Verfügbare Agent-Typen

| Agent-Typ | Spezialisierung | Einsatz-Szenarien |
|-----------|----------------|-------------------|
| **web-app-architect** | Architektur, Tech-Stack | Strukturelle Entscheidungen, Skalierung |
| **api-architect** | REST API Design | Endpoint-Design, Versionierung, Governance |
| **security-reviewer** | OWASP, Vulnerabilities | Security-Audits, Penetration-Tests |
| **privacy-advisor** | DSGVO, Datenschutz | Compliance-Reviews, Löschkonzepte |
| **threat-modeler** | Attack Vectors, STRIDE | Threat-Modelling, Risiko-Analyse |
| **tech-lead-architect** | Roadmaps, Risiken | Technische Entscheidungen, Priorisierung |
| **performance-engineer** | Optimierung, Profiling | Performance-Bottlenecks, Caching |
| **a11y-reviewer** | WCAG, Accessibility | Barrierefreiheit, Screen-Reader-Tests |
| **devops-infra-engineer** | Deployment, CI/CD | Pipeline-Setup, Containerisierung |
| **release-manager** | Versioning, Releases | Release-Planung, Changelogs |
| **Explore** | Codebase-Analyse | Schnelle Code-Suche, Struktur-Verstehen |

### MCP-Plugin-Integration

| Plugin | Modell | Spezialisierung | Einsatz in TimeStamps |
|--------|--------|----------------|----------------------|
| **Gemini** | gemini-2.5-pro | Algorithmen, Optimierung | Rundungslogik-Optimierung, Komplexitäts-Analyse |
| **Codex** | o3-mini, gpt-4.1 | Code-Generation, Tests | Backend API-Generierung, Unit-Test-Erstellung |
| **Claude** | sonnet-4-5 | Planung, Architektur | Hauptentwickler, Koordination, Refactoring |

**Command-Beispiele**:
```bash
# Gemini für Algorithmus-Optimierung
/gemini-cli { "prompt": "Optimiere Rundungslogik für <5ms Latenz", "model": "gemini-2.5-pro" }

# Codex für Unit-Tests
/openai-cli { "prompt": "Generiere pytest Tests für Rundungs-Modul", "model": "o3-mini", "sandbox": "workspace-write" }
```

---

## Meilensteine & Ziele

### 🎯 Meilenstein 1: Foundation

**Ziele**:
- ✅ PostgreSQL 16 Projekt aufgesetzt (EU-Region)
- ✅ Database Schema v1.0 (9 Tabellen mit RLS)
- ✅ Multi-Tenant Isolation funktionsfähig
- ✅ JWT-Authentifizierung implementiert
- ✅ Backend API-Skeleton (FastAPI)
- ✅ Frontend-Skeleton (React + Vite)

**Parallel arbeitende Agents**:

1. **Agent A: devops-infra-engineer**
   - Task: PostgreSQL 16 Setup + Migrations
   - Output: `backend/migrations/base_sql/*.sql`
   - MCP: Keine

2. **Agent B: security-reviewer**
   - Task: RLS-Policies validieren
   - Output: `docs/security/rls_audit.md`
   - MCP: Keine

3. **Agent C: api-architect**
   - Task: OpenAPI Schema v1.0
   - Output: `docs/api/openapi.yaml`
   - MCP: Codex für Schema-Generierung

4. **Agent D: web-app-architect**
   - Task: Frontend-Architektur
   - Output: `docs/architecture/frontend.md`
   - MCP: Keine

**Koordination**:
- Agents A & B arbeiten parallel (keine Konflikte)
- Agent C startet nach Agent A (benötigt DB-Schema)
- Agent D kann parallel zu allen anderen laufen

**Testing**:
- RLS-Tests via SQL-Queries (10+ Test Cases)
- JWT-Validation-Tests (Expiry, Refresh)
- Health-Endpoint erreichbar

---

### 🎯 Meilenstein 2: Zeiterfassung Core

**Ziele**:
- ✅ POST /v1/clockin Endpoint funktionsfähig
- ✅ Rundungslogik (5min, 15min, 30min) server-side
- ✅ Audit-Log für alle Zeitstempel
- ✅ Frontend Clock-In Component
- ✅ Manipulation-Prevention (DB-Trigger + Validation)

**Parallel arbeitende Agents**:

1. **Agent A: performance-engineer**
   - Task: Rundungslogik-Optimierung
   - Output: `backend/app/utils/rundung.py` (aufgeteilt in 3 Module à <200 Zeilen)
   - MCP: Gemini für Algorithmus-Review

2. **Agent B: api-architect**
   - Task: Zeiterfassungs-Endpoints
   - Output: `backend/app/routers/clockin.py`
   - MCP: Codex für Pydantic Models

3. **Agent C: security-reviewer**
   - Task: Manipulation-Prevention-Review
   - Output: `docs/security/clockin_security.md`
   - MCP: Keine

4. **Agent D: Explore**
   - Task: Frontend State-Management recherchieren
   - Output: Zustand vs. Redux Empfehlung
   - MCP: Keine

5. **Agent E: web-app-architect** (startet nach D)
   - Task: ClockIn UI Component
   - Output: `frontend/src/components/ClockIn.tsx`
   - MCP: Keine

**Koordination**:
- Agent A MUSS vor B fertig sein (B benötigt Rundungslogik)
- Agent C reviewt Output von A & B (sequentiell nach beiden)
- Agent D & E können unabhängig arbeiten
- Finale Integration: Nach allen 5 Agents

**Testing**:
- Unit-Tests: Rundungslogik (20+ Test Cases)
- Integration-Tests: POST /clockin End-to-End
- UI-Tests: ClockIn Button (Cypress)

---

### 🎯 Meilenstein 3: Verwaltung (Kolonnen, Aufträge, Anträge)

**Ziele**:
- ✅ Kolonnen CRUD (Create, Read, Update, Delete)
- ✅ Aufträge CRUD
- ✅ Antrags-Workflow (Pending → Approved/Rejected)
- ✅ Admin-Dashboard MVP
- ✅ CSV-Import für Mitarbeiter

**Parallel arbeitende Agents**:

1. **Agent-Trio A (Kolonnen)**:
   - A1: api-architect → `backend/app/routers/kolonnen.py`
   - A2: web-app-architect → `frontend/src/components/Kolonnen/*.tsx` (3 Dateien)
   - A3: Explore → Best Practices für Dropdown-Management
   - MCP: Codex (A1), Keine (A2, A3)

2. **Agent-Trio B (Aufträge)**:
   - B1: api-architect → `backend/app/routers/auftraege.py`
   - B2: web-app-architect → `frontend/src/components/Auftraege/*.tsx` (3 Dateien)
   - B3: Explore → CSV-Import-Bibliotheken recherchieren
   - MCP: Codex (B1, B3), Keine (B2)

3. **Agent-Trio C (Anträge)**:
   - C1: api-architect → `backend/app/routers/antraege.py`
   - C2: web-app-architect → `frontend/src/components/Antraege/*.tsx` (4 Dateien)
   - C3: tech-lead-architect → Antrags-State-Machine Review
   - MCP: Codex (C1), Keine (C2, C3)

**Koordination**:
- Trios A, B, C arbeiten VOLLSTÄNDIG parallel (keine Abhängigkeiten)
- Innerhalb jedes Trios: A1/B1/C1 zuerst (Backend-Endpoints)
- Dann A2/B2/C2 (Frontend-Components, nutzen Backend-Endpoints)
- Parallel zu allem: A3/B3/C3 (Research & Review)

**Testing**:
- Unit-Tests: Jedes CRUD-Modul (15+ Tests pro Modul)
- Integration-Tests: Kompletter Antrags-Workflow
- E2E-Tests: Admin erstellt Kolonne → weist Mitarbeiter zu

---

### 🎯 Meilenstein 4: Export & Reporting

**Ziele**:
- ✅ CSV-Export (DATEV, Lexoffice, Standard)
- ✅ PDF-Monatsübersicht
- ✅ Dashboard mit Statistiken
- ✅ Team-Übersicht (nur Admin/Kolonnenführer)

**Parallel arbeitende Agents**:

1. **Agent A: api-architect**
   - Task: Export-Endpoints (CSV, PDF)
   - Output: `backend/app/routers/export.py`
   - MCP: Codex für CSV-Template-Generierung

2. **Agent B: performance-engineer**
   - Task: Report-Generation-Optimierung
   - Output: `backend/app/utils/reports.py` (3 Module à <200 Zeilen)
   - MCP: Gemini für Aggregation-Query-Optimierung

3. **Agent C: web-app-architect**
   - Task: Dashboard UI
   - Output: `frontend/src/components/Dashboard/*.tsx` (5 Dateien)
   - MCP: Keine

4. **Agent D: a11y-reviewer**
   - Task: Dashboard Accessibility-Review
   - Output: `docs/accessibility/dashboard_a11y.md`
   - MCP: Keine

**Koordination**:
- Agent A & B parallel (A macht Endpoints, B macht Business-Logic)
- Agent C startet nach A (benötigt API-Struktur)
- Agent D reviewt nach C (benötigt fertiges UI)

**Testing**:
- Unit-Tests: CSV-Format-Validierung (DATEV-Konformität)
- Integration-Tests: Export für 100+ Zeiteinträge (<2s)
- UI-Tests: Dashboard lädt korrekt, Charts rendern

---

### 🎯 Meilenstein 5: PWA & Offline

**Ziele**:
- ✅ Service Worker implementiert
- ✅ Offline Read-Only Modus
- ✅ Push Notifications (Antrags-Status)
- ✅ IndexedDB-Cache für Zeiteinträge
- ✅ Background-Sync für Offline-Erfassungen

**Parallel arbeitende Agents**:

1. **Agent A: devops-infra-engineer**
   - Task: Service Worker Setup
   - Output: `frontend/src/sw.ts`
   - MCP: Keine

2. **Agent B: web-app-architect**
   - Task: Offline-Detection UI
   - Output: `frontend/src/components/OfflineIndicator.tsx`
   - MCP: Keine

3. **Agent C: performance-engineer**
   - Task: IndexedDB Caching-Strategie
   - Output: `frontend/src/lib/db.ts`
   - MCP: Gemini für Cache-Invalidierung-Logik

4. **Agent D: security-reviewer**
   - Task: Offline-Data-Security Review
   - Output: `docs/security/offline_security.md`
   - MCP: Keine

**Koordination**:
- Agent A, B, C parallel (verschiedene Module)
- Agent D reviewt nach A & C (Security-Check)

**Testing**:
- Offline-Tests: Network-Tab disabled, App nutzbar
- Cache-Tests: 100 Einträge offline abrufbar
- Sync-Tests: Offline-Erfassung wird nach Reconnect gesynct

---

### 🎯 Meilenstein 6: Production-Ready

**Ziele**:
- ✅ Security-Audit (OWASP Top 10)
- ✅ DSGVO-Compliance vollständig
- ✅ Monitoring & Alerting (Sentry)
- ✅ CI/CD Pipeline (GitHub Actions)
- ✅ Deployment-Dokumentation
- ✅ Beta-Test mit 5-10 Firmen

**Parallel arbeitende Agents**:

1. **Agent A: security-reviewer**
   - Task: OWASP Top 10 Audit
   - Output: `docs/security/owasp_audit.md`
   - MCP: Keine

2. **Agent B: privacy-advisor**
   - Task: DSGVO-Compliance-Check
   - Output: `docs/privacy/gdpr_checklist.md`
   - MCP: Keine

3. **Agent C: threat-modeler**
   - Task: Threat-Modelling (STRIDE)
   - Output: `docs/security/threat_model.md`
   - MCP: Keine

4. **Agent D: devops-infra-engineer**
   - Task: CI/CD Pipeline Setup
   - Output: `.github/workflows/*.yml` (3 Dateien)
   - MCP: Codex für GitHub Actions Templates

5. **Agent E: release-manager**
   - Task: Release-Checkliste
   - Output: `docs/RELEASE_CHECKLIST.md`
   - MCP: Keine

6. **Agent F: performance-engineer**
   - Task: Production-Performance-Tuning
   - Output: `docs/performance/optimization.md`
   - MCP: Gemini für Query-Optimierung

**Koordination**:
- ALLE 6 Agents parallel (komplett unabhängig)
- Finale Konsolidierung durch tech-lead-architect

**Testing**:
- Load-Tests: 500 concurrent Users (Locust)
- Security-Tests: Automated OWASP Scan (OWASP ZAP)
- E2E-Tests: Komplette User-Journeys (10+ Szenarien)

---

## Agent-Parallelitäts-Matrix

### Maximale Parallelität pro Meilenstein

| Meilenstein | Gleichzeitige Agents | Agent-Typen |
|-------------|---------------------|-------------|
| **M1: Foundation** | 4 | devops, security, api-architect, web-architect |
| **M2: Zeiterfassung** | 5 | performance, api, security, Explore, web |
| **M3: Verwaltung** | 9 | 3x(api, web, Explore/tech-lead) |
| **M4: Export** | 4 | api, performance, web, a11y |
| **M5: PWA** | 4 | devops, web, performance, security |
| **M6: Production** | 6 | security, privacy, threat, devops, release, performance |

### Agent-Konflikt-Vermeidung

**Regel 1: File-Level Locking**
- Nur 1 Agent schreibt pro Datei gleichzeitig
- Beispiel: `backend/app/main.py` → NUR devops-infra-engineer

**Regel 2: Freeze-Dates**
- Backend-Endpoints eingefroren nach M3 → Nur Bug-Fixes
- Database-Schema eingefroren nach M1 → Nur Migrations

**Regel 3: Review-Chain**
- Architektur-Agents (web, api) → DANN Implementation → DANN Review (security, a11y)

---

## MCP-Plugin Nutzungs-Strategie

### Wann Gemini?

**Use Cases**:
- Algorithmus-Optimierung (Rundungslogik, Aggregationen)
- Komplexitäts-Analyse (Big-O Review)
- Alternative Lösungsansätze

**Beispiel-Commands**:
```bash
/gemini-cli {
  "prompt": "Optimiere diese PostgreSQL Aggregation-Query für <50ms",
  "model": "gemini-2.5-pro"
}
```

### Wann Codex?

**Use Cases**:
- Backend-Code-Generierung (FastAPI Routers)
- Unit-Test-Erstellung (pytest, Vitest)
- OpenAPI-Schema-Generierung

**Beispiel-Commands**:
```bash
/openai-cli {
  "prompt": "Generiere Pydantic Models für Kolonnen-CRUD",
  "model": "o3-mini",
  "sandbox": "workspace-write",
  "approval_policy": "on-request"
}
```

### Wann Claude?

**Use Cases**:
- Projekt-Orchestrierung
- Architektur-Entscheidungen
- Refactoring & Debugging
- Git-Operationen

---

## Testing-Framework pro Meilenstein

### M1: Foundation Tests

```bash
# RLS-Tests
PostgreSQL 16 db test --file tests/rls_tests.sql

# JWT-Tests
pytest tests/test_auth.py -v

# Health-Check
curl https://api.zeitralle.de/v1/health
```

### M2: Zeiterfassung Tests

```bash
# Unit-Tests Rundungslogik
pytest tests/test_rundung.py --cov=app.utils.rundung

# Integration-Test
pytest tests/test_clockin_flow.py -v

# UI-Test
npm run test:e2e -- --spec cypress/e2e/clockin.cy.ts
```

### M3: Verwaltung Tests

```bash
# CRUD-Tests (alle Module)
pytest tests/test_kolonnen.py tests/test_auftraege.py tests/test_antraege.py

# Workflow-Tests
pytest tests/test_antrag_workflow.py -v
```

### M4: Export Tests

```bash
# Format-Validierung
pytest tests/test_csv_export.py --datev

# Performance-Test
pytest tests/test_export_performance.py --benchmark
```

### M5: PWA Tests

```bash
# Offline-Test
npm run test:offline

# Service-Worker-Test
npm run test:sw
```

### M6: Production Tests

```bash
# Load-Test
locust -f tests/locustfile.py --headless -u 500 -r 10 -t 5m

# Security-Scan
owasp-zap -quickurl https://app.zeitralle.de -quickout zap_report.html

# Accessibility-Test
npm run test:a11y
```

---

## Quality Gates (ohne Budget-Checks)

### Pre-Commit Gates

```yaml
# .pre-commit-config.yaml
- Linting (ESLint, Pylint)
- Type-Checking (TypeScript, mypy)
- Unit-Tests (nur geänderte Module)
```

### Pull Request Gates

```yaml
# .github/workflows/pr_check.yml
- Coverage >= 80%
- Security-Scan (Snyk, Safety)
- Build erfolgreich (Frontend + Backend)
```

### Pre-Production Gates

```yaml
# Vor Deployment zu Staging
- Alle Tests grün (Unit, Integration, E2E)
- OWASP Scan: 0 Critical Issues
- Lighthouse Score >= 90
```

### Production Launch Gates

```yaml
# Go/No-Go Kriterien
- Security-Audit vollständig
- DSGVO-Compliance-Check bestanden
- 5 Beta-Firmen aktiv mit positivem Feedback
- Monitoring & Alerting aktiv
```

---

## Dateigrößen-Management

### Regel: Max 500 Zeilen pro Datei

**Aufteilungs-Strategie**:

#### Backend-Module (aktuell OK)
- ✅ `backend/app/main.py` (153 Zeilen)
- ✅ `backend/app/utils/rundung.py` (168 Zeilen)
- ✅ `backend/app/core/config.py` (80 Zeilen)

#### Zu aufteilende Dateien
- ❌ `docs/planning/phase1_tasks.md` (552 Zeilen)

  **Aufteilen in**:
  - `docs/planning/M1_foundation.md` (~100 Zeilen)
  - `docs/planning/M2_zeiterfassung.md` (~120 Zeilen)
  - `docs/planning/M3_verwaltung.md` (~150 Zeilen)
  - `docs/planning/M4_export.md` (~100 Zeilen)
  - `docs/planning/M5_pwa.md` (~80 Zeilen)

#### Frontend-Module (zukünftig)
- `frontend/src/components/ClockIn/` (3 Dateien à <200 Zeilen)
  - `ClockInButton.tsx`
  - `ClockInHistory.tsx`
  - `ClockInForm.tsx`

---

## Koordinations-Mechanismen

### Dependency-Tracking

**Tool**: `docs/planning/agent_dependencies.md` (automatisch generiert)

**Format**:
```markdown
## Meilenstein 2 Dependencies

Agent A (performance-engineer)
  → OUTPUT: backend/app/utils/rundung.py
  → BLOCKT: Agent B (api-architect)

Agent B (api-architect)
  → WARTET AUF: Agent A
  → OUTPUT: backend/app/routers/clockin.py
  → BLOCKT: Agent C (security-reviewer)

Agent C (security-reviewer)
  → WARTET AUF: Agent A + Agent B
  → OUTPUT: docs/security/clockin_security.md
```

### Merge-Konflikt-Prevention

**Strategie**:
1. Jeder Agent arbeitet in separatem Feature-Branch
2. Branch-Naming: `meilenstein-X/agent-Y/feature-Z`
3. Merge-Reihenfolge: Backend → Frontend → Docs
4. Konflikt-Resolution: tech-lead-architect übernimmt

**Beispiel**:
```bash
# Agent A (Rundungslogik)
git checkout -b m2/performance-engineer/rundung

# Agent B (API)
git checkout -b m2/api-architect/clockin-endpoint

# Merge-Reihenfolge
git merge m2/performance-engineer/rundung  # ZUERST
git merge m2/api-architect/clockin-endpoint  # DANN
```

---

## Nächste Schritte

### Sofort ausführbar

1. **Meilenstein 1 starten**:
   - 4 Agents parallel launchen
   - PostgreSQL 16 Setup, RLS-Audit, OpenAPI-Schema, Frontend-Architektur

2. **MCP-Plugins testen**:
   - Gemini für Rundungslogik-Review
   - Codex für OpenAPI-Schema-Generierung

3. **Quality Gates aktivieren**:
   - Pre-Commit Hooks installieren
   - GitHub Actions Workflows erstellen

---

**Diese Roadmap ist SOFORT AUSFÜHRBAR** - alle Meilensteine, Agent-Zuweisungen und Koordinations-Mechanismen sind definiert.
