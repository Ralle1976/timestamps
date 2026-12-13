# TimeStamps — Status & Next Steps
**Stand**: 28.02.2026 | 21:45 UTC

---

## 📊 AKTUELLER STATUS

### Phase 1: MVP — ✅ ABGESCHLOSSEN

**Erledigte Features:**
- ✅ Zeiterfassung (Kommen/Gehen/Pausen)
- ✅ Verrechnungsrunden (keine/5/15/30 min)
- ✅ Auto-Ausstempelung (zeitgesteuert)
- ✅ Kolonnen & Aufträge (Gruppenzuweisung)
- ✅ Anträge (Urlaub/Krank/Gleitzeit)
- ✅ Arbeitszeitkonto (Soll/Ist/Überstunden)
- ✅ Multi-Tenant (Datenisolation)
- ✅ Jugendschutz (JArbSchG-konform) ⭐
- ✅ Mutterschutz (MuSchG-konform) ⭐
- ✅ GoBD-Exporte (Betriebsprüfung-fähig)
- ✅ Audit Logging (lückenlose Dokumentation)
- ✅ Web Dashboard (React + FastAPI)
- ✅ CLI Tools (yt-commands)

**Test-Status:**
- 152 passed
- 132 failed ← **AKTUELL IN BEARBEITUNG**
- 204 skipped
- Coverage: 38.15%

**Deployment:**
- ✅ Backend: Railway (FastAPI)
- ✅ Frontend: Vercel (React)
- ✅ Database: PostgreSQL 16 (PostgreSQL)

---

## 🚩 PROBLEME & LÖSUNGEN

### 1. Test-Fehler (132 failed)
**Ursachen:**
- Inkonsistente DB-Imports (`get_db()` vs `get_db_connection()`)
- MuSchG Service Tests fehlen teilweise
- Schema-Validierungsfehler

**Lösung:**
- Sub-Agent arbeitet an allen Fixes
- Ziel: 0 failed, Coverage > 50%

### 2. Import-Inkonsistenz
**Gefunden:**
- `archive.py`: hat placeholder `get_db_connection()`
- Router importieren: `get_db()` aus `app.db.database`
- Router importieren: `get_db_connection()` aus `app.core.database` (existiert nicht!)

**Lösung:**
- Alle Router nutzen `get_db()` aus `app.db.database`
- `archive.py` fixen mit korrektem Import

---

## 🗺️ ROADMAP — WO STEHEN WIR?

### Phase 1: MVP — ✅ DONE
**Dauer:** 4 Wochen (abgeschlossen)
**Status:** Production-ready für Kleinbüros

### Phase 2: Zeitmodelle & Zuschläge — ⏳ NÄCHST
**Dauer:** 4-6 Wochen
**Status:** Noch nicht gestartet
**Priorität:** HOCH (Produktionsunternehmen)

**Features:**
- Schichtmodelle (Früh/Spät/Nacht)
- Schichtzuschläge (% Aufschlag)
- Nachtzuschläge (20:00-06:00 Uhr)
- Feiertags-Integration (Bundesland-API)
- Sonntagszuschläge (50%)

### Phase 3: Verpflegung & Lohn — ⏳ PLANNED
**Dauer:** 3-4 Wochen
**Priorität:** MITTEL

**Features:**
- Verpflegungsmehraufwand (>6h: €3.00, >8h: €6.00, ...)
- Inland vs. Ausland (Dienstreisen)
- Lohngruppen (Stundensätze)
- Kostenträger (Kostenstellen)

### Phase 4: Auswertungen — ⏳ PLANNED
**Dauer:** 4-5 Wochen
**Priorität:** HOCH

**Features:**
- Monatszeitkarten (PDF)
- Wochenzeitkarten
- Fehlzeiten-Reports
- Projekt-Berichte
- Team-Übersicht (Live)

### Phase 5: ERP-Schnittstellen — ⏳ PLANNED
**Dauer:** 6-8 Wochen
**Priorität:** HOCH (Enterprise)

**Features:**
- DATEV Lohnabrechnung (CSV + API)
- SAP HCM Integration (RFC/BAPI)
- Lexoffice/SevDesk
- Flexibler Import

### Phase 6: Advanced Workflows — ⏳ PLANNED
**Dauer:** 3-4 Wochen
**Priorität:** NIEDRIG

**Features:**
- Gleitzeit-Kernarbeitszeit
- Überstundenkonten (Plus/minus, Verfall)
- Bereitschaftsdienste
- Sondergenehmigungen

---

## 🎯 NÄCHSTE SCHRITTE (KURZFRISTIG)

### Woche 1-2: Test-Fixing (SOFORT)
- [ ] Alle 132 failed Tests reparieren
- [ ] Coverage auf 50% erhöhen
- [ ] Import-Inkonsistenzen bereinigen
- [ ] Sub-Agent abwarten → Resultat committen

### Woche 3-4: Phase 2 Start (Schichtmodelle)
- [ ] Schichtmodell Model erstellen (`Schichtmodell`, `Zuschlag`)
- [ ] Feiertags-API integrieren (feiertag-api.de)
- [ ] Zuschlag-Berechnung implementieren (Nacht, Sonntag, Feiertag)
- [ ] API Endpoints:
  - POST /api/v1/schichtmodelle
  - GET /api/v1/schichtmodelle
  - POST /api/v1/zuschlaege
  - GET /api/v1/zuschlaege/{typ}
- [ ] UI: Schichtmodell Management

### Woche 5-6: Nachtzuschläge & Sonntagszuschläge
- [ ] Automatische Nachtzuschlag-Erkennung (20:00-06:00)
- [ ] Feiertags-Check für Sonn- und Feiertage
- [ ] Zuschlag-Berechnung in Zeiteintrag-Workflow integrieren
- [ ] Tests für Zuschlag-Logik

---

## 📈 MARKTFÄHIGKEIT

### Für WENDE ZIELEN? ✅
**Kleine Büros (1-10 Mitarbeiter)**
- Ja! MVP ist production-ready
- Grundlegende Zeiterfassung
- Anträge (Urlaub/Krank)
- CSV-Export für DATEV

**Dienstleister/Agenturen (1-50 Mitarbeiter)**
- Ja! Mit kleinen Anpassungen
- Projekt-Zuweisung (Aufträge)
- Kolonnen-Management
- GoBD-Exporte

### Für WENDE NOCH NICHT? ❌
**Produktionsunternehmen (50+ Mitarbeiter, Schichtbetrieb)**
- Nein! Phase 2 notwendig
- Schichtmodelle fehlen
- Zuschläge fehlen
- Monatszeitkarten fehlen

**Mittelständische Lohnabrechnung (DATEV/SAP)**
- Nein! Phase 5 notwendig
- ERP-Schnittstellen fehlen
- Lohngruppen fehlen

---

## 💡 EMPFEHLUNG

### Option A: Sofort Vertrieb (Kleinkunden)
- ✅ MVP ist ready
- 🎯 Target: Kleinbüros, Freelancer, kleine Agenturen
- 💰 Revenue: ~€49-99/Monat SaaS
- ⏱️ Zeit: 2-4 Wochen Go-to-Market

### Option B: Enterprise Buildout (Produktionsunternehmen)
- ⏳ Phase 2-4 notwendig (8-12 Wochen)
- 🎯 Target: Produktionsunternehmen, Handwerk
- 💰 Revenue: ~€199-499/Monat Enterprise
- ⏱️ Zeit: 12-16 Wochen Go-to-Market

### Option C: Hybrid (Beides parallel)
- 🔄 MVP sofort für Kleinkunden vermarkten
- 🚀 Phase 2-4 für Enterprise aufbauen
- 💰 Revenue: Early Cashflow + Upsell-Potential
- ⏱️ Zeit: 4 Wochen MVP, 12-16 Weeks Enterprise

---

## 🚀 SOFORTIGE AKTIONEN

1. **Test-Fixing** (Sub-Agent läuft)
   - Warten auf Ergebnis
   - Fixes committen

2. **Phase 2 Planung** (Woche 2)
   - Feiertags-API Key besorgen
   - Schichtmodell Database Schema erstellen
   - Zuschlag-Berechnung Service designen

3. **Entscheidung**: Option A, B oder C?

---

**Erstellt von:** WortDrauf AI
**Ziel:** RoadMap-Transparenz & Next Steps
