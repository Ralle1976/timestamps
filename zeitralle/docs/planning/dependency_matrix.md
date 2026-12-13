# TimeStamps - Dependency Matrix & Critical Path Analysis

## TASK DEPENDENCY GRAPH

```
WOCHE 1: FOUNDATION
┌─────────────────────────────────────────────────────────────┐
│                                                             │
│  W1-T1 (PostgreSQL 16 Setup)                                    │
│    ↓                                                        │
│  W1-T2 (Backend Core) ────┐                                │
│    ↓                       ↓                                │
│  W1-T3 (Frontend Core) ←───┘                               │
│    ↓                                                        │
│  W1-T4 (Authentication) ← W1-T2, W1-T3                     │
│    ↓                                                        │
│  W1-T5 (Tenant Context) ← W1-T4                            │
│                                                             │
└─────────────────────────────────────────────────────────────┘

WOCHE 2: ZEITERFASSUNG
┌─────────────────────────────────────────────────────────────┐
│                                                             │
│  W2-T1 (Rundungslogik) ← W1-T2                             │
│    ↓                                                        │
│  W2-T2 (Zeit API) ← W2-T1                                  │
│    ↓                                                        │
│  W2-T3 (ClockIn UI) ← W2-T2                                │
│    ↓                                                        │
│  W2-T4 (History View) ← W2-T3                              │
│    ↓                                                        │
│  W2-T5 (Arbeitsdauer) ← W2-T2                              │
│                                                             │
└─────────────────────────────────────────────────────────────┘

WOCHE 3: KOLONNEN & AUFTRÄGE
┌─────────────────────────────────────────────────────────────┐
│                                                             │
│  W3-T1 (Kolonnen API) ← W1-T2                              │
│    ↓                                                        │
│  W3-T2 (Kolonnen UI) ← W3-T1                               │
│    ↓                                                        │
│  W3-T3 (Kolonnen in ClockIn) ← W3-T2, W2-T3               │
│    │                                                        │
│    ├→ W3-T4 (Aufträge) ← W3-T1                            │
│    │                                                        │
│    └→ W3-T5 (Dashboard) ← W2-T4                           │
│                                                             │
└─────────────────────────────────────────────────────────────┘

WOCHE 4: ANTRÄGE & EXPORT
┌─────────────────────────────────────────────────────────────┐
│                                                             │
│  W4-T1 (Anträge API) ← W1-T2                               │
│    ↓                                                        │
│  W4-T2 (Antrags-Form) ← W4-T1                              │
│    ↓                                                        │
│  W4-T3 (Antrags-Genehmigung) ← W4-T2                       │
│    │                                                        │
│    ├→ W4-T4 (CSV Backend) ← W2-T2                         │
│    │    ↓                                                   │
│    │  W4-T5 (CSV Frontend) ← W4-T4                         │
│    │                                                        │
│    └→ W4-T6 (Testing) ← ALL TASKS                         │
│         ↓                                                   │
│       W4-T7 (Deployment) ← W4-T6                           │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

---

## CRITICAL PATH (Longest Path to Completion)

**Kritischer Pfad** (kann NICHT parallelisiert werden):

```
W1-T1 (4h) → W1-T2 (6h) → W1-T4 (8h) → W2-T1 (6h) → W2-T2 (8h) →
W2-T3 (6h) → W3-T1 (5h) → W3-T2 (6h) → W3-T3 (4h) → W4-T1 (6h) →
W4-T4 (6h) → W4-T6 (8h) → W4-T7 (4h)

TOTAL CRITICAL PATH: 77 Stunden (≈ 19 Arbeitstage bei 4h/Tag)
```

**Parallelisierbare Tasks**:
- W1-T3 kann parallel zu W1-T2 starten
- W2-T4, W2-T5 können parallel laufen
- W3-T4, W3-T5 können parallel laufen
- W4-T2, W4-T3 können nacheinander, aber parallel zu W4-T4

**Zeit-Optimierung durch Parallelität**:
- Original: 120h sequentiell
- Mit Parallelisierung: ~85h
- **Realistische Gesamtdauer**: 3-3.5 Wochen bei Vollzeit

---

## KOORDINATIONS-MATRIX

### Task-zu-Task Dependencies

| Task       | Abhängig von      | Blockiert        | Dateien (Konfliktpotential)           |
|------------|-------------------|------------------|---------------------------------------|
| W1-T1      | -                 | W1-T2            | backend/migrations/base_sql/*.sql             |
| W1-T2      | W1-T1             | W1-T4, W2-T1     | backend/app/main.py                   |
| W1-T3      | -                 | W1-T4            | frontend/src/App.tsx                  |
| W1-T4      | W1-T2, W1-T3      | W1-T5, W2-T3     | auth.service.ts, useAuth.ts           |
| W1-T5      | W1-T4             | -                | middleware.py                         |
| W2-T1      | W1-T2             | W2-T2            | utils/rundung.py                      |
| W2-T2      | W2-T1             | W2-T3, W2-T5     | endpoints/zeiterfassung.py            |
| W2-T3      | W2-T2, W1-T4      | W2-T4, W3-T3     | ClockInButton.tsx                     |
| W2-T4      | W2-T3             | W3-T5            | ZeitListe.tsx                         |
| W2-T5      | W2-T2             | -                | services/zeit_service.py              |
| W3-T1      | W1-T2             | W3-T2, W3-T4     | endpoints/kolonnen.py                 |
| W3-T2      | W3-T1             | W3-T3            | KolonneManagement.tsx                 |
| W3-T3      | W3-T2, W2-T3      | -                | ClockInButton.tsx (KONFLIKT!)         |
| W3-T4      | W3-T1             | -                | endpoints/auftraege.py                |
| W3-T5      | W2-T4             | -                | Dashboard.tsx                         |
| W4-T1      | W1-T2             | W4-T2            | endpoints/antraege.py                 |
| W4-T2      | W4-T1             | W4-T3            | AntragForm.tsx                        |
| W4-T3      | W4-T2             | -                | AntragGenehmigung.tsx                 |
| W4-T4      | W2-T2             | W4-T5            | endpoints/export.py                   |
| W4-T5      | W4-T4             | -                | CSVExport.tsx                         |
| W4-T6      | ALL               | W4-T7            | ALL FILES (Testing)                   |
| W4-T7      | W4-T6             | -                | .github/workflows/*.yml               |

---

## KONFLIKT-VERMEIDUNG

### KRITISCHER KONFLIKT: ClockInButton.tsx

**Problem**:
- W2-T3 erstellt ClockInButton.tsx (Basis-Funktionalität)
- W3-T3 erweitert ClockInButton.tsx (Kolonnen-Dropdown)

**Lösung**:
1. **W2-T3**: Erstelle ClockInButton.tsx mit Props-Placeholder
   ```tsx
   interface ClockInButtonProps {
     kolonneId?: string;  // Placeholder für W3-T3
     auftragId?: string;  // Placeholder für W3-T4
   }
   ```
2. **W3-T3**: NUR Kolonnen-Dropdown hinzufügen, keine Basis-Logik ändern
3. **Commit nach W2-T3**: Sofort committen um Basis zu fixieren
4. **Branch für W3-T3**: Neuer Branch von W2-T3-Commit

### Weitere potentielle Konflikte:

**auth.service.ts** (W1-T4 vs. W1-T5):
- W1-T4: Login/Logout Funktionen
- W1-T5: Tenant-ID-Extraktion
- **Lösung**: W1-T5 wartet auf W1-T4 Completion

**zeit_service.py** (W2-T2 vs. W2-T5):
- W2-T2: CRUD für Zeiteinträge
- W2-T5: Berechnungsfunktionen
- **Lösung**: Separate Service-Klassen (ZeitCRUD vs. ZeitCalculation)

---

## FRONTEND ↔ BACKEND SCHNITTSTELLEN

### API Contract Freeze Dates

| Feature         | API Endpoint                  | Contract Freeze | Frontend Start |
|-----------------|-------------------------------|-----------------|----------------|
| Zeiterfassung   | POST /api/v1/zeiterfassung    | Ende W2-T2      | Start W2-T3    |
| Kolonnen        | POST /api/v1/kolonnen         | Ende W3-T1      | Start W3-T2    |
| Anträge         | POST /api/v1/antraege         | Ende W4-T1      | Start W4-T2    |
| CSV Export      | GET /api/v1/export/csv        | Ende W4-T4      | Start W4-T5    |

**Regel**: Frontend-Arbeit startet ERST nach Backend API-Contract fertig ist!

---

## PostgreSQL 16 SCHEMA ↔ FASTAPI MODELS

### Schema-Migration-Dependencies

| Migration                 | Benötigt für Backend Task | Benötigt für Frontend Task |
|---------------------------|---------------------------|----------------------------|
| 001_initial_schema.sql    | W1-T2 (Backend Core)      | W1-T3 (Frontend Core)      |
| 002_rls_policies.sql      | W1-T5 (Tenant Context)    | W1-T4 (Authentication)     |
| 003_audit_triggers.sql    | W2-T1 (Rundung)           | -                          |
| 004_indexes.sql           | W2-T2 (Zeit API)          | W2-T4 (History View)       |

**Kritische Regel**:
- Migrations MÜSSEN vor Backend-Entwicklung ausgeführt sein
- Backend Models MÜSSEN mit DB-Schema synchron bleiben
- Änderungen an Schema erfordern Alembic Migration + Model Update

---

## CI/CD PIPELINE INTEGRATION

### Pipeline-Stages

```yaml
STAGE 1: Lint & Type Check (parallel)
├─ Backend: ruff, mypy, black --check
└─ Frontend: eslint, tsc --noEmit

STAGE 2: Unit Tests (parallel)
├─ Backend: pytest tests/unit/
└─ Frontend: vitest run

STAGE 3: Integration Tests (sequential)
└─ Backend: pytest tests/integration/

STAGE 4: Build (parallel)
├─ Backend: Docker build
└─ Frontend: npm run build

STAGE 5: Deploy (sequential)
├─ Deploy Backend (Railway)
└─ Deploy Frontend (Vercel)
```

**Deployment Dependencies**:
- Frontend KANN NICHT deployed werden OHNE Backend API erreichbar
- Backend KANN NICHT deployed werden OHNE PostgreSQL 16 Migrations

---

## GO/NO-GO DECISION POINTS

### Ende Woche 1: Foundation Check
**Kriterien**:
- [ ] PostgreSQL 16 läuft, RLS funktioniert
- [ ] Backend /health gibt 200
- [ ] Frontend lädt ohne Fehler
- [ ] Login/Logout funktioniert
- [ ] JWT wird gespeichert

**Action bei NO-GO**: Woche 1 verlängern, Phase 2 verschieben

---

### Ende Woche 2: Zeiterfassung Check
**Kriterien**:
- [ ] Clock-In/Out schreibt in DB
- [ ] Rundung funktioniert korrekt
- [ ] History zeigt Einträge
- [ ] Arbeitsdauer-Berechnung korrekt

**Action bei NO-GO**: Kolonnen/Aufträge in Phase 2 schieben

---

### Ende Woche 3: Features Complete
**Kriterien**:
- [ ] Kolonnen funktionieren
- [ ] Aufträge zuweisbar
- [ ] ClockIn mit Kolonnen/Aufträgen

**Action bei NO-GO**: Anträge optional machen

---

### Ende Woche 4: Launch Readiness
**Kriterien**:
- [ ] Alle P0 Tasks erledigt
- [ ] CSV-Export funktioniert
- [ ] Testing abgeschlossen (>90% Coverage)
- [ ] Deployment erfolgreich
- [ ] Lighthouse Score >90
- [ ] Keine kritischen Bugs

**Action bei NO-GO**: Soft-Launch nur für Test-User, Public Launch verschieben

---

## RESSOURCEN-ALLOKATION

### Single Developer (Ralle) - Wochenplan

**Woche 1**:
- Mo-Di: W1-T1, W1-T2, W1-T3 (Setup)
- Mi-Do: W1-T4 (Authentication)
- Fr: W1-T5 (Tenant Context) + Buffer

**Woche 2**:
- Mo: W2-T1 (Rundung + Tests)
- Di: W2-T2 (Zeit API)
- Mi: W2-T3 (ClockIn UI)
- Do: W2-T4 (History)
- Fr: W2-T5 (Arbeitsdauer) + Buffer

**Woche 3**:
- Mo: W3-T1 (Kolonnen API)
- Di: W3-T2 (Kolonnen UI)
- Mi: W3-T3 (Kolonnen in ClockIn)
- Do: W3-T4 (Aufträge)
- Fr: W3-T5 (Dashboard) + Buffer

**Woche 4**:
- Mo: W4-T1, W4-T2 (Anträge)
- Di: W4-T3 (Genehmigung)
- Mi: W4-T4, W4-T5 (CSV Export)
- Do: W4-T6 (Testing)
- Fr: W4-T7 (Deployment) + Dokumentation

**Puffer-Zeit**: Freitag Nachmittag jede Woche für Bugfixes/Dokumentation

---

## KOMMUNIKATIONS-PROTOKOLL (für Multi-Agent Szenarien)

Falls in Zukunft mehrere Entwickler:

1. **Tägliches Sync**: 9:00 Uhr - Status, Blocker, Heutige Ziele
2. **Code Reviews**: Alle PRs innerhalb 4h reviewt
3. **API Changes**: MUSS in #api-changes Channel kommuniziert werden
4. **Schema Changes**: MUSS mit DB-Team abgestimmt werden
5. **Deployment**: Nur nach erfolgreichem Staging-Test

**Kritische Kommunikationspunkte**:
- Backend-Entwickler informiert Frontend SOFORT über API-Änderungen
- Frontend-Entwickler testet neue APIs VOR UI-Implementierung
- DB-Änderungen werden 24h VOR Ausführung angekündigt
