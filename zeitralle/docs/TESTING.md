# TimeStamps - Testing-Strategie & Quality Gates

## TESTING-PYRAMIDE

```
                    ╱╲
                   ╱E2E╲           10% - End-to-End Tests
                  ╱──────╲
                 ╱────────╲
                ╱Integration╲      30% - Integration Tests
               ╱──────────────╲
              ╱────────────────╲
             ╱  Unit Tests      ╲   60% - Unit Tests
            ╱────────────────────╲
```

**Ziel**: 80% Code Coverage in Phase 1

---

## UNIT TESTS (60% der Tests)

### Backend Unit Tests (pytest)

#### Test-Struktur
```
backend/tests/unit/
├── test_rundung.py          # Rundungslogik (KRITISCH!)
├── test_auth.py             # JWT, Login, Logout
├── test_zeit_service.py     # Arbeitsdauer-Berechnung
├── test_kolonne_service.py  # Kolonnen-Verwaltung
├── test_export_service.py   # CSV-Export
└── test_validators.py       # Input-Validierung
```

#### Beispiel: Rundungslogik-Tests

```python
# backend/tests/unit/test_rundung.py

import pytest
from datetime import datetime, timedelta
from app.utils.rundung import rundung_service, RundungsTyp


class TestRundungslogik:
    """
    KRITISCH: Diese Tests MÜSSEN alle passieren!
    Rundungsfehler = finanzielle Auswirkungen
    """

    @pytest.mark.parametrize("input_time,expected", [
        ("2025-01-16 07:00:00", "2025-01-16 07:00:00"),  # Exakt
        ("2025-01-16 07:02:00", "2025-01-16 07:00:00"),  # Abrunden
        ("2025-01-16 07:02:29", "2025-01-16 07:00:00"),  # < 50%
        ("2025-01-16 07:02:31", "2025-01-16 07:05:00"),  # >= 50%
        ("2025-01-16 07:03:00", "2025-01-16 07:05:00"),  # Aufrunden
        ("2025-01-16 07:07:00", "2025-01-16 07:05:00"),  # Abrunden
        ("2025-01-16 07:08:00", "2025-01-16 07:10:00"),  # Aufrunden
        ("2025-01-16 23:58:00", "2025-01-17 00:00:00"),  # Mitternachts-Übergang
    ])
    def test_5_min_rundung(self, input_time, expected):
        input_dt = datetime.fromisoformat(input_time)
        expected_dt = datetime.fromisoformat(expected)
        result = rundung_service.runde_zeit(input_dt, RundungsTyp.FUENF_MIN)
        assert result == expected_dt, f"Erwartet {expected}, bekam {result}"

    def test_keine_rundung(self):
        time = datetime(2025, 1, 16, 7, 2, 37)
        result = rundung_service.runde_zeit(time, RundungsTyp.KEINE)
        assert result == time

    def test_15_min_rundung(self):
        time = datetime(2025, 1, 16, 7, 8, 0)  # 8 Min nach 7
        result = rundung_service.runde_zeit(time, RundungsTyp.FUENFZEHN_MIN)
        # Erwartung: 7:15 (8 Min > 7.5 Min = 50% von 15 Min)
        assert result == datetime(2025, 1, 16, 7, 15, 0)

    def test_arbeitsdauer_ohne_pause(self):
        start = datetime(2025, 1, 16, 8, 0, 0)
        ende = datetime(2025, 1, 16, 17, 0, 0)
        dauer = rundung_service.berechne_arbeitsdauer(start, ende)
        assert dauer == timedelta(hours=9)

    def test_arbeitsdauer_mit_pausen(self):
        start = datetime(2025, 1, 16, 8, 0, 0)
        ende = datetime(2025, 1, 16, 17, 0, 0)
        pausen = [
            (datetime(2025, 1, 16, 12, 0, 0), datetime(2025, 1, 16, 12, 30, 0)),
        ]
        dauer = rundung_service.berechne_arbeitsdauer(start, ende, pausen)
        assert dauer == timedelta(hours=8, minutes=30)
```

**Command**: `pytest backend/tests/unit/test_rundung.py -v --cov`

---

#### Beispiel: Auth-Tests

```python
# backend/tests/unit/test_auth.py

import pytest
from app.core.security import create_access_token, verify_token


def test_jwt_token_creation():
    user_id = "123e4567-e89b-12d3-a456-426614174000"
    tenant_id = "tenant-123"

    token = create_access_token(
        data={"sub": user_id, "tenant_id": tenant_id}
    )

    assert token is not None
    assert isinstance(token, str)

def test_jwt_token_verification():
    user_id = "123e4567-e89b-12d3-a456-426614174000"
    token = create_access_token(data={"sub": user_id})

    payload = verify_token(token)
    assert payload["sub"] == user_id

def test_expired_token():
    # Token mit -1 Minuten Ablauf (sofort abgelaufen)
    token = create_access_token(
        data={"sub": "test"},
        expires_delta=timedelta(minutes=-1)
    )

    with pytest.raises(HTTPException) as exc:
        verify_token(token)
    assert exc.value.status_code == 401
```

---

### Frontend Unit Tests (Vitest)

#### Test-Struktur
```
frontend/src/tests/
├── components/
│   ├── ClockInButton.test.tsx
│   ├── ZeitListe.test.tsx
│   └── AntragForm.test.tsx
├── hooks/
│   ├── useAuth.test.ts
│   └── useZeiterfassung.test.ts
└── utils/
    ├── date.utils.test.ts
    └── validation.test.ts
```

#### Beispiel: Component Tests

```typescript
// frontend/src/tests/components/ClockInButton.test.tsx

import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { ClockInButton } from '@/components/zeiterfassung/ClockInButton';
import { vi } from 'vitest';

describe('ClockInButton', () => {
  it('zeigt alle 4 Buttons an', () => {
    render(<ClockInButton />);

    expect(screen.getByText('Kommen')).toBeInTheDocument();
    expect(screen.getByText('Pause Start')).toBeInTheDocument();
    expect(screen.getByText('Pause Ende')).toBeInTheDocument();
    expect(screen.getByText('Gehen')).toBeInTheDocument();
  });

  it('sendet ClockIn Request bei Klick', async () => {
    const mockClockIn = vi.fn();
    render(<ClockInButton onClockIn={mockClockIn} />);

    const kommenButton = screen.getByText('Kommen');
    fireEvent.click(kommenButton);

    await waitFor(() => {
      expect(mockClockIn).toHaveBeenCalledWith({ typ: 'kommen' });
    });
  });

  it('zeigt Success-Toast nach erfolgreichem ClockIn', async () => {
    render(<ClockInButton />);

    const kommenButton = screen.getByText('Kommen');
    fireEvent.click(kommenButton);

    await waitFor(() => {
      expect(screen.getByText(/erfolgreich gestempelt/i)).toBeInTheDocument();
    });
  });

  it('disabled Buttons wenn offline', () => {
    // Mock navigator.onLine
    Object.defineProperty(navigator, 'onLine', { value: false, writable: true });

    render(<ClockInButton />);

    const buttons = screen.getAllByRole('button');
    buttons.forEach(button => {
      expect(button).toBeDisabled();
    });
  });
});
```

**Command**: `npm run test`

---

## INTEGRATION TESTS (30% der Tests)

### Backend Integration Tests

```python
# backend/tests/integration/test_zeiterfassung_flow.py

import pytest
from httpx import AsyncClient
from app.main import app


@pytest.mark.asyncio
async def test_complete_clockin_flow():
    """
    Test: Kompletter Zeiterfassungs-Flow
    1. Login
    2. Clock In (Kommen)
    3. Clock In (Pause Start)
    4. Clock In (Pause Ende)
    5. Clock In (Gehen)
    6. Historie abrufen
    7. Arbeitsdauer prüfen
    """
    async with AsyncClient(app=app, base_url="http://test") as client:
        # 1. Login
        login_response = await client.post("/api/v1/auth/login", json={
            "email": "test@zeitralle.local",
            "password": "testpass123"
        })
        assert login_response.status_code == 200
        token = login_response.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # 2. Kommen (08:00)
        clock_in_response = await client.post(
            "/api/v1/zeiterfassung/clockin",
            json={"typ": "kommen", "auftrag_id": None, "kolonne_id": "test-kolonne"},
            headers=headers
        )
        assert clock_in_response.status_code == 200
        assert "gerundet" in clock_in_response.json()

        # 3. Pause Start (12:00)
        pause_start = await client.post(
            "/api/v1/zeiterfassung/clockin",
            json={"typ": "pause_start"},
            headers=headers
        )
        assert pause_start.status_code == 200

        # 4. Pause Ende (12:30)
        pause_ende = await client.post(
            "/api/v1/zeiterfassung/clockin",
            json={"typ": "pause_ende"},
            headers=headers
        )
        assert pause_ende.status_code == 200

        # 5. Gehen (17:00)
        clock_out = await client.post(
            "/api/v1/zeiterfassung/clockin",
            json={"typ": "gehen"},
            headers=headers
        )
        assert clock_out.status_code == 200

        # 6. Historie abrufen
        historie = await client.get(
            "/api/v1/zeiterfassung/heute",
            headers=headers
        )
        assert historie.status_code == 200
        eintraege = historie.json()
        assert len(eintraege) == 4  # Kommen, Pause Start/Ende, Gehen

        # 7. Arbeitsdauer prüfen
        dauer = await client.get(
            "/api/v1/zeiterfassung/arbeitsdauer?datum=2025-01-16",
            headers=headers
        )
        assert dauer.status_code == 200
        assert dauer.json()["netto_stunden"] == 8.5  # 9h - 0.5h Pause
```

**Command**: `pytest backend/tests/integration/ -v`

---

### Frontend Integration Tests (Cypress/Playwright)

```typescript
// frontend/cypress/e2e/zeiterfassung.cy.ts

describe('Zeiterfassung Flow', () => {
  beforeEach(() => {
    cy.login('test@zeitralle.local', 'testpass123');
    cy.visit('/dashboard');
  });

  it('kompletter Tag-Flow: Kommen → Pause → Gehen', () => {
    // Kommen stempeln
    cy.get('[data-testid="btn-kommen"]').click();
    cy.get('.toast-success').should('contain', 'Erfolgreich gestempelt');

    // Prüfe Status
    cy.get('[data-testid="aktueller-status"]').should('contain', 'Seit 08:00 gestempelt');

    // Pause Start
    cy.get('[data-testid="btn-pause-start"]').click();
    cy.get('.toast-success').should('be.visible');

    // Pause Ende
    cy.get('[data-testid="btn-pause-ende"]').click();

    // Gehen
    cy.get('[data-testid="btn-gehen"]').click();

    // Historie prüfen
    cy.visit('/zeiterfassung/historie');
    cy.get('table tbody tr').should('have.length', 4);

    // Arbeitsdauer prüfen
    cy.get('[data-testid="arbeitsdauer-heute"]').should('contain', '8.5h');
  });

  it('verhindert doppeltes Kommen-Stempeln', () => {
    cy.get('[data-testid="btn-kommen"]').click();
    cy.get('.toast-success').should('be.visible');

    // Erneutes Kommen sollte Fehler werfen
    cy.get('[data-testid="btn-kommen"]').click();
    cy.get('.toast-error').should('contain', 'Bereits gestempelt');
  });
});
```

**Command**: `npm run test:e2e`

---

## END-TO-END TESTS (10% der Tests)

### Kritische User Journeys

```typescript
// frontend/cypress/e2e/critical_flows.cy.ts

describe('Kritische User Journeys', () => {

  it('Journey 1: Neuer Mitarbeiter → Erste Zeiterfassung', () => {
    // 1. Registration
    cy.visit('/register');
    cy.get('[name="email"]').type('neuer@example.de');
    cy.get('[name="password"]').type('SecurePass123!');
    cy.get('[type="submit"]').click();

    // 2. Email-Bestätigung (Mock)
    cy.task('confirmEmail', 'neuer@example.de');

    // 3. Login
    cy.login('neuer@example.de', 'SecurePass123!');

    // 4. Erste Zeiterfassung
    cy.visit('/dashboard');
    cy.get('[data-testid="btn-kommen"]').click();
    cy.get('.toast-success').should('be.visible');

    // 5. Profil prüfen
    cy.visit('/profil');
    cy.get('[data-testid="arbeitszeitkonto"]').should('be.visible');
  });

  it('Journey 2: Admin → Kolonne erstellen → Mitarbeiter zuweisen', () => {
    cy.login('admin@zeitralle.local', 'adminpass');

    // Kolonne erstellen
    cy.visit('/admin/kolonnen');
    cy.get('[data-testid="btn-neue-kolonne"]').click();
    cy.get('[name="name"]').type('Kolonne A');
    cy.get('[name="kolonnenführer"]').select('Max Mustermann');
    cy.get('[type="submit"]').click();

    // Mitarbeiter zuweisen
    cy.get('table').contains('Kolonne A').click();
    cy.get('[data-testid="btn-mitarbeiter-hinzufuegen"]').click();
    cy.get('[name="mitarbeiter"]').select('Anna Schmidt');
    cy.get('[type="submit"]').click();

    // Validierung
    cy.get('table').contains('Anna Schmidt').should('be.visible');
  });

  it('Journey 3: User → Urlaub beantragen → Admin genehmigt', () => {
    // User beantragt Urlaub
    cy.login('user@zeitralle.local', 'userpass');
    cy.visit('/antraege/neu');
    cy.get('[name="typ"]').select('Urlaub');
    cy.get('[name="von"]').type('2025-02-01');
    cy.get('[name="bis"]').type('2025-02-07');
    cy.get('[name="grund"]').type('Jahresurlaub');
    cy.get('[type="submit"]').click();
    cy.get('.toast-success').should('contain', 'Antrag eingereicht');

    // Logout User
    cy.logout();

    // Admin genehmigt
    cy.login('admin@zeitralle.local', 'adminpass');
    cy.visit('/admin/antraege');
    cy.get('table').contains('user@zeitralle.local').parent().within(() => {
      cy.get('[data-testid="btn-genehmigen"]').click();
    });
    cy.get('.toast-success').should('contain', 'Antrag genehmigt');

    // Validierung: User sieht genehmigten Status
    cy.logout();
    cy.login('user@zeitralle.local', 'userpass');
    cy.visit('/antraege');
    cy.get('table').contains('Genehmigt').should('be.visible');
  });
});
```

---

## QUALITY GATES

### Gate 1: Pre-Commit (lokaler Git Hook)

```bash
# .git/hooks/pre-commit

#!/bin/bash

echo "Running pre-commit checks..."

# Backend: Linting & Type Check
cd backend
ruff check app/
mypy app/

# Frontend: Linting & Type Check
cd ../frontend
npm run lint
npm run type-check

# Unit Tests (nur geänderte Dateien)
npm run test -- --changed

if [ $? -ne 0 ]; then
    echo "❌ Pre-commit checks failed! Fix errors before committing."
    exit 1
fi

echo "✅ Pre-commit checks passed!"
```

---

### Gate 2: Pull Request (GitHub Actions)

```yaml
# .github/workflows/pr-checks.yml

name: PR Quality Checks

on:
  pull_request:
    branches: [main, develop]

jobs:
  backend-tests:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - uses: actions/setup-python@v4
        with:
          python-version: '3.11'
      - run: pip install -r backend/requirements.txt
      - run: pytest backend/tests/ --cov --cov-report=xml
      - name: Upload coverage
        uses: codecov/codecov-action@v3

  frontend-tests:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - uses: actions/setup-node@v3
        with:
          node-version: '18'
      - run: npm ci --prefix frontend
      - run: npm run test --prefix frontend
      - run: npm run build --prefix frontend

  security-scan:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - name: Run Snyk Security Scan
        uses: snyk/actions/node@master
        env:
          SNYK_TOKEN: ${{ secrets.SNYK_TOKEN }}
```

**Mindestanforderungen für PR-Merge**:
- [ ] Alle Tests bestehen (Backend + Frontend)
- [ ] Code Coverage >= 80%
- [ ] Keine kritischen Security-Vulnerabilities
- [ ] Linting ohne Fehler
- [ ] Type-Check erfolgreich

---

### Gate 3: Pre-Production (Staging)

**Checkliste vor Deployment zu Staging**:
- [ ] Alle Feature-Branches gemerged
- [ ] Integration Tests bestanden
- [ ] E2E Tests auf Staging-Environment
- [ ] Performance Tests (Lighthouse Score >90)
- [ ] Security Scan (OWASP Top 10)
- [ ] Database Migrations getestet
- [ ] Backup vorhanden

**Command**: `npm run deploy:staging`

---

### Gate 4: Production Launch (v1.0)

**Go/No-Go Kriterien**:

**MUSS (Blocker)**:
- [ ] Alle P0 Features implementiert & getestet
- [ ] Test Coverage >= 80%
- [ ] Keine kritischen Bugs (Severity 1)
- [ ] Performance: API <500ms, Frontend <2s
- [ ] Security: Keine HIGH/CRITICAL Vulnerabilities
- [ ] DSGVO-Compliance validiert
- [ ] Backup & Recovery Plan getestet
- [ ] Monitoring & Alerting aktiv

**SOLL (Nice-to-Have)**:
- [ ] Alle P1 Features implementiert
- [ ] Dokumentation vollständig
- [ ] Onboarding-Tutorial vorhanden
- [ ] Support-Ticketsystem eingerichtet

**Command**: `npm run deploy:production`

---

## PERFORMANCE TESTING

### Load Testing (Locust)

```python
# backend/tests/load/locustfile.py

from locust import HttpUser, task, between

class TimeStampsUser(HttpUser):
    wait_time = between(1, 5)

    def on_start(self):
        # Login
        response = self.client.post("/api/v1/auth/login", json={
            "email": "test@zeitralle.local",
            "password": "testpass"
        })
        self.token = response.json()["access_token"]
        self.headers = {"Authorization": f"Bearer {self.token}"}

    @task(3)
    def clock_in(self):
        self.client.post(
            "/api/v1/zeiterfassung/clockin",
            json={"typ": "kommen"},
            headers=self.headers
        )

    @task(2)
    def view_dashboard(self):
        self.client.get("/api/v1/dashboard", headers=self.headers)

    @task(1)
    def view_history(self):
        self.client.get("/api/v1/zeiterfassung/historie", headers=self.headers)
```

**Command**: `locust -f backend/tests/load/locustfile.py --host=http://localhost:8000`

**Ziel**: 500 gleichzeitige User, avg Response Time <500ms

---

## MONITORING & METRICS

### Key Performance Indicators (KPIs)

| Metrik                    | Ziel       | Messung                          |
|---------------------------|------------|----------------------------------|
| Test Coverage             | >= 80%     | Codecov                          |
| Build Zeit                | < 5 Min    | GitHub Actions                   |
| Deployment Frequenz       | Täglich    | Git Commits                      |
| Mean Time to Recovery     | < 4h       | Incident Logs                    |
| API Response Time (p95)   | < 500ms    | Sentry Performance               |
| Frontend Load Time (p95)  | < 2s       | Lighthouse CI                    |
| Error Rate                | < 0.1%     | Sentry Error Tracking            |
| Security Vulnerabilities  | 0 Critical | Snyk / Dependabot                |

---

## TESTING TIMELINE

| Phase     | Woche | Testing Activities                                    |
|-----------|-------|-------------------------------------------------------|
| Phase 1.1 | W1    | Unit Tests für Auth & Rundung                         |
| Phase 1.2 | W2    | Unit Tests für Zeiterfassung, Integration Tests       |
| Phase 1.3 | W3    | Unit Tests für Kolonnen/Aufträge                      |
| Phase 1.4 | W4    | E2E Tests, Performance Tests, Security Scan           |
| Launch    | W4    | Final QA, User Acceptance Testing (UAT)               |

**WICHTIG**: Tests werden PARALLEL zur Feature-Entwicklung geschrieben (TDD)!
