# TimeStamps - Phase 1 Task-Breakdown (Wochen 1-4)

**Ziel**: MVP mit Zeiterfassung, Kolonnen, Anträge, CSV-Export
**Zeitrahmen**: 4 Wochen
**Entwickler**: 1 Full-Stack Developer (Ralle)

---

## WOCHE 1: FOUNDATION & INFRASTRUCTURE

### W1-T1: PostgreSQL 16 Projekt Setup (P0 - BLOCKER)
**Zeitschätzung**: 4 Stunden
**Dependencies**: Keine
**Beschreibung**:
- PostgreSQL 16 Projekt erstellen (Frankfurt/EU Region)
- Environment Variables in .env eintragen
- Migrations ausführen (initial_schema.sql, rls_policies.sql)
- Test-User anlegen (admin@zeitralle.local)
- RLS Policies validieren

**Acceptance Criteria**:
- [ ] PostgreSQL 16 Projekt läuft
- [ ] Alle Tabellen erstellt
- [ ] RLS aktiviert und getestet
- [ ] Test-User kann sich anmelden
- [ ] DATABASE_URL & Keys in .env

**Commands**:
```bash
# PostgreSQL 16 CLI installieren
npm install -g PostgreSQL 16

# PostgreSQL 16 Login
PostgreSQL 16 login

# Migrations ausführen
cd zeitralle/PostgreSQL 16
PostgreSQL 16 db push

# Test
PostgreSQL 16 db test
```

---

### W1-T2: Backend Core Setup (P0 - BLOCKER)
**Zeitschätzung**: 6 Stunden
**Dependencies**: W1-T1
**Beschreibung**:
- Virtual Environment erstellen
- Dependencies installieren (requirements.txt)
- FastAPI App starten (main.py)
- Database Connection testen
- JWT Authentication implementieren
- Health/Ready Endpoints testen

**Acceptance Criteria**:
- [ ] Backend startet ohne Fehler
- [ ] /health gibt 200 zurück
- [ ] /api/v1/docs zeigt OpenAPI UI
- [ ] DB Connection funktioniert
- [ ] JWT-Token generierbar

**Commands**:
```bash
cd zeitralle/backend
python -m venv venv
source venv/bin/activate  # Linux/Mac
# oder: venv\Scripts\activate  # Windows
pip install -r requirements.txt
uvicorn app.main:app --reload
```

---

### W1-T3: Frontend Core Setup (P0 - BLOCKER)
**Zeitschätzung**: 6 Stunden
**Dependencies**: Keine
**Beschreibung**:
- npm install für Frontend
- Vite Dev Server starten
- PostgreSQL 16 Client konfigurieren
- React Router Setup
- Tailwind CSS validieren
- PWA Manifest testen

**Acceptance Criteria**:
- [ ] Frontend startet auf localhost:5173
- [ ] Tailwind CSS funktioniert
- [ ] PostgreSQL 16 Client verbindet
- [ ] PWA Manifest korrekt
- [ ] Hot Reload funktioniert

**Commands**:
```bash
cd zeitralle/frontend
npm install
npm run dev
```

---

### W1-T4: Authentication Flow (P0 - BLOCKER)
**Zeitschätzung**: 8 Stunden
**Dependencies**: W1-T2, W1-T3
**Beschreibung**:
- LoginForm.tsx implementieren
- RegisterForm.tsx implementieren
- useAuth Hook für Self-Hosted JWT Auth
- JWT Storage (localStorage)
- Protected Routes
- Logout Funktionalität

**Acceptance Criteria**:
- [ ] User kann sich registrieren
- [ ] User kann sich einloggen
- [ ] JWT wird gespeichert
- [ ] Protected Routes funktionieren
- [ ] Logout löscht Token

**Files**:
- `frontend/src/components/auth/LoginForm.tsx`
- `frontend/src/components/auth/RegisterForm.tsx`
- `frontend/src/components/auth/ProtectedRoute.tsx`
- `frontend/src/hooks/useAuth.ts`
- `frontend/src/services/auth.service.ts`

---

### W1-T5: Tenant Context & RLS Testing (P1 - HIGH)
**Zeitschätzung**: 4 Stunden
**Dependencies**: W1-T4
**Beschreibung**:
- Tenant-ID aus JWT extrahieren
- Middleware für Tenant Context
- RLS Policies per API testen
- Multi-Tenant Isolation validieren

**Acceptance Criteria**:
- [ ] Tenant-ID in JWT Claims
- [ ] API filtert nach tenant_id
- [ ] User A sieht keine Daten von Tenant B
- [ ] Audit Log schreibt tenant_id

---

## WOCHE 2: ZEITERFASSUNG CORE

### W2-T1: Rundungslogik Backend (P0 - BLOCKER)
**Zeitschätzung**: 6 Stunden
**Dependencies**: W1-T2
**Beschreibung**:
- rundung.py implementieren (bereits vorhanden)
- Unit Tests für alle Rundungstypen
- Edge Cases testen (Mitternacht, DST)
- Audit Logging für Rundungen

**Acceptance Criteria**:
- [ ] 5_min, 15_min, 30_min Rundung korrekt
- [ ] Tests für 20+ Szenarien
- [ ] Rundung wird geloggt
- [ ] Performance < 1ms pro Rundung

**Tests**:
```python
# Test Cases
assert runde_zeit("07:02:29", "5_min") == "07:00"
assert runde_zeit("07:02:31", "5_min") == "07:05"
assert runde_zeit("07:07:00", "5_min") == "07:05"
assert runde_zeit("07:08:00", "5_min") == "07:10"
```

---

### W2-T2: Zeiterfassung API Endpoints (P0 - BLOCKER)
**Zeitschätzung**: 8 Stunden
**Dependencies**: W2-T1
**Beschreibung**:
- POST /api/v1/zeiterfassung/clockin
- GET /api/v1/zeiterfassung/heute
- GET /api/v1/zeiterfassung/historie
- PUT /api/v1/zeiterfassung/{id} (Edit)
- DELETE /api/v1/zeiterfassung/{id}

**Acceptance Criteria**:
- [ ] Clock-In schreibt in zeiteintrag
- [ ] Rundung wird automatisch angewendet
- [ ] Audit Log bei jeder Aktion
- [ ] Rate Limiting aktiv (100 req/min)
- [ ] OpenAPI Docs komplett

**File**: `backend/app/api/v1/endpoints/zeiterfassung.py`

---

### W2-T3: ClockIn Button Frontend (P0 - BLOCKER)
**Zeitschätzung**: 6 Stunden
**Dependencies**: W2-T2
**Beschreibung**:
- ClockInButton.tsx mit 4 Buttons (Kommen, Pause Start, Pause Ende, Gehen)
- Live-Uhrzeit-Anzeige
- Aktuellen Status anzeigen ("Du bist seit 08:00 gestempelt")
- Success/Error Toast Notifications
- Offline-Queue Unterstützung

**Acceptance Criteria**:
- [ ] Buttons sind funktional
- [ ] Rundung wird angezeigt
- [ ] Letzte Aktion wird angezeigt
- [ ] Offline: Aktion in Queue
- [ ] Toast bei Success/Error

**File**: `frontend/src/components/zeiterfassung/ClockInButton.tsx`

---

### W2-T4: Zeiterfassung History View (P1 - HIGH)
**Zeitschätzung**: 6 Stunden
**Dependencies**: W2-T3
**Beschreibung**:
- ZeitListe.tsx mit Tabelle (Datum, Typ, Zeit, Auftrag)
- Filter nach Datum (heute, diese Woche, dieser Monat)
- Bearbeiten-Button (nur letzte 7 Tage)
- Löschen-Button (nur Admin)
- Pagination (20 Einträge pro Seite)

**Acceptance Criteria**:
- [ ] Historie wird angezeigt
- [ ] Filter funktioniert
- [ ] Edit nur für erlaubte Tage
- [ ] Pagination korrekt
- [ ] Loading Spinner

**File**: `frontend/src/components/zeiterfassung/ZeitListe.tsx`

---

### W2-T5: Arbeitsdauer-Berechnung (P1 - HIGH)
**Zeitschätzung**: 4 Stunden
**Dependencies**: W2-T2
**Beschreibung**:
- Berechne tägliche Arbeitsdauer (brutto/netto)
- Pausen automatisch erkennen
- Überstunden-Kalkulation
- Wochen-/Monats-Summen

**Acceptance Criteria**:
- [ ] Tägliche Dauer korrekt
- [ ] Pausen werden abgezogen
- [ ] Überstunden werden berechnet
- [ ] Summen stimmen mit Einzelzeiten

**File**: `backend/app/services/zeit_service.py`

---

## WOCHE 3: KOLONNEN & AUFTRÄGE

### W3-T1: Kolonnen API Endpoints (P0 - BLOCKER)
**Zeitschätzung**: 5 Stunden
**Dependencies**: W1-T2
**Beschreibung**:
- POST /api/v1/kolonnen (Kolonne erstellen)
- GET /api/v1/kolonnen (alle Kolonnen)
- PUT /api/v1/kolonnen/{id}
- POST /api/v1/kolonnen/import-csv (CSV-Import)
- GET /api/v1/kolonnen/{id}/mitarbeiter

**Acceptance Criteria**:
- [ ] CRUD funktioniert
- [ ] CSV-Import parst korrekt
- [ ] Kolonnenführer-Zuweisung
- [ ] Nur Admin kann erstellen/löschen

**File**: `backend/app/api/v1/endpoints/kolonnen.py`

---

### W3-T2: Kolonnen Management UI (P1 - HIGH)
**Zeitschätzung**: 6 Stunden
**Dependencies**: W3-T1
**Beschreibung**:
- KolonneManagement.tsx (Admin-Only)
- Kolonne erstellen/bearbeiten
- Mitarbeiter zuweisen
- CSV-Import Dialog
- Kolonnenführer-Dropdown

**Acceptance Criteria**:
- [ ] Admin kann Kolonnen verwalten
- [ ] CSV-Upload funktioniert
- [ ] Mitarbeiter werden zugeordnet
- [ ] Validierung für Duplikate

**File**: `frontend/src/components/kolonnen/KolonneManagement.tsx`

---

### W3-T3: Kolonnen-Selector in ClockIn (P0 - BLOCKER)
**Zeitschätzung**: 4 Stunden
**Dependencies**: W3-T2, W2-T3
**Beschreibung**:
- ClockInButton erweitern um Kolonnen-Dropdown
- Standard-Kolonne des Users anzeigen
- Kolonne beim Stempeln mitschicken
- Validierung: User muss in Kolonne sein

**Acceptance Criteria**:
- [ ] Dropdown zeigt nur User-Kolonnen
- [ ] Standard-Kolonne vorausgewählt
- [ ] Kolonnen-ID wird in zeiteintrag geschrieben
- [ ] Fehler wenn keine Kolonne gewählt

---

### W3-T4: Aufträge API & UI (P1 - HIGH)
**Zeitschätzung**: 8 Stunden
**Dependencies**: W3-T1
**Beschreibung**:
- POST /api/v1/auftraege (Auftrag erstellen)
- GET /api/v1/auftraege (alle aktiven)
- Auftrags-Dropdown in ClockIn
- Auftrag-Filter in Zeitliste

**Acceptance Criteria**:
- [ ] Admin kann Aufträge erstellen
- [ ] Aufträge in ClockIn wählbar
- [ ] Zeitliste zeigt Auftrags-Namen
- [ ] Filter nach Auftrag

**Files**:
- `backend/app/api/v1/endpoints/auftraege.py` (bereits existiert)
- `frontend/src/components/auftraege/AuftragSelector.tsx`

---

### W3-T5: Dashboard mit aktuellen Zeiten (P2 - MEDIUM)
**Zeitschätzung**: 6 Stunden
**Dependencies**: W2-T4
**Beschreibung**:
- Dashboard.tsx mit Statistiken
- Aktuelle laufende Zeit
- Wochenstunden (Soll/Ist)
- Offene Anträge
- Letzte 5 Stempel

**Acceptance Criteria**:
- [ ] Dashboard zeigt Übersicht
- [ ] Live-Update der Zeit
- [ ] Statistiken korrekt
- [ ] Responsive Design

**File**: `frontend/src/components/dashboard/Dashboard.tsx`

---

## WOCHE 4: ANTRÄGE & CSV-EXPORT

### W4-T1: Anträge API Endpoints (P0 - BLOCKER)
**Zeitschätzung**: 6 Stunden
**Dependencies**: W1-T2
**Beschreibung**:
- POST /api/v1/antraege (Antrag stellen)
- GET /api/v1/antraege/meine
- GET /api/v1/antraege/offen (Admin)
- PUT /api/v1/antraege/{id}/genehmigen
- PUT /api/v1/antraege/{id}/ablehnen

**Acceptance Criteria**:
- [ ] User kann Urlaub/Krank beantragen
- [ ] Admin sieht alle offenen Anträge
- [ ] Genehmigung schreibt Audit Log
- [ ] E-Mail bei Statusänderung (optional)

**File**: `backend/app/api/v1/endpoints/antraege.py`

---

### W4-T2: Antrags-Formular UI (P1 - HIGH)
**Zeitschätzung**: 6 Stunden
**Dependencies**: W4-T1
**Beschreibung**:
- AntragForm.tsx mit Formular
- Typ: Urlaub, Krank, Gleitzeit
- Von/Bis Datum-Picker
- Grund (Textarea)
- Validierung (nicht in Vergangenheit)

**Acceptance Criteria**:
- [ ] Formular ist validiert
- [ ] Datum-Picker funktioniert
- [ ] Submit schickt an API
- [ ] Success-Toast nach Submit

**File**: `frontend/src/components/antraege/AntragForm.tsx`

---

### W4-T3: Antrags-Genehmigung UI (P1 - HIGH)
**Zeitschätzung**: 5 Stunden
**Dependencies**: W4-T2
**Beschreibung**:
- AntragListe.tsx (Admin-View)
- Tabelle mit allen offenen Anträgen
- Genehmigen/Ablehnen Buttons
- Ablehnungsgrund-Dialog
- Filter nach Status

**Acceptance Criteria**:
- [ ] Admin sieht alle Anträge
- [ ] Genehmigen/Ablehnen funktioniert
- [ ] Ablehnungsgrund erforderlich
- [ ] Statusänderung sofort sichtbar

**File**: `frontend/src/components/antraege/AntragGenehmigung.tsx`

---

### W4-T4: CSV-Export Backend (P0 - BLOCKER)
**Zeitschätzung**: 6 Stunden
**Dependencies**: W2-T2
**Beschreibung**:
- GET /api/v1/export/csv?from=...&to=...
- Format: Name, Datum, Kommen, Pause, Gehen, Dauer, Auftrag
- Gruppierung pro Mitarbeiter
- Rundungseinstellung berücksichtigen
- Komplett mit allen Feldern für Lohnsoftware

**Acceptance Criteria**:
- [ ] CSV wird korrekt generiert
- [ ] Alle Felder enthalten
- [ ] Rundungen korrekt
- [ ] Kompatibel mit DATEV/Lexoffice

**File**: `backend/app/api/v1/endpoints/export.py`

---

### W4-T5: CSV-Export Frontend (P1 - HIGH)
**Zeitschätzung**: 4 Stunden
**Dependencies**: W4-T4
**Beschreibung**:
- CSVExport.tsx Component
- Datumsbereich-Picker
- Filter nach Mitarbeiter/Kolonne
- Download-Button
- Preview der ersten 10 Zeilen

**Acceptance Criteria**:
- [ ] Export-Dialog funktioniert
- [ ] CSV wird heruntergeladen
- [ ] Preview zeigt Daten
- [ ] Filename: zeitralle_export_2025-01-16.csv

**File**: `frontend/src/components/export/CSVExport.tsx`

---

### W4-T6: Testing & Bug Fixing (P0 - BLOCKER)
**Zeitschätzung**: 8 Stunden
**Dependencies**: Alle vorherigen Tasks
**Beschreibung**:
- Vollständige Funktionstest aller Features
- Cross-Browser Testing (Chrome, Firefox, Safari)
- Mobile Testing (iOS/Android PWA)
- Bug-Fixing basierend auf Tests
- Performance-Optimierung

**Acceptance Criteria**:
- [ ] Alle Features funktionieren
- [ ] Keine kritischen Bugs
- [ ] PWA installierbar auf Mobile
- [ ] Performance < 2s Ladezeit
- [ ] Lighthouse Score > 90

---

### W4-T7: Deployment Vorbereitung (P0 - BLOCKER)
**Zeitschätzung**: 4 Stunden
**Dependencies**: W4-T6
**Beschreibung**:
- Vercel Projekt erstellen (Frontend)
- Railway Projekt erstellen (Backend)
- Environment Variables setzen
- CI/CD Pipeline testen
- Production Build validieren

**Acceptance Criteria**:
- [ ] Frontend auf Vercel deployt
- [ ] Backend auf Railway deployt
- [ ] Env Vars korrekt
- [ ] HTTPS funktioniert
- [ ] API erreichbar

---

## GESAMT-ZEITSCHÄTZUNG PHASE 1

| Woche | Stunden | Tasks | Kritischer Pfad |
|-------|---------|-------|-----------------|
| W1    | 28h     | 5     | W1-T1 → W1-T2 → W1-T3 → W1-T4 |
| W2    | 30h     | 5     | W2-T1 → W2-T2 → W2-T3 |
| W3    | 29h     | 5     | W3-T1 → W3-T2 → W3-T3 |
| W4    | 33h     | 7     | W4-T1 → W4-T4 → W4-T6 → W4-T7 |
| **TOTAL** | **120h** | **22** | **3 Wochen Critical Path** |

**Puffer**: 40 Stunden (33% Reserve für unvorhergesehene Probleme)

---

## PRIORITÄTEN-MATRIX

### P0 - BLOCKER (MUSS für MVP)
- W1-T1: PostgreSQL 16 Setup
- W1-T2: Backend Core
- W1-T3: Frontend Core
- W1-T4: Authentication
- W2-T1: Rundungslogik
- W2-T2: Zeiterfassung API
- W2-T3: ClockIn Button
- W3-T1: Kolonnen API
- W3-T3: Kolonnen in ClockIn
- W4-T1: Anträge API
- W4-T4: CSV-Export Backend
- W4-T6: Testing
- W4-T7: Deployment

### P1 - HIGH (Wichtig für Nutzerfreundlichkeit)
- W1-T5: Tenant Context
- W2-T4: History View
- W2-T5: Arbeitsdauer
- W3-T2: Kolonnen UI
- W3-T4: Aufträge
- W4-T2: Antrags-Formular
- W4-T3: Antrags-Genehmigung
- W4-T5: CSV-Export UI

### P2 - MEDIUM (Nice-to-Have in Phase 1)
- W3-T5: Dashboard

---

## NÄCHSTE SCHRITTE

1. **SOFORT**: PostgreSQL 16 Projekt erstellen (W1-T1)
2. **TAG 1**: Backend & Frontend Setup parallel (W1-T2, W1-T3)
3. **TAG 2-3**: Authentication implementieren (W1-T4)
4. **WOCHE 2**: Fokus auf Zeiterfassung Core
5. **WOCHE 3**: Kolonnen & Aufträge
6. **WOCHE 4**: Anträge, Export, Testing, Deploy

**WICHTIG**: Täglich committen, Branches für Features, PRs selbst reviewen!
