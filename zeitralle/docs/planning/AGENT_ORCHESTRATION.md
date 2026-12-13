# Agent-Orchestrierungs-Matrix - TimeStamps

## Übersicht

Dieses Dokument definiert **wer macht was wann** in der Multi-Agent-Entwicklung von TimeStamps.

---

## Agent-Deployment-Strategie

### Parallel-Execution-Model

**Prinzip**: Maximale Parallelität unter Vermeidung von File-Konflikten

**Implementierung**:
```bash
# Beispiel: 4 Agents parallel für Meilenstein 1
claude-code agent run --parallel \
  --agent1 "type:devops-infra-engineer,task:PostgreSQL 16-setup" \
  --agent2 "type:security-reviewer,task:rls-audit" \
  --agent3 "type:api-architect,task:openapi-schema" \
  --agent4 "type:web-app-architect,task:frontend-architecture"
```

---

## Meilenstein 1: Foundation (4 Parallel Agents)

### Agent-Aufteilung

#### 🤖 Agent 1: DevOps-Infra-Engineer

**Aufgabe**: PostgreSQL 16 Project Setup + Database Migrations

**Input**: Keine (startet als erstes)

**Output**:
```
zeitralle/
  PostgreSQL 16/
    migrations/
      20250116_001_initial_schema.sql
      20250116_002_rls_policies.sql
    config.toml
  .env.example (mit DATABASE_URL, JWT_SECRET)
```

**Commands**:
```bash
# PostgreSQL 16 CLI Setup
npx PostgreSQL 16 init
npx PostgreSQL 16 login

# Migrationen ausführen
npx PostgreSQL 16 db push

# Verify
npx PostgreSQL 16 db test
```

**Erfolgs-Kriterien**:
- ✅ PostgreSQL 16 Project in EU-Region live
- ✅ 9 Tabellen erstellt (tenants, mitarbeiter, kolonnen, etc.)
- ✅ RLS aktiviert auf allen Tabellen
- ✅ Test-Tenant erstellt

**Geschätzte Dauer**: Kann sofort starten, keine Dependencies

---

#### 🤖 Agent 2: Security-Reviewer

**Aufgabe**: RLS-Policies Security-Audit

**Input**:
- `backend/migrations/base_sql/20250116_002_rls_policies.sql` (von Agent 1)

**Output**:
```
docs/security/
  rls_audit_m1.md (~300 Zeilen)
  security_findings.md (~150 Zeilen)
```

**Review-Kriterien**:
1. Tenant-Isolation vollständig? (Kein Cross-Tenant Data-Leak)
2. JWT-Extraction sicher? (`auth.jwt()` korrekt verwendet)
3. Admin-Bypass verhindert? (Keine Super-User ohne Audit)
4. Performance-Indizes vorhanden?

**Tools**:
```sql
-- Test-Queries für RLS
SET app.tenant_id = '00000000-0000-0000-0000-000000000000';
SELECT * FROM zeiteintrag WHERE tenant_id != '00000000-0000-0000-0000-000000000000';
-- Erwartung: 0 Rows (RLS blockiert)
```

**Erfolgs-Kriterien**:
- ✅ 0 Critical Security Issues
- ✅ RLS-Tests für alle Tabellen (20+ Test Cases)
- ✅ Dokumentation erstellt

**Dependency**: Wartet auf Agent 1 (benötigt SQL-Files)

---

#### 🤖 Agent 3: API-Architect

**Aufgabe**: OpenAPI Schema v1.0 erstellen

**Input**:
- Database Schema (von Agent 1)

**Output**:
```
docs/api/
  openapi_v1.yaml (~400 Zeilen, aufgeteilt in 2 Dateien)
    → openapi_auth.yaml (~150 Zeilen - Auth-Endpoints)
    → openapi_core.yaml (~250 Zeilen - Core Endpoints)
```

**Endpoints in v1.0**:
```yaml
/v1/auth/login         (POST)
/v1/auth/refresh       (POST)
/v1/clockin            (POST)
/v1/clockin/history    (GET)
/v1/dashboard          (GET)
```

**Tools**:
```bash
# MCP-Plugin Nutzung
/openai-cli {
  "prompt": "Generate OpenAPI 3.0 schema for clockin endpoint with Pydantic models",
  "model": "o3-mini",
  "sandbox": "read-only"
}
```

**Erfolgs-Kriterien**:
- ✅ Valides OpenAPI 3.0 Schema
- ✅ Request/Response Schemas definiert
- ✅ Fehler-Codes dokumentiert (400, 401, 422, 500)

**Dependency**: Wartet auf Agent 1 (benötigt DB-Schema)

---

#### 🤖 Agent 4: Web-App-Architect

**Aufgabe**: Frontend-Architektur definieren

**Input**: Keine (parallel zu allen anderen)

**Output**:
```
docs/architecture/
  frontend_architecture.md (~250 Zeilen)
  component_hierarchy.md (~150 Zeilen)
  state_management.md (~100 Zeilen)
```

**Inhalte**:
1. Komponentenstruktur (Atomic Design Pattern)
2. State-Management (Zustand vs. Redux → Empfehlung)
3. Routing-Strategie (React Router v6)
4. PWA-Setup (vite-plugin-pwa Konfiguration)

**Entscheidungen**:
- ✅ TypeScript strict mode
- ✅ TailwindCSS + HeadlessUI
- ✅ Zustand für State (leichtgewichtig)
- ✅ React Query für Server-State

**Erfolgs-Kriterien**:
- ✅ Architektur-Diagramme (ASCII oder Mermaid)
- ✅ Dateistruktur definiert
- ✅ Naming-Conventions festgelegt

**Dependency**: Keine (kann sofort starten)

---

### Koordination Meilenstein 1

```mermaid
graph TD
    A[Start M1] --> B[Agent 1: DevOps]
    A --> D[Agent 4: Web-Arch]
    B --> C[Agent 2: Security]
    B --> E[Agent 3: API-Arch]

    C --> F[M1 Complete]
    E --> F
    D --> F
```

**Parallele Execution**:
- Agent 1 & 4 starten SOFORT (keine Dependencies)
- Agent 2 & 3 starten nach Agent 1 (warten auf DB-Schema)
- Alle 4 enden gleichzeitig

**File-Conflicts**: KEINE (verschiedene Verzeichnisse)

---

## Meilenstein 2: Zeiterfassung Core (5 Parallel Agents)

### Agent-Aufteilung

#### 🤖 Agent 1: Performance-Engineer

**Aufgabe**: Rundungslogik-Optimierung

**Input**: Bestehende `backend/app/utils/rundung.py`

**Output**:
```
backend/app/utils/
  time_rounding.py (~180 Zeilen - Core-Logik)
  time_validation.py (~150 Zeilen - Validierung)
  time_audit.py (~120 Zeilen - Audit-Log)
```

**MCP-Integration**:
```bash
/gemini-cli {
  "prompt": "Optimize rounding algorithm for <5ms latency with 1000 concurrent requests",
  "model": "gemini-2.5-pro"
}
```

**Optimierungs-Ziele**:
- Latenz <5ms für Rundung
- Thread-Safe (async/await kompatibel)
- Memory-Efficient (keine großen Arrays)

**Erfolgs-Kriterien**:
- ✅ Benchmark: 10.000 Rundungen in <50ms
- ✅ Unit-Tests: 20+ Edge Cases
- ✅ Audit-Log für jede Rundung

---

#### 🤖 Agent 2: API-Architect

**Aufgabe**: Zeiterfassungs-Endpoints implementieren

**Input**: Rundungslogik von Agent 1

**Output**:
```
backend/app/routers/
  clockin.py (~250 Zeilen)
backend/app/models/
  time_entry.py (~150 Zeilen - Pydantic Models)
```

**Endpoints**:
```python
POST   /v1/clockin           # Neuer Zeitstempel
GET    /v1/clockin/history   # Historie abrufen
GET    /v1/clockin/{id}      # Einzelner Eintrag
PUT    /v1/clockin/{id}      # Edit (nur Admin)
DELETE /v1/clockin/{id}      # Delete (nur Admin)
```

**MCP-Integration**:
```bash
/openai-cli {
  "prompt": "Generate Pydantic models for time entry with validation",
  "model": "o3-mini",
  "sandbox": "workspace-write",
  "approval_policy": "on-request"
}
```

**Erfolgs-Kriterien**:
- ✅ Alle 5 Endpoints funktionsfähig
- ✅ Pydantic Validation (typ, timestamps, tenant_id)
- ✅ OpenAPI Docs automatisch generiert

**Dependency**: MUSS auf Agent 1 warten (benötigt Rundungslogik)

---

#### 🤖 Agent 3: Security-Reviewer

**Aufgabe**: Manipulation-Prevention-Review

**Input**:
- Rundungslogik (Agent 1)
- API-Endpoints (Agent 2)

**Output**:
```
docs/security/
  clockin_security_audit.md (~200 Zeilen)
  manipulation_tests.sql (~150 Zeilen)
```

**Review-Aspekte**:
1. Server-Side Rundung erzwungen? (kein Client-Trust)
2. Timestamp-Manipulation verhindert? (DB-Trigger)
3. Audit-Log unveränderbar? (IMMUTABLE-Flag)
4. Rate-Limiting aktiv? (max 10 Clockins/Minute)

**Test-Cases**:
```sql
-- Versuch: Manipulierte Timestamp direkt in DB schreiben
INSERT INTO zeiteintrag (timestamp, gerundet_to) VALUES (NOW(), NOW() + INTERVAL '1 hour');
-- Erwartung: DB-Trigger korrigiert gerundet_to
```

**Erfolgs-Kriterien**:
- ✅ 0 Critical Vulnerabilities
- ✅ 10+ Manipulation-Test-Cases dokumentiert
- ✅ Empfehlungen für Anomalie-Detection

**Dependency**: Wartet auf Agent 1 & 2 (sequentiell nach beiden)

---

#### 🤖 Agent 4: Explore (Research)

**Aufgabe**: Frontend State-Management recherchieren

**Input**: Keine

**Output**:
```
docs/research/
  state_management_comparison.md (~200 Zeilen)
  recommendation.md (~100 Zeilen)
```

**Research-Fragen**:
1. Zustand vs. Redux vs. Jotai - was passt für TimeStamps?
2. Server-State-Management (React Query vs. SWR)?
3. Offline-State-Sync-Strategie?

**Tools**:
```bash
# Codebase-Suche nach State-Management-Patterns
grep -r "useState\|useReducer" frontend/src/
```

**Erfolgs-Kriterien**:
- ✅ Vergleichstabelle erstellt
- ✅ Klare Empfehlung (mit Begründung)
- ✅ Code-Beispiele für Zustand

**Dependency**: Keine (parallel zu allen anderen)

---

#### 🤖 Agent 5: Web-App-Architect

**Aufgabe**: ClockIn UI Component implementieren

**Input**: State-Management Empfehlung (Agent 4)

**Output**:
```
frontend/src/components/ClockIn/
  ClockInButton.tsx (~150 Zeilen)
  ClockInHistory.tsx (~180 Zeilen)
  ClockInForm.tsx (~120 Zeilen)
  index.ts (~20 Zeilen - Barrel Export)
```

**Features**:
- Button: Start/Stop/Pause mit Icon-States
- History: Tabelle mit Filterung (heute, Woche, Monat)
- Form: Dropdown für Auftrag/Kolonne

**Erfolgs-Kriterien**:
- ✅ TypeScript ohne `any`-Types
- ✅ Responsive Design (Mobile-First)
- ✅ Accessibility (ARIA-Labels, Keyboard-Navigation)

**Dependency**: Startet nach Agent 4 (benötigt State-Empfehlung)

---

### Koordination Meilenstein 2

```mermaid
graph TD
    A[Start M2] --> B[Agent 1: Performance]
    A --> D[Agent 4: Explore]
    B --> C[Agent 2: API]
    C --> E[Agent 3: Security]
    D --> F[Agent 5: Web]

    E --> G[M2 Complete]
    F --> G
```

**Critical Path**: Agent 1 → Agent 2 → Agent 3 (sequentiell)
**Parallel Path**: Agent 4 → Agent 5 (unabhängig)

**File-Conflicts**: KEINE (Backend vs. Frontend getrennt)

---

## Meilenstein 3: Verwaltung (9 Parallel Agents!)

### Agent-Trios

**Strategie**: 3 Module (Kolonnen, Aufträge, Anträge) × 3 Agents = 9 Parallel

#### 🔷 Trio A: Kolonnen

**Agent A1: API-Architect**
- Output: `backend/app/routers/kolonnen.py` (~200 Zeilen)
- Endpoints: POST, GET, PUT, DELETE /v1/kolonnen

**Agent A2: Web-App-Architect**
- Output:
  ```
  frontend/src/components/Kolonnen/
    KolonnenList.tsx (~180 Zeilen)
    KolonnenForm.tsx (~150 Zeilen)
    KolonnenCard.tsx (~100 Zeilen)
  ```

**Agent A3: Explore**
- Task: Dropdown-Management Best Practices recherchieren
- Output: `docs/research/dropdown_libraries.md` (~100 Zeilen)

---

#### 🔶 Trio B: Aufträge

**Agent B1: API-Architect**
- Output: `backend/app/routers/auftraege.py` (~220 Zeilen)
- Endpoints: POST, GET, PUT, DELETE /v1/auftraege

**Agent B2: Web-App-Architect**
- Output:
  ```
  frontend/src/components/Auftraege/
    AuftraegeList.tsx (~180 Zeilen)
    AuftraegeForm.tsx (~170 Zeilen)
    AuftraegeFilter.tsx (~120 Zeilen)
  ```

**Agent B3: Explore**
- Task: CSV-Import-Bibliotheken recherchieren (PapaParse vs. csv-parser)
- Output: `docs/research/csv_import.md` (~150 Zeilen)

**MCP-Integration (B3)**:
```bash
/openai-cli {
  "prompt": "Compare CSV parsing libraries for React: PapaParse vs csv-parser vs react-csv",
  "model": "o3-mini",
  "sandbox": "read-only"
}
```

---

#### 🔻 Trio C: Anträge

**Agent C1: API-Architect**
- Output: `backend/app/routers/antraege.py` (~250 Zeilen)
- Endpoints:
  ```
  POST   /v1/antraege
  GET    /v1/antraege
  PUT    /v1/antraege/{id}/approve
  PUT    /v1/antraege/{id}/reject
  DELETE /v1/antraege/{id}
  ```

**Agent C2: Web-App-Architect**
- Output:
  ```
  frontend/src/components/Antraege/
    AntraegeList.tsx (~180 Zeilen)
    AntraegeForm.tsx (~200 Zeilen)
    AntraegeApproval.tsx (~150 Zeilen)
    AntraegeStatus.tsx (~80 Zeilen)
  ```

**Agent C3: Tech-Lead-Architect**
- Task: Antrags-State-Machine Review (Pending → Approved/Rejected)
- Output: `docs/architecture/antrag_state_machine.md` (~180 Zeilen)

---

### Koordination Meilenstein 3

```mermaid
graph TD
    A[Start M3] --> A1[Trio A1: API]
    A --> B1[Trio B1: API]
    A --> C1[Trio C1: API]

    A1 --> A2[Trio A2: Web]
    B1 --> B2[Trio B2: Web]
    C1 --> C2[Trio C2: Web]

    A --> A3[Trio A3: Explore]
    A --> B3[Trio B3: Explore]
    A --> C3[Trio C3: Tech-Lead]

    A2 --> Z[M3 Complete]
    B2 --> Z
    C2 --> Z
    A3 --> Z
    B3 --> Z
    C3 --> Z
```

**Parallele Execution**: ALLE 9 Agents können gleichzeitig starten!
- A1, B1, C1 (Backend) parallel
- A2, B2, C2 (Frontend) warten kurz auf A1, B1, C1
- A3, B3, C3 (Research) komplett unabhängig

**File-Conflicts**: KEINE (separate Dateien pro Trio)

---

## Meilenstein 4-6: Agent-Aufteilungen

(Analog zu M1-M3, siehe MULTI_AGENT_ROADMAP.md)

---

## MCP-Plugin Nutzungs-Log

### Template für MCP-Calls

```markdown
## MCP-Call Log

**Timestamp**: 2025-01-16 14:30
**Agent**: performance-engineer
**Plugin**: Gemini
**Task**: Rundungslogik-Optimierung

**Command**:
\`\`\`bash
/gemini-cli {
  "prompt": "Optimize Python rounding function for <5ms latency",
  "model": "gemini-2.5-pro"
}
\`\`\`

**Output**:
- Verwendung von `decimal.Decimal` statt `float`
- Lookup-Table für häufige Rundungen
- Benchmark: 2.3ms durchschnittlich

**Integration**:
- [ ] Code übernommen (teilweise)
- [x] Benchmark validiert
- [x] Unit-Tests erweitert
```

### Logging aller MCP-Calls

**Datei**: `docs/planning/mcp_call_log.md`

**Format**:
- 1 Eintrag pro MCP-Call
- Timestamp, Agent, Plugin, Task
- Command + Output
- Integration-Status

---

## Konflikt-Resolution-Protokoll

### Scenario 1: Zwei Agents bearbeiten dieselbe Datei

**Problem**: Agent A (api-architect) und Agent B (security-reviewer) wollen beide `backend/app/routers/clockin.py` ändern

**Lösung**:
1. Agent A committed zuerst (Feature-Branch `m2/api/clockin`)
2. Agent B wartet auf Commit von Agent A
3. Agent B merget Branch von Agent A
4. Agent B macht seine Änderungen (Security-Fixes)
5. Agent B committed (Feature-Branch `m2/security/clockin-audit`)

**Merge-Order**:
```bash
git checkout main
git merge m2/api/clockin           # ZUERST
git merge m2/security/clockin-audit  # DANN
```

---

### Scenario 2: MCP-Plugin-Fehler

**Problem**: Codex-Call schlägt fehl (Rate-Limit)

**Fallback**:
1. Wechsel zu Gemini für dieselbe Aufgabe
2. Wenn Gemini auch fehlschlägt → Claude übernimmt manuell
3. Logging des Fehlers in `mcp_call_log.md`

**Command**:
```bash
# Ursprünglich Codex
/openai-cli { "prompt": "...", "model": "o3-mini" }
# Error: Rate limit exceeded

# Fallback zu Gemini
/gemini-cli { "prompt": "...", "model": "gemini-2.5-pro" }
```

---

## Testing pro Agent

### Unit-Tests (Agent-eigene Tests)

**Regel**: Jeder Agent erstellt Unit-Tests für seine Outputs

**Beispiel (Agent: API-Architect)**:
```python
# tests/test_clockin_api.py (erstellt von Agent)

def test_clockin_post_success():
    response = client.post("/v1/clockin", json={"typ": "komm"})
    assert response.status_code == 201
    assert "gerundet_to" in response.json()

def test_clockin_invalid_typ():
    response = client.post("/v1/clockin", json={"typ": "invalid"})
    assert response.status_code == 422
```

---

### Integration-Tests (Cross-Agent)

**Verantwortlich**: tech-lead-architect (nach allen Agents)

**Beispiel**:
```python
# tests/integration/test_clockin_flow.py

def test_full_clockin_workflow():
    # 1. User authentifiziert sich
    login_response = client.post("/v1/auth/login", json={"email": "...", "password": "..."})
    token = login_response.json()["access_token"]

    # 2. Zeitstempel erfassen
    clockin_response = client.post(
        "/v1/clockin",
        json={"typ": "komm"},
        headers={"Authorization": f"Bearer {token}"}
    )
    assert clockin_response.status_code == 201

    # 3. Historie abrufen
    history_response = client.get(
        "/v1/clockin/history",
        headers={"Authorization": f"Bearer {token}"}
    )
    assert len(history_response.json()["data"]) == 1
```

---

## Nächste Schritte

### 1. Meilenstein 1 Kickoff

**Befehl** (Pseudo-Code für parallele Agent-Execution):
```bash
claude-code orchestrate meilenstein-1 \
  --agent devops-infra-engineer:PostgreSQL 16-setup \
  --agent security-reviewer:rls-audit \
  --agent api-architect:openapi-schema \
  --agent web-app-architect:frontend-architecture \
  --parallel
```

**Monitoring**:
```bash
# Agent-Status abfragen
claude-code agent status --meilenstein m1

# Output:
# ✅ devops-infra-engineer: COMPLETED (PostgreSQL 16-setup)
# 🔄 security-reviewer: IN_PROGRESS (rls-audit)
# ⏳ api-architect: WAITING (openapi-schema)
# ✅ web-app-architect: COMPLETED (frontend-architecture)
```

---

### 2. MCP-Plugins vorbereiten

```bash
# Installation
npm install -g @openai/codex
# Gemini CLI gemäß Dokumentation

# Authentifizierung
codex login
# Gemini: gemini auth login

# Test-Calls
/openai-cli { "prompt": "Test", "model": "o3-mini" }
/gemini-cli { "prompt": "Test", "model": "gemini-2.5-pro" }
```

---

### 3. Quality Gates aktivieren

```bash
# Pre-Commit Hooks
pre-commit install

# GitHub Actions Workflows
git add .github/workflows/*.yml
git commit -m "Add CI/CD workflows"
git push
```

---

**Diese Orchestrierungs-Matrix ist SOFORT EINSETZBAR** - alle Agent-Zuweisungen, Dependencies und Koordinations-Mechanismen sind definiert.
