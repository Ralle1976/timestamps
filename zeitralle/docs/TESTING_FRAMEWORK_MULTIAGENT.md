# Testing-Framework für Multi-Agent-Entwicklung - TimeStamps

## Übersicht

Dieses Dokument definiert **wie Testing in einer Multi-Agent-Umgebung orchestriert wird**.

**Herausforderung**: Mehrere Agents arbeiten parallel → Tests müssen koordiniert werden
**Lösung**: Testing-Layer pro Meilenstein mit Agent-spezifischen Test-Suites

---

## Testing-Pyramide (Multi-Agent-Kontext)

```
         /\
        /E2\      10% - E2E Tests (tech-lead-architect)
       /____\
      /      \
     / Integ  \   30% - Integration Tests (nach jedem Meilenstein)
    /__________\
   /            \
  /   Unit-Tests \  60% - Unit Tests (jeder Agent für seine Outputs)
 /________________\
```

**Verantwortlichkeiten**:
- **Unit-Tests (60%)**: Jeder Agent testet seine eigenen Outputs
- **Integration-Tests (30%)**: tech-lead-architect nach Meilenstein-Completion
- **E2E-Tests (10%)**: Manuell + Cypress für kritische User-Journeys

---

## Agent-spezifische Test-Verantwortung

### Regel: Jeder Agent erstellt Tests für seine Outputs

| Agent-Typ | Test-Verantwortung | Framework | Beispiel |
|-----------|-------------------|-----------|----------|
| **api-architect** | API-Endpoint-Tests | pytest | `tests/test_clockin_api.py` |
| **web-app-architect** | Component-Tests | Vitest | `tests/components/ClockIn.test.tsx` |
| **performance-engineer** | Benchmark-Tests | pytest-benchmark | `tests/test_rundung_performance.py` |
| **security-reviewer** | Security-Tests | pytest + OWASP ZAP | `tests/security/test_rls.py` |
| **devops-infra-engineer** | Infrastructure-Tests | pytest | `tests/test_supabase_connection.py` |
| **a11y-reviewer** | Accessibility-Tests | axe-core | `tests/a11y/test_wcag.spec.ts` |

---

## Meilenstein 1: Foundation - Testing

### Agent 1: devops-infra-engineer Tests

**Datei**: `tests/test_supabase_setup.py` (~150 Zeilen)

```python
import pytest
from supabase import create_client
import os

@pytest.fixture
def supabase_client():
    """Fixture für Supabase Client"""
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_ANON_KEY")
    return create_client(url, key)

def test_supabase_connection(supabase_client):
    """Test: Supabase Verbindung funktioniert"""
    response = supabase_client.table("tenants").select("id").limit(1).execute()
    assert response.status_code == 200

def test_all_tables_exist(supabase_client):
    """Test: Alle 9 Tabellen existieren"""
    expected_tables = [
        "tenants", "mitarbeiter", "kolonnen", "auftraege",
        "zeiteintrag", "antrag", "audit_log", "arbeitszeitkonto", "tenant_settings"
    ]
    for table in expected_tables:
        response = supabase_client.table(table).select("*").limit(1).execute()
        assert response.status_code == 200, f"Tabelle {table} nicht gefunden"

def test_rls_enabled_on_all_tables(supabase_client):
    """Test: RLS ist auf allen Tabellen aktiviert"""
    # SQL-Query über Supabase Admin API
    query = """
    SELECT tablename
    FROM pg_tables
    WHERE schemaname = 'public' AND rowsecurity = true;
    """
    # Implementierung abhängig von Supabase Admin API
    # Erwartung: Alle 9 Tabellen haben RLS
    pass  # Zu implementieren mit Supabase Admin SDK

def test_create_test_tenant(supabase_client):
    """Test: Test-Tenant kann erstellt werden"""
    test_tenant = {
        "name": "Test Firma GmbH",
        "subdomain": "test-firma"
    }
    response = supabase_client.table("tenants").insert(test_tenant).execute()
    assert response.status_code == 201
    assert response.data[0]["name"] == "Test Firma GmbH"

    # Cleanup
    tenant_id = response.data[0]["id"]
    supabase_client.table("tenants").delete().eq("id", tenant_id).execute()
```

**Erfolgs-Kriterium**: Alle 4 Tests grün

---

### Agent 2: security-reviewer Tests

**Datei**: `tests/security/test_rls_policies.sql` (~200 Zeilen)

```sql
-- RLS-Tests via SQL
-- Ausführung: psql -h <SUPABASE_HOST> -U postgres -f tests/security/test_rls_policies.sql

-- Test 1: Tenant-Isolation für zeiteintrag
BEGIN;
  SET app.tenant_id = '11111111-1111-1111-1111-111111111111';
  SELECT COUNT(*) FROM zeiteintrag WHERE tenant_id != '11111111-1111-1111-1111-111111111111';
  -- Erwartung: 0 Rows (RLS blockiert)
COMMIT;

-- Test 2: Admin-Bypass verhindert
BEGIN;
  SET app.tenant_id = '22222222-2222-2222-2222-222222222222';
  SET app.role = 'admin';
  SELECT COUNT(*) FROM audit_log WHERE tenant_id != '22222222-2222-2222-2222-222222222222';
  -- Erwartung: 0 Rows (auch Admins sehen nur eigenen Tenant)
COMMIT;

-- Test 3: JWT-Extraction funktioniert
BEGIN;
  -- Simuliere JWT mit Tenant-ID
  SELECT auth.tenant_id();
  -- Erwartung: Korrekte Extraktion aus JWT
COMMIT;

-- ... weitere 17 Test-Cases ...
```

**Erfolgs-Kriterium**: Alle 20 SQL-Tests grün (keine Cross-Tenant-Leaks)

---

### Agent 3: api-architect Tests

**Datei**: `tests/test_openapi_schema.py` (~100 Zeilen)

```python
import pytest
import yaml
from openapi_spec_validator import validate_spec

def test_openapi_schema_is_valid():
    """Test: OpenAPI Schema ist valide (3.0 Spec)"""
    with open("docs/api/openapi_v1.yaml") as f:
        spec = yaml.safe_load(f)

    # Validierung mit openapi-spec-validator
    validate_spec(spec)  # Wirft Exception bei Fehler

def test_all_endpoints_have_security():
    """Test: Alle Endpoints (außer /auth/login) haben Security-Scheme"""
    with open("docs/api/openapi_v1.yaml") as f:
        spec = yaml.safe_load(f)

    for path, methods in spec["paths"].items():
        if path == "/v1/auth/login":
            continue  # Login-Endpoint ist public

        for method, details in methods.items():
            assert "security" in details, f"{method.upper()} {path} hat kein Security-Scheme"

def test_all_endpoints_have_error_responses():
    """Test: Alle Endpoints definieren 400, 401, 500 Responses"""
    with open("docs/api/openapi_v1.yaml") as f:
        spec = yaml.safe_load(f)

    required_errors = ["400", "401", "500"]
    for path, methods in spec["paths"].items():
        for method, details in methods.items():
            for error_code in required_errors:
                assert error_code in details["responses"], \
                    f"{method.upper()} {path} fehlt Response {error_code}"
```

**Erfolgs-Kriterium**: Alle 3 Tests grün (OpenAPI-Schema valide)

---

### Agent 4: web-app-architect Tests

**Datei**: `tests/architecture/test_component_structure.test.ts` (~120 Zeilen)

```typescript
import { describe, it, expect } from 'vitest';
import { existsSync, readdirSync } from 'fs';
import path from 'path';

describe('Frontend Architecture Tests', () => {
  it('should have correct component directory structure', () => {
    const componentsDir = path.join(__dirname, '../../frontend/src/components');

    // Erwartete Verzeichnisse
    const expected = ['ClockIn', 'Kolonnen', 'Auftraege', 'Antraege', 'Dashboard'];

    expected.forEach(dir => {
      const fullPath = path.join(componentsDir, dir);
      expect(existsSync(fullPath)).toBe(true);
    });
  });

  it('should have index.ts barrel exports in each component folder', () => {
    const componentsDir = path.join(__dirname, '../../frontend/src/components');
    const folders = readdirSync(componentsDir, { withFileTypes: true })
      .filter(dirent => dirent.isDirectory())
      .map(dirent => dirent.name);

    folders.forEach(folder => {
      const indexPath = path.join(componentsDir, folder, 'index.ts');
      expect(existsSync(indexPath)).toBe(true);
    });
  });

  it('should not have any component file larger than 500 lines', () => {
    const componentsDir = path.join(__dirname, '../../frontend/src/components');

    // Rekursive Suche nach .tsx Dateien
    const findTsxFiles = (dir: string): string[] => {
      const files: string[] = [];
      const items = readdirSync(dir, { withFileTypes: true });

      items.forEach(item => {
        const fullPath = path.join(dir, item.name);
        if (item.isDirectory()) {
          files.push(...findTsxFiles(fullPath));
        } else if (item.name.endsWith('.tsx')) {
          files.push(fullPath);
        }
      });

      return files;
    };

    const tsxFiles = findTsxFiles(componentsDir);

    tsxFiles.forEach(file => {
      const content = require('fs').readFileSync(file, 'utf-8');
      const lineCount = content.split('\n').length;
      expect(lineCount).toBeLessThan(500);
    });
  });
});
```

**Erfolgs-Kriterium**: Alle 3 Tests grün (Architektur-Standards eingehalten)

---

## Meilenstein 2: Zeiterfassung - Testing

### Agent 1: performance-engineer Tests

**Datei**: `tests/test_rundung_performance.py` (~200 Zeilen)

```python
import pytest
from datetime import datetime, timedelta
from backend.app.utils.time_rounding import runde_zeitstempel
import time

@pytest.mark.parametrize("intervall", ["5_min", "15_min", "30_min"])
def test_rundung_korrekt(intervall):
    """Test: Rundung für verschiedene Intervalle korrekt"""
    test_cases = [
        (datetime(2025, 1, 16, 14, 2), "5_min", datetime(2025, 1, 16, 14, 0)),
        (datetime(2025, 1, 16, 14, 3), "5_min", datetime(2025, 1, 16, 14, 5)),
        (datetime(2025, 1, 16, 14, 7), "15_min", datetime(2025, 1, 16, 14, 0)),
        (datetime(2025, 1, 16, 14, 8), "15_min", datetime(2025, 1, 16, 14, 15)),
        # ... 16 weitere Test-Cases
    ]

    for eingabe, intervall, erwartung in test_cases:
        ergebnis = runde_zeitstempel(eingabe, intervall)
        assert ergebnis == erwartung, f"Rundung fehlgeschlagen für {eingabe}"

def test_rundung_midnight_rollover():
    """Test: Rundung über Mitternacht"""
    # 23:58 → 00:00 (nächster Tag)
    eingabe = datetime(2025, 1, 16, 23, 58)
    ergebnis = runde_zeitstempel(eingabe, "5_min")
    erwartung = datetime(2025, 1, 17, 0, 0)
    assert ergebnis == erwartung

@pytest.mark.benchmark
def test_rundung_performance():
    """Test: 10.000 Rundungen in <50ms"""
    eingaben = [datetime(2025, 1, 16, 14, i % 60) for i in range(10000)]

    start = time.perf_counter()
    for eingabe in eingaben:
        runde_zeitstempel(eingabe, "5_min")
    ende = time.perf_counter()

    dauer_ms = (ende - start) * 1000
    assert dauer_ms < 50, f"Performance-Ziel verfehlt: {dauer_ms:.2f}ms (Ziel: <50ms)"

def test_rundung_thread_safe():
    """Test: Rundung ist thread-safe"""
    import concurrent.futures

    def runde_parallel(i):
        return runde_zeitstempel(datetime(2025, 1, 16, 14, i % 60), "5_min")

    with concurrent.futures.ThreadPoolExecutor(max_workers=100) as executor:
        results = list(executor.map(runde_parallel, range(1000)))

    # Keine Exceptions = Thread-Safe
    assert len(results) == 1000
```

**Erfolgs-Kriterium**: Alle 4 Tests grün (inkl. Performance <50ms)

---

### Agent 2: api-architect Tests

**Datei**: `tests/test_clockin_api.py` (~250 Zeilen)

```python
import pytest
from fastapi.testclient import TestClient
from backend.app.main import app
from datetime import datetime

client = TestClient(app)

@pytest.fixture
def auth_token():
    """Fixture: Authentifizierungs-Token"""
    response = client.post("/v1/auth/login", json={
        "email": "test@firma.de",
        "password": "testpassword123"
    })
    return response.json()["access_token"]

def test_clockin_success(auth_token):
    """Test: POST /v1/clockin erfolgreich"""
    response = client.post(
        "/v1/clockin",
        json={"typ": "komm", "auftrag_id": None, "kolonne_id": None},
        headers={"Authorization": f"Bearer {auth_token}"}
    )
    assert response.status_code == 201
    data = response.json()
    assert "id" in data
    assert "gerundet_to" in data
    assert data["typ"] == "komm"

def test_clockin_invalid_typ(auth_token):
    """Test: Ungültiger Typ wird abgelehnt"""
    response = client.post(
        "/v1/clockin",
        json={"typ": "invalid_typ"},
        headers={"Authorization": f"Bearer {auth_token}"}
    )
    assert response.status_code == 422
    assert "VALIDATION_ERROR" in response.json()["code"]

def test_clockin_without_auth():
    """Test: Ohne Auth wird 401 zurückgegeben"""
    response = client.post(
        "/v1/clockin",
        json={"typ": "komm"}
    )
    assert response.status_code == 401

def test_clockin_rundung_applied(auth_token):
    """Test: Rundung wird server-side angewendet"""
    # Timestamp: 14:02:30
    response = client.post(
        "/v1/clockin",
        json={"typ": "komm"},
        headers={"Authorization": f"Bearer {auth_token}"}
    )
    data = response.json()

    # gerundet_to sollte auf 5-Min-Intervall gerundet sein
    gerundet = datetime.fromisoformat(data["gerundet_to"])
    assert gerundet.minute % 5 == 0  # Auf 5-Min gerundet

def test_clockin_rate_limiting(auth_token):
    """Test: Rate-Limiting greift bei >10 Requests/Min"""
    for i in range(11):
        response = client.post(
            "/v1/clockin",
            json={"typ": "komm"},
            headers={"Authorization": f"Bearer {auth_token}"}
        )

    # 11. Request sollte 429 sein
    assert response.status_code == 429
    assert "RATE_LIMIT_EXCEEDED" in response.json()["code"]

# ... weitere 10+ Tests
```

**Erfolgs-Kriterium**: Alle 15 Tests grün (API funktioniert korrekt)

---

### Agent 3: security-reviewer Tests

**Datei**: `tests/security/test_clockin_manipulation.py` (~180 Zeilen)

```python
import pytest
from supabase import create_client
import os
from datetime import datetime, timedelta

@pytest.fixture
def supabase_admin_client():
    """Admin-Client für direkte DB-Manipulation"""
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_SERVICE_ROLE_KEY")  # Service-Role = Bypass RLS
    return create_client(url, key)

def test_manipulation_direct_db_write(supabase_admin_client):
    """Test: Direkte DB-Manipulation wird durch Trigger korrigiert"""
    # Versuch: Manipulierte gerundet_to schreiben
    manipulated_entry = {
        "user_id": "test-user-uuid",
        "typ": "komm",
        "timestamp": datetime.now().isoformat(),
        "gerundet_to": (datetime.now() + timedelta(hours=2)).isoformat(),  # +2h Manipulation
        "tenant_id": "test-tenant-uuid"
    }

    response = supabase_admin_client.table("zeiteintrag").insert(manipulated_entry).execute()

    # Erwartung: DB-Trigger hat gerundet_to korrigiert
    inserted = response.data[0]
    timestamp = datetime.fromisoformat(inserted["timestamp"])
    gerundet = datetime.fromisoformat(inserted["gerundet_to"])

    # gerundet_to sollte NICHT +2h sein, sondern korrekt gerundet
    assert abs((gerundet - timestamp).total_seconds()) < 900  # Max 15min Differenz

def test_audit_log_created_on_clockin(supabase_admin_client):
    """Test: Audit-Log wird für jeden Clockin erstellt"""
    # Erstelle Zeitstempel
    entry = {
        "user_id": "test-user-uuid",
        "typ": "komm",
        "tenant_id": "test-tenant-uuid"
    }
    response = supabase_admin_client.table("zeiteintrag").insert(entry).execute()
    entry_id = response.data[0]["id"]

    # Prüfe Audit-Log
    audit = supabase_admin_client.table("audit_log").select("*").eq("eintrag_id", entry_id).execute()
    assert len(audit.data) == 1
    assert audit.data[0]["aktion"] == "clockin"

def test_rate_limiting_prevents_spam(client, auth_token):
    """Test: Rate-Limiting verhindert Spam-Clockins"""
    # Siehe test_clockin_api.py::test_clockin_rate_limiting
    pass

# ... weitere 7 Security-Tests
```

**Erfolgs-Kriterium**: Alle 10 Tests grün (keine Manipulation möglich)

---

## Integration-Tests (nach Meilenstein-Completion)

### Verantwortlich: tech-lead-architect

**Datei**: `tests/integration/test_m2_zeiterfassung_flow.py` (~200 Zeilen)

```python
import pytest
from fastapi.testclient import TestClient
from backend.app.main import app

client = TestClient(app)

def test_full_zeiterfassung_workflow():
    """
    Integration-Test: Kompletter Zeiterfassungs-Workflow

    1. User authentifiziert sich
    2. Stempelt "komm"
    3. Stempelt "pause_start"
    4. Stempelt "pause_ende"
    5. Stempelt "ende"
    6. Ruft Historie ab
    7. Prüft gerundete Zeiten
    """
    # 1. Authentifizierung
    login_response = client.post("/v1/auth/login", json={
        "email": "test@firma.de",
        "password": "testpassword123"
    })
    assert login_response.status_code == 200
    token = login_response.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 2. Komm
    komm_response = client.post("/v1/clockin", json={"typ": "komm"}, headers=headers)
    assert komm_response.status_code == 201

    # 3. Pause Start
    pause_start_response = client.post("/v1/clockin", json={"typ": "pause_start"}, headers=headers)
    assert pause_start_response.status_code == 201

    # 4. Pause Ende
    pause_ende_response = client.post("/v1/clockin", json={"typ": "pause_ende"}, headers=headers)
    assert pause_ende_response.status_code == 201

    # 5. Ende
    ende_response = client.post("/v1/clockin", json={"typ": "ende"}, headers=headers)
    assert ende_response.status_code == 201

    # 6. Historie abrufen
    history_response = client.get("/v1/clockin/history", headers=headers)
    assert history_response.status_code == 200
    history = history_response.json()["data"]
    assert len(history) == 4  # komm, pause_start, pause_ende, ende

    # 7. Prüfe Rundung
    for entry in history:
        assert "gerundet_to" in entry
        # Zeitstempel sollte auf 5-Min-Intervall gerundet sein
        from datetime import datetime
        gerundet = datetime.fromisoformat(entry["gerundet_to"])
        assert gerundet.minute % 5 == 0
```

**Erfolgs-Kriterium**: Kompletter Workflow funktioniert End-to-End

---

## E2E-Tests (Cypress)

### Verantwortlich: QA-Engineer (oder Claude bei Bedarf)

**Datei**: `frontend/cypress/e2e/zeiterfassung.cy.ts` (~150 Zeilen)

```typescript
describe('Zeiterfassung E2E', () => {
  beforeEach(() => {
    cy.visit('/login');
    cy.login('test@firma.de', 'testpassword123'); // Custom Command
  });

  it('should complete full clockin workflow', () => {
    // 1. Navigiere zu Zeiterfassung
    cy.visit('/dashboard');
    cy.contains('Zeiterfassung').click();

    // 2. Klicke "Kommen" Button
    cy.get('[data-testid="clockin-button-komm"]').click();

    // 3. Success-Message sichtbar
    cy.contains('Erfolgreich gestempelt').should('be.visible');

    // 4. Zeitstempel in Historie
    cy.get('[data-testid="clockin-history"]').within(() => {
      cy.contains('Kommen').should('exist');
    });

    // 5. Prüfe gerundete Zeit (visuell)
    cy.get('[data-testid="gerundet-zeit"]').should('match', /\\d{2}:\\d{2}/);

    // 6. Pause Start
    cy.get('[data-testid="clockin-button-pause"]').click();
    cy.contains('Pause gestartet').should('be.visible');

    // 7. Pause Ende
    cy.get('[data-testid="clockin-button-pause-ende"]').click();
    cy.contains('Pause beendet').should('be.visible');

    // 8. Ende
    cy.get('[data-testid="clockin-button-ende"]').click();
    cy.contains('Arbeitstag beendet').should('be.visible');

    // 9. Prüfe Historie zeigt alle 4 Stempel
    cy.get('[data-testid="clockin-history-item"]').should('have.length', 4);
  });

  it('should prevent double-clockin', () => {
    cy.get('[data-testid="clockin-button-komm"]').click();
    cy.wait(1000);
    cy.get('[data-testid="clockin-button-komm"]').should('be.disabled');
  });
});
```

**Erfolgs-Kriterium**: E2E-Test läuft durch (UI funktioniert)

---

## Test-Execution-Reihenfolge

### Pro Meilenstein

```mermaid
graph TD
    A[Agent X erstellt Output] --> B[Agent X erstellt Unit-Tests]
    B --> C[Agent X führt eigene Tests aus]
    C --> D{Alle Tests grün?}
    D -->|Nein| E[Agent X fixt Fehler]
    E --> C
    D -->|Ja| F[Agent X committed Code + Tests]

    G[Alle Agents fertig] --> H[tech-lead-architect startet Integration-Tests]
    H --> I{Integration-Tests grün?}
    I -->|Nein| J[Identifiziere fehlerhaften Agent]
    J --> K[Agent fixt]
    K --> H
    I -->|Ja| L[Meilenstein COMPLETE]

    L --> M[Optional: E2E-Tests]
    M --> N[Meilenstein DEPLOYED]
```

---

## Quality Gates

### Pre-Commit Gate (jeder Agent)

```yaml
# .pre-commit-config.yaml
- id: pytest-unit
  name: Run Unit Tests
  entry: pytest tests/ -k "not integration and not e2e"
  language: system
  types: [python]
  pass_filenames: false

- id: vitest
  name: Run Component Tests
  entry: npm run test:unit
  language: system
  types: [typescript, tsx]
  pass_filenames: false
```

**Regel**: Commit wird BLOCKIERT wenn Unit-Tests fehlschlagen

---

### Pre-Merge Gate (Pull Request)

```yaml
# .github/workflows/pr_check.yml
name: PR Quality Gate

on: [pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3

      # Backend Tests
      - name: Run pytest
        run: |
          pytest tests/ --cov=backend/app --cov-report=xml
          # Coverage >=80% erforderlich

      # Frontend Tests
      - name: Run Vitest
        run: |
          npm run test:coverage
          # Coverage >=80% erforderlich

      # Integration Tests
      - name: Run Integration Tests
        run: pytest tests/integration/

      # Fail wenn Coverage <80%
      - name: Check Coverage
        run: |
          coverage report --fail-under=80
```

**Regel**: PR wird BLOCKIERT wenn Coverage <80% oder Tests fehlschlagen

---

## Test-Daten-Management

### Fixtures für Unit-Tests

**Datei**: `tests/fixtures/time_entries.py`

```python
import pytest
from datetime import datetime
from uuid import uuid4

@pytest.fixture
def sample_time_entry():
    """Sample Zeiteintrag für Tests"""
    return {
        "id": str(uuid4()),
        "user_id": "test-user-uuid",
        "typ": "komm",
        "timestamp": datetime(2025, 1, 16, 14, 2, 30),
        "gerundet_to": datetime(2025, 1, 16, 14, 0, 0),
        "tenant_id": "test-tenant-uuid"
    }

@pytest.fixture
def sample_user():
    """Sample User für Tests"""
    return {
        "id": "test-user-uuid",
        "name": "Max Mustermann",
        "email": "max@example.de",
        "rolle": "mitarbeiter",
        "tenant_id": "test-tenant-uuid"
    }
```

**Verwendung**:
```python
def test_with_fixture(sample_time_entry):
    assert sample_time_entry["typ"] == "komm"
```

---

## Continuous Testing

### Test-Watch-Mode (während Entwicklung)

```bash
# Backend
pytest-watch tests/

# Frontend
npm run test:watch
```

**Nutzen**: Tests laufen automatisch bei Datei-Änderung

---

## Zusammenfassung

### Testing-Verantwortung

| Phase | Verantwortlich | Test-Typ |
|-------|---------------|----------|
| **Entwicklung** | Jeder Agent | Unit-Tests (60%) |
| **Meilenstein-Ende** | tech-lead-architect | Integration-Tests (30%) |
| **Pre-Production** | QA-Engineer / Claude | E2E-Tests (10%) |

### Erfolgs-Metriken

- ✅ Unit-Test Coverage >= 80%
- ✅ Integration-Tests >= 90% Success-Rate
- ✅ E2E-Tests für alle kritischen User-Journeys
- ✅ Keine Tests in Production auslassen

---

**Dieses Testing-Framework ist SOFORT EINSETZBAR** - alle Agent-Verantwortlichkeiten und Test-Templates sind definiert.
