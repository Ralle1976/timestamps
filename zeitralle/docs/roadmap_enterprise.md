# RoadMap — Enterprise Features

## PHASE 2: ZEITMODELLE & ZUSCHLÄGE (4-6 Wochen)

### Wichtigste Features
- **Schichtmodelle**: Frühschicht (06:00-14:00), Spätschicht (14:00-22:00), Nachtschicht (22:00-06:00)
- **Schichtzuschläge**: Konfigurierbare % Aufschläge pro Schichtart
- **Nachtzuschläge**: Automatische Erkennung von 20:00-06:00 Uhr
- **Feiertags-Integration**: API für DE Feiertage (pro Bundesland)
- **Sonntagszuschläge**: 50% Zuschlag an Sonn- und Feiertagen

### Models
```python
class Schichtmodell(Base):
    typ: str  # frueh, spaet, nacht
    start: time
    ende: time
    zuschlag_prozent: Decimal
    tenant_id: UUID

class Zuschlag(Base):
    typ: str  # nacht, sonntag, feiertag
    prozent: Decimal
    gueltig_ab: time
    gueltig_bis: time
    tenant_id: UUID
```

### API Endpoints
- POST /api/v1/schichtmodelle
- GET /api/v1/schichtmodelle
- POST /api/v1/zuschlaege
- GET /api/v1/zuschlaege/{typ}

---

## PHASE 3: VERPFLEGUNG & LOHN (3-4 Wochen)

### Features
- **Verpflegungsmehraufwand**: Automatische Berechnung nach Arbeitsstunden
  - >6h: €3.00
  - >8h: €6.00
  - >10h: €9.00
  - >11h: €12.00
- **Inland vs. Ausland**: Unterschiedliche Pauschalen für Dienstreisen
- **Lohngruppen**: Stundensätze pro Mitarbeiter
- **Kostenträger**: Kostenstellen für interne Verrechnung

### Models
```python
class Verpflegung(Base):
    zeiteintrag_id: UUID
    stunden: Decimal
    pauschal: Decimal  # 3.00, 6.00, 9.00, 12.00
    typ: str  # inland, ausland
    tenant_id: UUID

class Lohngruppe(Base):
    name: str
    stundensatz: Decimal
    tenant_id: UUID

class Kostentraeger(Base):
    name: str
    nummer: str
    tenant_id: UUID
```

### API Endpoints
- GET /api/v1/verpflegung/{zeitraum}
- POST /api/v1/lohngruppen
- POST /api/v1/kostentraeger

---

## PHASE 4: AUSWERTUNGEN (4-5 Wochen)

### Features
- **Monatszeitkarten**: Stempelübersicht pro Mitarbeiter/Monat (PDF)
- **Wochenzeitkarten**: 40h-Übersicht mit Überstunden
- **Fehlzeiten-Reports**: Krankheit, Urlaub, Unentschuldigt
- **Projekt-Berichte**: Stunden pro Projekt/Kostenstelle
- **Team-Übersicht**: Live-Anzeige wer da ist

### API Endpoints
- GET /api/v1/auswertungen/monatszeitkarte/{jahr}/{monat}
- GET /api/v1/auswertungen/wochenzeitkarte/{jahr}/{woche}
- GET /api/v1/auswertungen/fehlzeiten/{von}/{bis}
- GET /api/v1/auswertungen/projekte/{von}/{bis}
- GET /api/v1/auswertungen/team/live

### Export Formate
- PDF (Monatszeitkarte, Wochenzeitkarte)
- CSV (Fehlzeiten, Projektstunden)
- Excel (Team-Übersicht)

---

## PHASE 5: ERP-SCHNITTSTELLEN (6-8 Wochen)

### Features
- **DATEV Lohnabrechnung**:
  - CSV-Export im DATEV-Format (lohnabrechnung_kontenbeschriftung.csv)
  - Online-Integration über DATEV Unternehmen online API
- **SAP HCM Integration**:
  - RFC/BAPI Anbindung
  - Mitarbeiter-Stammdaten-Sync
  - Zeiterfassung-Export nach SAP
- **Lexoffice/SevDesk**:
  - Rechnungsstellung basierend auf Projektstunden
  - Buchhaltungs-Sync
- **Flexibler Import**:
  - CSV-Import für Aufträge
  - CSV-Import für Mitarbeiter
  - JSON-Import für Kostenträger

### API Endpoints
- POST /api/v1/integrations/datev/export
- POST /api/v1/integrations/sap/sync
- POST /api/v1/integrations/lexoffice/invoice
- POST /api/v1/integrations/import/csv

### Models
```python
class Integration(Base):
    typ: str  # datev, sap, lexoffice
    status: str  # aktiv, inaktiv
    konfiguration: JSONB  # API-Keys, URLs, etc.
    tenant_id: UUID

class SyncJob(Base):
    integration_id: UUID
    typ: str  # export, import
    status: str  # pending, processing, completed, failed
    started_at: datetime
    completed_at: datetime
    details: JSONB
```

---

## PHASE 6: ADVANCED WORKFLOWS (3-4 Wochen)

### Features
- **Gleitzeit-Kernarbeitszeit**: Konfigurierbare Kernzeit (z.B. 09:00-16:00)
- **Überstundenkonten**: Plus/minus mit Verfallfristen
- **Bereitschaftsdienste**: Rufbereitschaft mit Sonderregeln
- **Sondergenehmigungen**: Workflow für Ausnahmen (z.B. über 10h/Tag)

### Models
```python
class Gleitzeit(Base):
    tenant_id: UUID
    kernarbeitszeit_start: time
    kernarbeitszeit_ende: time
    min_stunden: Decimal
    max_stunden: Decimal

class Ueberstundenkonto(Base):
    tenant_id: UUID
    plus_stunden: Decimal
    minus_stunden: Decimal
    verfall_frist_monate: int

class Bereitschaftsdienst(Base):
    tenant_id: UUID
    typ: str  # ruf, vorort
    pauschal_stunden: Decimal
    zuschlag_prozent: Decimal
```

---

## GESAMT-ZEITRAHMEN

| Phase | Dauer | Features |
|-------|-------|----------|
| Phase 2 | 4-6 Wochen | Schichtmodelle, Zuschläge |
| Phase 3 | 3-4 Wochen | Verpflegung, Lohngruppen |
| Phase 4 | 4-5 Wochen | Auswertungen (PDF/CSV) |
| Phase 5 | 6-8 Wochen | ERP-Schnittstellen |
| Phase 6 | 3-4 Wochen | Advanced Workflows |
| **TOTAL** | **20-27 Wochen** | **Enterprise-ready** |

---

## PRIORITÄTEN (Nach Marktanforderungen)

### 🔴 HOCH (Produktionsunternehmen)
1. Schichtmodelle & Zuschläge (Phase 2)
2. Nachtzuschläge & Feiertage (Phase 2)
3. Monatszeitkarten (Phase 4)
4. DATEV-Integration (Phase 5)

### 🟠 MITTEL (Dienstleister/Agenturen)
1. Projekt-Berichte (Phase 4)
2. Lohngruppen (Phase 3)
3. Kostenträger (Phase 3)
4. CSV-Import für Projekte (Phase 5)

### 🟡 NIEDRIG (Kleine Büros)
1. Gleitzeit (Phase 6)
2. Überstundenkonten (Phase 6)
3. Fehlzeiten-Reports (Phase 4)
4. Flexibler Import (Phase 5)

---

## TECHNOLOGIE-ENTSCHEIDUNGEN

### PDF-Generierung
- **WeasyPrint** oder **ReportLab** für Monatszeitkarten
- Templates für professionelles Layout

### Feiertags-API
- **feiertag-api.de** (kostenlos bis 1000 Requests/Monat)
- Lokaler Cache für Bundesland-spezifische Feiertage

### DATEV Integration
- **DATEV Unternehmen online API** (OAuth2)
- **KONNECT** Schnittstelle für KMU
- Fallback: CSV-Export im DATEV-Format

### SAP Integration
- **pyrfc** (SAP RFC Python Wrapper)
- Nur für Enterprise-Kunden (kostenpflichtige SAP-Lizenz)

---

## NÄCHSTE SCHRITTE

### Sofort (Woche 1-2)
1. Feiertags-API integrieren
2. Schichtmodell Model erstellen
3. Zuschlag-Berechnung implementieren
4. API Endpoints für Schichten/Zuschläge

### Kurzfristig (Woche 3-6)
1. Monatszeitkarte PDF-Export
2. Lohngruppen & Kostenträger
3. Verpflegungsmehraufwand
4. Projekt-Berichte

### Mittelfristig (Monat 2-4)
1. DATEV CSV-Export
2. SAP RFC Integration (Pilot-Kunde)
3. Lexoffice Integration
4. Fehlzeiten-Reports

### Langfristig (Monat 5+)
1. Gleitzeit & Überstundenkonten
2. Bereitschaftsdienste
3. Workflow-Engine für Sondergenehmigungen
4. Multi-ERP-Support (SAP, Oracle, Workday)

---

**Stand**: 28.02.2026
**Autor**: WortDrauf AI
**Projekt**: Zeiterfassung — Enterprise RoadMap
