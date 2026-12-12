# VERFAHRENSDOKUMENTATION TIMESTAMPS

**Zeiterfassungssystem gemäß GoBD & DSGVO**

---

## Dokumenteninformationen

| **Attribut** | **Wert** |
|--------------|----------|
| **Dokumenttitel** | Verfahrensdokumentation TimeStamps Zeiterfassungssystem |
| **Version** | 1.0 |
| **Status** | DRAFT |
| **Datum** | 2025-11-19 |
| **Erstellt von** | TimeStamps Compliance Team |
| **Genehmigt von** | [Noch ausstehend - Geschäftsführung] |
| **Nächste Revision** | 2026-11-19 (jährlich) |
| **Gültigkeit** | Ab Freigabe durch Geschäftsführung |
| **Vertraulichkeit** | INTERN - Nur für autorisierte Personen |

---

## Änderungshistorie

| **Version** | **Datum** | **Autor** | **Änderung** |
|-------------|-----------|-----------|--------------|
| 1.0 | 2025-11-19 | Compliance Team | Erstfassung |

---

## Inhaltsverzeichnis

1. [Organisatorische Beschreibung](#1-organisatorische-beschreibung)
2. [Prozessbeschreibung](#2-prozessbeschreibung)
3. [Technische Dokumentation](#3-technische-dokumentation)
4. [Datenschutz & Compliance](#4-datenschutz--compliance)
5. [Backup & Archivierung](#5-backup--archivierung)
6. [Audit-Trail & Protokollierung](#6-audit-trail--protokollierung)
7. [Kontrollmechanismen](#7-kontrollmechanismen)
8. [Anhänge](#8-anhaenge)

---

# 1. ORGANISATORISCHE BESCHREIBUNG

## 1.1 Zweck des Zeiterfassungssystems

**TimeStamps** ist ein webbasiertes Multi-Tenant-Zeiterfassungssystem zur Erfüllung folgender Anforderungen:

### Rechtliche Grundlagen
- **EuGH-Urteil C-55/18**: Pflicht zur systematischen Arbeitszeiterfassung
- **EU-Arbeitszeitrichtlinie 2003/88/EG**: Überwachung von Höchstarbeitszeiten und Ruhepausen
- **GoBD (Grundsätze zur ordnungsmäßigen Führung und Aufbewahrung von Büchern)**: Steuerrelevante Dokumentation
- **HGB §257**: 10-jährige Aufbewahrungspflicht
- **DSGVO (Datenschutz-Grundverordnung)**: Rechtmäßige Verarbeitung personenbezogener Daten
- **ArbZG (Arbeitszeitgesetz)**: Einhaltung gesetzlicher Arbeitszeitgrenzen

### Geschäftszweck
- Erfassung der Arbeitszeiten aller Mitarbeiter (Clock-In/Out)
- Dokumentation von Pausen und Dienstgängen
- Zuordnung von Arbeitszeit zu Projekten/Aufträgen
- Berechnung von Arbeitszeitkonten (Soll/Ist)
- Verwaltung von Urlaubsanträgen und Krankmeldungen
- Export für Lohnsoftware (DATEV, Lexoffice)
- Reporting für Arbeitszeitanalysen

### System-Scope
- **Produktname**: TimeStamps
- **Version**: 1.0.0
- **Deployment**: Cloud-basiert (Vercel + Railway + Supabase)
- **Zugriffsart**: Progressive Web App (PWA) über Browser
- **Nutzerkreis**: Mitarbeiter, Kolonnenführer, Administratoren

---

## 1.2 Anwendungsbereich

### Geografischer Geltungsbereich
- **Primär**: Deutschland (GoBD-konform)
- **Optional**: EU-weit (DSGVO-konform)

### Betroffene Personengruppen

#### 1.2.1 Mitarbeiter
- **Anzahl**: Bis zu 50 Mitarbeiter pro Mandant (Tenant)
- **Bereiche**: Gewerbliche Mitarbeiter, Büropersonal, Außendienst
- **Standorte**: Hauptsitz + mobile Arbeitsplätze (Baustellen, Homeoffice)
- **Besonderheiten**:
  - Mobile Erfassung via Smartphone/Tablet
  - GPS-Tracking bei Zustimmung (DSGVO Art. 6 Abs. 1 lit. a)
  - Offline-Fähigkeit (PWA)

#### 1.2.2 Kolonnenführer
- **Rolle**: Team-Leitung, erweiterte Berechtigungen
- **Aufgaben**:
  - Genehmigung von Anträgen (Urlaub, Krankheit)
  - Einsicht in Kolonnen-Zeiterfassung
  - Zuordnung zu Aufträgen/Baustellen
  - Überprüfung von Zeiteinträgen

#### 1.2.3 Administratoren
- **Rolle**: System-Administration, volle Rechte
- **Aufgaben**:
  - Verwaltung von Mitarbeitern und Kolonnen
  - Systemkonfiguration (Rundungseinstellungen)
  - Datenpflege und Korrekturen
  - Export für Lohnabrechnung
  - Compliance-Reporting

### Ausnahmen
**NICHT erfasst werden**:
- Geschäftsführung (sofern vom Arbeitszeitgesetz ausgenommen)
- Freiberufler und externe Dienstleister (separate Systeme)
- Zeitarbeit-Personal von Drittfirmen

---

## 1.3 Verantwortlichkeiten

### Organisatorische Verantwortung

#### Geschäftsführung
- **Aufgabe**: Gesamtverantwortung für Compliance
- **Pflichten**:
  - Genehmigung der Verfahrensdokumentation
  - Ressourcen für Systemwartung bereitstellen
  - Jährliche Compliance-Review
  - Reaktion auf Betriebsprüfungen/DSGVO-Anfragen

#### Datenschutzbeauftragter (DSB)
- **Aufgabe**: Überwachung der DSGVO-Konformität
- **Pflichten**:
  - Prüfung von GPS-Consent-Prozessen
  - Bearbeitung von Betroffenenrechten (Art. 15-20 DSGVO)
  - Datenschutz-Folgenabschätzung (DSFA)
  - Meldung von Datenschutzverletzungen

#### IT-Administrator
- **Aufgabe**: Technischer Betrieb und Wartung
- **Pflichten**:
  - Backup-Durchführung und -Tests
  - Systemupdates und Sicherheitspatches
  - Überwachung von Logs und Alerts
  - Incident Response bei Sicherheitsvorfällen

#### Personalabteilung
- **Aufgabe**: Nutzerverwaltung und Schulung
- **Pflichten**:
  - Onboarding neuer Mitarbeiter
  - Pflege von Arbeitszeitkonten
  - Export für Lohnabrechnung
  - Archivierung ausgeschiedener Mitarbeiter

### Technische Verantwortung

| **Komponente** | **Verantwortlich** | **Aufgabe** |
|----------------|--------------------|-------------|
| **Frontend (PWA)** | IT-Administrator | Deployment via Vercel, Monitoring |
| **Backend (FastAPI)** | IT-Administrator | Deployment via Railway, Security Updates |
| **Datenbank (PostgreSQL)** | Supabase (Managed) | Betrieb, Backups, Row Level Security |
| **Audit-Logs** | IT-Administrator | Überprüfung, Archivierung |
| **Datenexporte** | Personalabteilung | Monatliche DATEV-Exporte |

---

## 1.4 Schulungskonzept

### Schulungspflicht
**Alle Nutzer** müssen vor Systemnutzung geschult werden gemäß:
- GoBD (korrekte Zeiterfassung)
- DSGVO (Datenschutz, GPS-Consent)
- ArbZG (Arbeitszeitgrenzen)

### Schulungsarten

#### 1.4.1 Mitarbeiter-Schulung (60 Minuten)
**Themen**:
- Clock-In/Out-Prozess (inkl. Pausen)
- GPS-Tracking und Consent
- Notizen und Kommentare
- Edit-Window (7 Tage rückwirkend)
- Urlaubsanträge stellen
- Datenexport (DSGVO Art. 15)

**Methode**: Online-Video + Praxis-Session
**Dokumentation**: Teilnahmebestätigung (in Personalakte)

#### 1.4.2 Kolonnenführer-Schulung (90 Minuten)
**Themen**: Mitarbeiter-Inhalte +
- Antrags-Genehmigung
- Kolonnen-Verwaltung
- Auftrags-Zuordnung
- Reporting und Auswertungen

**Methode**: Präsenzschulung + Handbuch
**Dokumentation**: Teilnahmebestätigung + Test (80% Erfolgsquote erforderlich)

#### 1.4.3 Administrator-Schulung (4 Stunden)
**Themen**: Kolonnenführer-Inhalte +
- Systemkonfiguration (Rundung, Auto-Ausstempelung)
- RLS-Policies und Multi-Tenant-Isolation
- Backup und Restore
- Audit-Log-Auswertung
- DSGVO-Compliance (Löschung, Export)
- Incident Response

**Methode**: Tech-Training (online/vor Ort)
**Dokumentation**: Zertifikat + Praxistest

### Auffrischungsschulungen
- **Mitarbeiter**: Jährlich (30 Min)
- **Kolonnenführer**: Jährlich (60 Min)
- **Administratoren**: Bei jedem Major-Update

### Schulungsunterlagen
**Speicherort**: `<APP_DIR>/zeitralle/docs/compliance/anhaenge/schulungskonzept.md`

---

# 2. PROZESSBESCHREIBUNG

## 2.1 Zeiterfassung-Prozess

### 2.1.1 Clock-In (Arbeitsbeginn)

#### Ablauf
1. **Mitarbeiter öffnet PWA** (Browser: https://zeitralle.de oder App)
2. **Authentifizierung** via JWT (Session max. 30 Min)
3. **Dashboard** zeigt aktuellen Status (z.B. "Nicht eingestempelt")
4. **Button "Kommen" klicken**
5. **Optionale Eingaben**:
   - Auftrag/Baustelle auswählen (Dropdown)
   - Kolonne auswählen (falls nicht Standard-Kolonne)
   - Notiz (z.B. "Arbeitsbeginn Baustelle Musterstraße")
   - GPS-Standort (nur mit Consent)
6. **Server verarbeitet Request**:
   - JWT validiert (Tenant-ID, User-ID)
   - **Server-Timestamp erzeugen** (KRITISCH: Client-Zeit wird ignoriert!)
   - Rundungsregel des Tenants anwenden (z.B. 5 Min mathematisch)
   - Zeitstempel speichern in `zeiteintrag` Tabelle
   - Audit-Log-Eintrag erstellen
7. **Bestätigung** anzeigen:
   - Tatsächliche Zeit: 07:02:30
   - Gerundete Zeit: 07:00:00
   - Differenz: -2,5 Min

#### Technische Details
```python
# Backend: /app/routers/zeiterfassung.py
@router.post("/clockin")
async def clock_in(data: ClockInRequest):
    server_time = datetime.now(timezone.utc)  # Server-Zeit!
    gerundete_zeit = rundung_service.runde_zeit(
        timestamp=server_time,
        rundung=tenant_rounding,
        richtung="mathematisch"
    )
    # Insert in DB via Trigger (enforce_server_timestamp_and_round)
```

```sql
-- Database Trigger (Supabase)
CREATE TRIGGER enforce_server_timestamp_and_round
BEFORE INSERT ON zeiteintrag
FOR EACH ROW
EXECUTE FUNCTION enforce_server_timestamp_and_round();
```

#### Validierungen
- **Doppel-Clock-In verhindern**: User kann nicht zweimal "kommen" ohne "gehen"
- **Rate Limiting**: Max. 10 Clock-Ins pro Minute pro IP (Missbrauchsschutz)
- **GPS-Consent**: GPS-Daten nur wenn `gps_consent = true` und `gps_zweck` angegeben

#### Flowchart
Siehe: `/docs/compliance/flowcharts/zeiterfassung_prozess.md`

---

### 2.1.2 Pause (Pause-Start/Ende)

#### Ablauf
1. **Button "Pause Start" klicken** (z.B. um 10:00 Uhr)
2. **Server speichert**: `typ = 'pause_start'`, timestamp = 10:00:00 (gerundet)
3. **Pause-Zeit läuft** (Dashboard zeigt Pause-Timer)
4. **Button "Pause Ende" klicken** (z.B. um 10:30 Uhr)
5. **Server speichert**: `typ = 'pause_ende'`, timestamp = 10:30:00 (gerundet)

#### Besonderheiten
- **Automatische Pause**: Bei >6h Arbeitszeit ohne Pause wird Warnung angezeigt (EU-Arbeitszeitrichtlinie)
- **Mindestdauer**: Pausen <5 Minuten werden als ungültig markiert
- **Mehrere Pausen**: Pro Tag erlaubt (z.B. Kaffeepause + Mittagspause)

#### Pausenpflicht-Validierung
```sql
-- Constraint: Pause minimum 5 Minuten
ALTER TABLE zeiteintrag
ADD CONSTRAINT pause_minimum_duration
CHECK (
    typ != 'pause_ende' OR
    EXTRACT(EPOCH FROM (timestamp - prev_pause_start)) >= 300
);
```

---

### 2.1.3 Clock-Out (Arbeitsende)

#### Ablauf
1. **Button "Gehen" klicken** (z.B. um 16:05:00)
2. **Server-Timestamp**: 16:05:00
3. **Rundung**: 16:05:00 (bei 5-Min-Rundung)
4. **Arbeitsdauer berechnen**:
   - Start (gerundet): 07:00:00
   - Ende (gerundet): 16:05:00
   - Brutto: 9h 5min
   - Pause: 30 Min
   - Netto: **8h 35min**
5. **Speichern** in `zeiteintrag` + Audit-Log
6. **Dashboard** zeigt Tageszusammenfassung

#### Automatische Ausstempelung
**Optional** (Tenant-Setting: `auto_ausstempelung = true`):
- **Cronjob** läuft täglich um 23:59 Uhr
- Sucht Mitarbeiter mit Clock-In ohne Clock-Out
- Erstellt Auto-Clock-Out um 18:00 Uhr (konfigurierbar)
- Markiert als `is_manual = true`
- Audit-Log: `aktion = 'auto_clockout'`

```sql
-- Function: auto_clockout_daily()
-- Siehe: /supabase/migrations/20250119_XXX_completeness_validation.sql
```

---

### 2.1.4 Dienstgang

**Definition**: Verlassen des Arbeitsortes während der Arbeitszeit (z.B. Bankbesuch, Arztbesuch).

#### Ablauf
1. **Button "Dienstgang" klicken**
2. **Pflichtfeld**: Grund/Notiz (z.B. "Arzttermin")
3. **Server speichert**: `typ = 'dienstgang'`
4. **Arbeitszeit läuft weiter** (kein Clock-Out erforderlich)
5. **Rückkehr**: Kein extra Clock-In (Dienstgang gilt als Arbeitszeit)

#### Validierung
- **Admin-Genehmigung**: Optional (konfigurierbar per Tenant)
- **Maximaldauer**: Warnung bei >2h Dienstgang

---

### 2.1.5 GPS-Tracking

#### Rechtsgrundlage
**DSGVO Art. 6 Abs. 1 lit. a**: Einwilligung des Betroffenen

#### Ablauf
1. **Erstmalige Nutzung**: GPS-Consent-Banner anzeigen
2. **Consent-Dialog**:
   - "Möchten Sie Ihren Standort bei Clock-In/Out erfassen?"
   - Zweck angeben (z.B. "Standort-Nachweis für Baustellen-Arbeit")
   - Checkbox: "Ich stimme zu (freiwillig)"
   - Link: "Datenschutzerklärung"
3. **Zustimmung**: `gps_consent = true`, `gps_zweck = "Standort-Nachweis"`
4. **Bei jedem Clock-In**: Browser-Geolocation API abfragen
5. **Speichern**: `gps_lat`, `gps_lng` in `zeiteintrag`
6. **Widerruf**: Jederzeit möglich in Einstellungen

#### Technische Implementierung
```sql
-- Constraint: GPS nur mit Consent
ALTER TABLE zeiteintrag
ADD CONSTRAINT gps_requires_consent
CHECK (
    (gps_lat IS NULL AND gps_lng IS NULL) OR
    (gps_consent = true AND gps_zweck IS NOT NULL)
);
```

#### Aufbewahrung
- **Dauer**: 10 Jahre (HGB §257)
- **Auto-Löschung**: Nach 10 Jahren via Cronjob `auto_delete_old_gps()`
- **DSGVO-Löschung**: Bei Account-Deletion werden GPS-Daten sofort anonymisiert

---

## 2.2 Änderungsprozess

### 2.2.1 Notiz-Bearbeitung (Erlaubt)

#### Wer darf was ändern?
| **Rolle** | **Berechtigung** | **Zeitfenster** |
|-----------|------------------|----------------|
| **Mitarbeiter** | Nur eigene Notizen | 7 Tage rückwirkend (konfigurierbar) |
| **Kolonnenführer** | Kolonnen-Mitglieder | 7 Tage |
| **Administrator** | Alle Einträge | Unbegrenzt (mit Begründung) |

#### Ablauf
1. **Zeiteintrag auswählen** (z.B. "Kommen" vom 15.11.2025)
2. **Prüfung**: Ist Entry <7 Tage alt?
   - **JA**: Bearbeitung erlaubt
   - **NEIN**: Fehler "Entry zu alt, nur Admin darf editieren"
3. **Notiz ändern** (z.B. "Arbeitsbeginn Baustelle Hauptstraße" → "...")
4. **Speichern**:
   - **ALT-Wert** in Audit-Log: `alt_wert = {"notiz": "Arbeitsbeginn Baustelle Hauptstraße"}`
   - **NEU-Wert**: `neuer_wert = {"notiz": "Korrigiert: ..."}
   - Trigger `log_zeiteintrag_change()` erstellt Audit-Eintrag
5. **Bestätigung**: "Notiz aktualisiert"

#### Was NICHT geändert werden kann
- ❌ **Timestamp** (Server-kontrolliert, immutable)
- ❌ **Typ** (kommen/gehen/pause)
- ❌ **User-ID** (Ownership unveränderlich)
- ❌ **Tenant-ID** (Multi-Tenant-Isolation)

---

### 2.2.2 Admin-Korrekturen

#### Anwendungsfälle
- Mitarbeiter hat vergessen zu stempeln
- Fehlerhafte Zuordnung zu Auftrag
- Doppel-Buchung korrigieren
- Technischer Fehler (App-Crash)

#### Ablauf
1. **Admin** wählt Zeiteintrag aus
2. **Korrektur-Formular** öffnen:
   - **Pflichtfeld**: Grund der Korrektur (z.B. "Mitarbeiter hat vergessen zu stempeln")
   - **Optional**: Vier-Augen-Prinzip (zweiter Admin muss genehmigen)
3. **Änderung durchführen** (z.B. Auftrag-ID ändern)
4. **Audit-Log erstellt**:
   - `aktion = 'admin_correction'`
   - `user_id = admin_id`
   - `alt_wert` und `neuer_wert`
   - `grund = "Mitarbeiter hat vergessen..."`
5. **Benachrichtigung** an betroffenen Mitarbeiter (optional)

#### Validierung
- **Edit-Window**: Admin kann zeitlich unbegrenzt editieren
- **Audit-Pflicht**: JEDE Änderung wird protokolliert
- **Vier-Augen-Prinzip**: Optional aktivierbar per Tenant-Setting

---

### 2.2.3 Edit-Window (Zeitfenster)

#### Konfiguration (Tenant-Setting)
```sql
-- tenant_settings.erlaubte_edit_tage
ALTER TABLE tenant_settings
ALTER COLUMN erlaubte_edit_tage SET DEFAULT 7;
```

#### Validierung im Backend
```python
@router.patch("/entries/{entry_id}")
async def update_entry(entry_id: uuid.UUID):
    # Fetch entry
    entry = await db.get(Zeiteintrag, entry_id)

    # Calculate age
    age_days = (datetime.now(timezone.utc) - entry.timestamp).days

    # Fetch tenant setting
    erlaubte_edit_tage = await get_tenant_setting(tenant_id, 'erlaubte_edit_tage')

    # Validate (unless admin)
    if not is_admin and age_days > erlaubte_edit_tage:
        raise HTTPException(403, f"Entry is older than {erlaubte_edit_tage} days")
```

#### GoBD-Compliance
**EMPFEHLUNG**: Edit-Window auf **2 Tage** reduzieren (GoBD-Best-Practice)
- Aktuell: 7 Tage (zu lang für GoBD!)
- Optimal: 24-48h (zeitgerechte Buchung)

---

### 2.2.4 Flowchart Änderungsprozess
Siehe: `/docs/compliance/flowcharts/aenderungsprozess.md`

---

## 2.3 Genehmigungsprozess (Anträge)

### 2.3.1 Urlaubsantrag

#### Ablauf
1. **Mitarbeiter** öffnet "Anträge" → "Neuer Urlaubsantrag"
2. **Formular ausfüllen**:
   - Von-Datum (z.B. 01.12.2025)
   - Bis-Datum (z.B. 05.12.2025)
   - Typ: Urlaub (oder Sonderurlaub)
   - Optional: Grund/Notiz
3. **System berechnet**:
   - Anzahl Arbeitstage (z.B. 5 Tage)
   - Dauer in Stunden (z.B. 40h bei 8h/Tag)
4. **Absenden** → Status = `offen`
5. **Notification** an Kolonnenführer/Admin
6. **Kolonnenführer prüft**:
   - Verfügbare Urlaubstage prüfen
   - Personalbedarf prüfen
   - Entscheidung: **Genehmigen** oder **Ablehnen**
7. **Genehmigung**:
   - Status = `genehmigt`
   - `genehmigt_von = kolonnenführer_id`
   - `genehmigt_am = NOW()`
   - Urlaub wird in Arbeitszeitkonto verbucht
   - Notification an Mitarbeiter
8. **Ablehnung**:
   - Status = `abgelehnt`
   - `ablehnungsgrund` eingeben (Pflicht)
   - Notification an Mitarbeiter

#### Business Rules
- **Mindestvorlaufzeit**: 14 Tage (konfigurierbar)
- **Urlaubskontingent**: Automatische Prüfung gegen verfügbare Tage
- **Überschneidungen**: Warnung wenn bereits Urlaub in diesem Zeitraum

---

### 2.3.2 Krankmeldung

#### Ablauf
1. **Mitarbeiter** meldet sich krank (telefonisch oder App)
2. **Krankmeldung erfassen**:
   - Von-Datum (z.B. heute)
   - Bis-Datum (z.B. +3 Tage oder "unbekannt")
   - Typ: `krank`
3. **Status**: `offen` (keine Genehmigung erforderlich, nur Kenntnisnahme)
4. **AU-Bescheinigung hochladen** (ab Tag 4, Pflicht)
5. **Admin/Kolonnenführer** sieht Krankmeldung
6. **Status → `genehmigt`** (= Kenntnisnahme)
7. **Kranktage** werden in Arbeitszeitkonto verbucht

#### Business Rules
- **AU-Bescheinigung**: Ab 4. Tag Pflicht (Upload oder manuell nachpflegen)
- **Rückkehr**: Automatische Beendigung wenn wieder Clock-In

---

### 2.3.3 Flowchart Genehmigungsprozess
Siehe: `/docs/compliance/flowcharts/genehmigungs_workflow.md`

---

# 3. TECHNISCHE DOKUMENTATION

## 3.1 System-Architektur

### Architektur-Diagramm

```
┌─────────────────────────────────────────────────────────────┐
│                         FRONTEND (PWA)                      │
│  ┌─────────────────────────────────────────────────────┐   │
│  │  React 18 + Vite + Tailwind CSS                     │   │
│  │  - Zustand (State Management)                       │   │
│  │  - React Hook Form + Zod (Validation)              │   │
│  │  - PWA (Offline-Sync via Service Worker)           │   │
│  └─────────────────────────────────────────────────────┘   │
│                           │                                 │
│                           │ HTTPS (JWT Auth)                │
│                           ▼                                 │
│  ┌─────────────────────────────────────────────────────┐   │
│  │               BACKEND (FastAPI)                     │   │
│  │  ┌─────────────────────────────────────────────┐   │   │
│  │  │  API Endpoints:                             │   │   │
│  │  │  - /zeiterfassung (Clock-In/Out)            │   │   │
│  │  │  - /antraege (Urlaubsanträge)               │   │   │
│  │  │  - /kolonnen (Team-Management)              │   │   │
│  │  │  - /exports (CSV für DATEV)                 │   │   │
│  │  └─────────────────────────────────────────────┘   │   │
│  │                                                      │   │
│  │  ┌─────────────────────────────────────────────┐   │   │
│  │  │  Security Layer:                            │   │   │
│  │  │  - JWT Validation (30min Token)             │   │   │
│  │  │  - Rate Limiting (Redis)                    │   │   │
│  │  │  - Input Validation (Pydantic)              │   │   │
│  │  │  - XSS/SQL-Injection Prevention             │   │   │
│  │  └─────────────────────────────────────────────┘   │   │
│  │                                                      │   │
│  │  ┌─────────────────────────────────────────────┐   │   │
│  │  │  Business Logic:                            │   │   │
│  │  │  - Rundungslogik (rundung_service.py)       │   │   │
│  │  │  - Arbeitszeitberechnung                    │   │   │
│  │  │  - DSGVO-Service (Export/Löschung)          │   │   │
│  │  └─────────────────────────────────────────────┘   │   │
│  └─────────────────────────────────────────────────────┘   │
│                           │                                 │
│                           │ PostgreSQL Protocol             │
│                           ▼                                 │
│  ┌─────────────────────────────────────────────────────┐   │
│  │         DATABASE (Supabase PostgreSQL)              │   │
│  │  ┌─────────────────────────────────────────────┐   │   │
│  │  │  Tables:                                    │   │   │
│  │  │  - tenants (Multi-Tenant)                   │   │   │
│  │  │  - mitarbeiter (Users)                      │   │   │
│  │  │  - zeiteintrag (Time Entries)               │   │   │
│  │  │  - audit_log (Immutable Audit Trail)        │   │   │
│  │  │  - kolonnen, auftraege, antraege            │   │   │
│  │  └─────────────────────────────────────────────┘   │   │
│  │                                                      │   │
│  │  ┌─────────────────────────────────────────────┐   │   │
│  │  │  Security Features:                         │   │   │
│  │  │  - Row Level Security (RLS)                 │   │   │
│  │  │  - Server-Timestamp Triggers                │   │   │
│  │  │  - Audit-Log Triggers                       │   │   │
│  │  │  - Encryption at Rest (AES-256)             │   │   │
│  │  └─────────────────────────────────────────────┘   │   │
│  └─────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────┘
```

### Komponenten-Übersicht

| **Komponente** | **Technologie** | **Hosting** | **Region** |
|----------------|-----------------|-------------|------------|
| **Frontend** | React 18 + Vite | Vercel | Edge (Global CDN) |
| **Backend** | FastAPI (Python 3.11) | Railway | EU-West (Frankfurt) |
| **Datenbank** | PostgreSQL 15 | Supabase | EU-Central (Frankfurt) |
| **Cache** | Redis | Railway | EU-West |
| **Monitoring** | Sentry | Sentry Cloud | EU |
| **Auth** | JWT + Supabase Auth | Supabase | EU-Central |

---

## 3.2 Rundungslogik

### Mathematische Spezifikation

#### Rundungstypen (Enum)
```python
class RundungsTyp(str, Enum):
    KEINE = "keine"          # Keine Rundung (exakt)
    FUENF_MIN = "5_min"      # Auf 5 Minuten
    FUENFZEHN_MIN = "15_min" # Auf 15 Minuten
    DREISSIG_MIN = "30_min"  # Auf 30 Minuten
```

#### Rundungsregel
**Mathematische Rundung** (Standard):
- Bei **≥ 50%** der Rundungsschrittzeit: **Aufrunden**
- Bei **< 50%** der Rundungsschrittzeit: **Abrunden**

**Beispiele (5-Min-Rundung)**:
| **Tatsächliche Zeit** | **Schwelle** | **Gerundet** | **Differenz** |
|-----------------------|--------------|--------------|---------------|
| 07:00:00 | - | 07:00:00 | 0 Min |
| 07:02:29 | <2:30 | 07:00:00 | -2,48 Min |
| 07:02:30 | ≥2:30 | 07:05:00 | +2,50 Min |
| 07:07:45 | >2:30 | 07:10:00 | +2,25 Min |

#### Implementierung
```python
# backend/app/utils/rundung.py
def runde_zeit(timestamp: datetime, rundung: RundungsTyp) -> datetime:
    # 1. Sekunden/Mikrosekunden auf 0 setzen
    basis_zeit = timestamp.replace(second=0, microsecond=0)

    # 2. Rundungsschritt berechnen
    schritt = {
        RundungsTyp.FUENF_MIN: timedelta(minutes=5),
        RundungsTyp.FUENFZEHN_MIN: timedelta(minutes=15),
        RundungsTyp.DREISSIG_MIN: timedelta(minutes=30)
    }[rundung]

    # 3. Nächster Rundungspunkt
    minuten = basis_zeit.minute
    schritt_minuten = int(schritt.total_seconds() / 60)
    naechster_schritt = (minuten // schritt_minuten) * schritt_minuten

    # 4. Differenz berechnen (inkl. Original-Sekunden)
    differenz = timedelta(
        minutes=minuten - naechster_schritt,
        seconds=timestamp.second,
        microseconds=timestamp.microsecond
    )

    # 5. Mathematische Rundung (≥50% = auf)
    schwelle = schritt.total_seconds() / 2
    if differenz.total_seconds() >= schwelle:
        gerundet = basis_zeit.replace(minute=naechster_schritt) + schritt
    else:
        gerundet = basis_zeit.replace(minute=naechster_schritt)

    return gerundet
```

#### Server-seitige Durchsetzung
**KRITISCH**: Rundung erfolgt **NUR** server-seitig!

```sql
-- Database Trigger (enforce_server_timestamp_and_round)
CREATE OR REPLACE FUNCTION enforce_server_timestamp_and_round()
RETURNS TRIGGER AS $$
BEGIN
    -- Step 1: Server-Timestamp erzwingen
    NEW.timestamp := NOW();

    -- Step 2: Rundung berechnen
    NEW.timestamp_gerundet := calculate_rounded_timestamp(
        NEW.timestamp,
        NEW.tenant_id
    );

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
```

**Warum Server-seitig?**
- ✅ **Manipulationsschutz**: Client kann Zeit nicht fälschen
- ✅ **Konsistenz**: Alle Clients verwenden dieselbe Rundungslogik
- ✅ **Audit-Trail**: Jede Rundung wird protokolliert

#### Audit-Logging
Jede Rundung wird in Logs dokumentiert:
```python
logger.info(
    "zeitrundung",
    original=timestamp.isoformat(),      # 07:02:30
    gerundet=gerundet.isoformat(),       # 07:00:00
    rundung=rundung.value,               # "5_min"
    differenz_sekunden=-150              # -2,5 Min
)
```

---

## 3.3 Datensicherheit

### JWT-Authentifizierung

#### Token-Lifecycle
1. **Login** → Backend erstellt JWT (Ablauf: 30 Min)
2. **JWT-Struktur**:
   ```json
   {
     "user_id": "uuid",
     "tenant_id": "uuid",
     "role": "mitarbeiter",
     "exp": 1732000000
   }
   ```
3. **Jeder API-Request** → JWT in `Authorization: Bearer <token>` Header
4. **Backend validiert**:
   - Signatur (HMAC-SHA256)
   - Ablauf (exp)
   - Tenant-ID (Multi-Tenant-Isolation)
5. **Token-Refresh** via Refresh-Token (7 Tage Gültigkeit)

#### Sicherheitsmaßnahmen
- ✅ **HTTPS only** (TLS 1.3)
- ✅ **Secure Cookies** (HttpOnly, SameSite=Strict)
- ✅ **Token-Rotation** bei Refresh
- ✅ **Blacklist** für kompromittierte Tokens (Redis)

---

### Row Level Security (RLS)

#### Multi-Tenant-Isolation
**KRITISCH**: Jeder Tenant sieht nur eigene Daten!

```sql
-- RLS Policy: Zeiteinträge
CREATE POLICY "Users can view their own zeiteinträge"
    ON zeiteintrag FOR SELECT
    USING (
        tenant_id = auth.tenant_id()
        AND (user_id = auth.user_id() OR auth.is_admin())
    );

-- RLS aktivieren
ALTER TABLE zeiteintrag ENABLE ROW LEVEL SECURITY;
```

#### Helper Functions
```sql
-- Extract tenant_id from JWT
CREATE FUNCTION auth.tenant_id() RETURNS UUID AS $$
    SELECT COALESCE(
        current_setting('request.jwt.claims', true)::json->>'tenant_id',
        NULL
    )::UUID;
$$ LANGUAGE SQL STABLE;

-- Check if user is admin
CREATE FUNCTION auth.is_admin() RETURNS BOOLEAN AS $$
    SELECT COALESCE(
        current_setting('request.jwt.claims', true)::json->>'role',
        ''
    ) = 'admin';
$$ LANGUAGE SQL STABLE;
```

#### Test-Validierung
```sql
-- Test: User A kann User B's Daten NICHT sehen
SET request.jwt.claims = '{"tenant_id": "uuid-a", "user_id": "user-a"}';
SELECT * FROM zeiteintrag WHERE user_id = 'user-b';
-- Ergebnis: LEER (korrekt!)
```

---

### Server-Timestamp (Manipulationsschutz)

#### Problem
Client-seitiger Timestamp ist **NICHT vertrauenswürdig**:
- User könnte Systemzeit manipulieren
- Browser-JavaScript kann Zeit ändern
- Mobile App könnte gefälschte Timestamps senden

#### Lösung: Server-Timestamp-Enforcement
```sql
-- Trigger BEFORE INSERT
CREATE TRIGGER enforce_server_timestamp_and_round
BEFORE INSERT ON zeiteintrag
FOR EACH ROW
EXECUTE FUNCTION enforce_server_timestamp_and_round();

-- Function: Ignoriert Client-Zeit komplett
CREATE FUNCTION enforce_server_timestamp_and_round()
RETURNS TRIGGER AS $$
BEGIN
    NEW.timestamp := NOW();  -- Server-Zeit!
    -- ... Rundung
    RETURN NEW;
END;
```

**Ergebnis**: Client kann `timestamp` senden, wird aber **immer überschrieben**!

---

### Rate Limiting

#### Schutz vor Missbrauch
```python
# Rate Limits (pro IP)
RATE_LIMITS = {
    "clockin": "10/minute",   # Max. 10 Clock-Ins pro Minute
    "history": "60/minute",   # Max. 60 History-Requests
    "update": "60/minute",    # Max. 60 Updates
    "delete": "10/minute"     # Max. 10 Deletions
}

@router.post("/clockin")
@limiter.limit(RATE_LIMITS["clockin"])
async def clock_in(...):
    # ...
```

#### Backend (Redis-basiert)
- **Storage**: Redis (In-Memory)
- **Algorithmus**: Token Bucket
- **Response bei Limit**: HTTP 429 Too Many Requests

---

### GPS-Consent (DSGVO)

#### Rechtliche Grundlage
**DSGVO Art. 6 Abs. 1 lit. a**: Einwilligung

#### Technische Umsetzung
```sql
-- GPS-Daten nur mit Consent
ALTER TABLE zeiteintrag
ADD CONSTRAINT gps_requires_consent
CHECK (
    (gps_lat IS NULL AND gps_lng IS NULL) OR
    (gps_consent = true AND gps_zweck IS NOT NULL)
);
```

**Validierung**:
- ❌ GPS ohne Consent → `CHECK CONSTRAINT violated`
- ✅ GPS mit Consent + Zweck → Erlaubt

---

# 4. DATENSCHUTZ & COMPLIANCE

## 4.1 DSGVO-Compliance

### Rechtsgrundlage (Art. 6 DSGVO)

#### Art. 6 Abs. 1 lit. b - Vertragliche Notwendigkeit
**Anwendung**: Zeiterfassung für Arbeitsverhältnis
- **Zweck**: Lohnabrechnung, Arbeitszeitnachweis
- **Daten**: Name, Personalnummer, Zeiteinträge
- **Speicherdauer**: 10 Jahre (HGB §257)

#### Art. 6 Abs. 1 lit. a - Einwilligung
**Anwendung**: GPS-Tracking
- **Zweck**: Standort-Nachweis für mobile Arbeit
- **Daten**: GPS-Koordinaten, Zeitstempel
- **Speicherdauer**: 10 Jahre (widerrufbar, dann Anonymisierung)
- **Widerruf**: Jederzeit in Einstellungen

---

### Datenminimierung (Art. 5 Abs. 1 lit. c DSGVO)

**Prinzip**: Nur notwendige Daten erfassen!

| **Datenfeld** | **Zwingend?** | **Begründung** |
|---------------|---------------|----------------|
| `user_id` | ✅ JA | Zuordnung zu Mitarbeiter (Vertrag) |
| `timestamp` | ✅ JA | Arbeitszeitnachweis (EuGH C-55/18) |
| `typ` | ✅ JA | Unterscheidung Kommen/Gehen/Pause |
| `notiz` | ❌ NEIN | Optional, freiwillig |
| `gps_lat/lng` | ❌ NEIN | Nur mit Einwilligung |
| `device_info` | ❌ NEIN | Optional, für Support |

---

### Betroffenenrechte (Art. 15-20 DSGVO)

#### Art. 15 - Auskunftsrecht
**Implementation**: `/gdpr/export-my-data` Endpoint
```python
@router.get("/gdpr/export-my-data")
async def export_my_data(current_user: TokenPayload):
    """
    Export aller personenbezogenen Daten als JSON
    """
    data = {
        "personal_info": {...},      # Aus mitarbeiter-Tabelle
        "time_entries": [...],       # Alle zeiteintrag
        "leave_requests": [...],     # Alle antrag
        "gps_consents": [...],       # GPS-Consent-Historie
        "audit_trail": [...]         # User-Aktionen
    }
    return Response(
        content=json.dumps(data),
        media_type="application/json",
        headers={"Content-Disposition": "attachment; filename=dsgvo-export.json"}
    )
```

#### Art. 17 - Löschrecht ("Recht auf Vergessenwerden")
**WICHTIG**: Zeiteinträge können NICHT gelöscht werden (HGB §257)!

**Lösung**: **Pseudonymisierung**
```python
@router.delete("/gdpr/delete-my-account")
async def delete_my_account(current_user: TokenPayload):
    """
    Pseudonymisierung statt Löschung (HGB §257!)
    """
    # 1. Personendaten anonymisieren
    UPDATE mitarbeiter SET
        email = 'deleted-' || id || '@anonymized.local',
        name = 'Gelöschter Benutzer',
        vorname = NULL,
        nachname = NULL,
        telefon = NULL,
        is_active = false
    WHERE id = current_user.user_id;

    # 2. GPS-Daten löschen
    UPDATE zeiteintrag SET
        gps_lat = NULL,
        gps_lng = NULL,
        device_info = NULL,
        notiz = NULL
    WHERE user_id = current_user.user_id;

    # 3. Zeiteinträge BEHALTEN (10-Jahres-Pflicht!)
    # Nur User-Referenz bleibt (anonymisiert)
```

---

### Aufbewahrungsfristen

| **Datentyp** | **Frist** | **Rechtsgrundlage** | **Aktion nach Frist** |
|--------------|-----------|---------------------|----------------------|
| **Zeiteinträge** | 10 Jahre | HGB §257 | Archivierung → Löschung |
| **Audit-Logs** | 10 Jahre | GoBD | Archivierung → Löschung |
| **Personaldaten** | Bis Austritt + 3 Jahre | § 195 BGB | Pseudonymisierung |
| **GPS-Daten** | 10 Jahre (oder Widerruf) | HGB §257 + DSGVO | Anonymisierung |

#### Automatische Löschung
```sql
-- Cronjob: Läuft monatlich
CREATE FUNCTION auto_delete_old_gps() RETURNS void AS $$
BEGIN
    -- GPS-Daten älter als 10 Jahre löschen
    UPDATE zeiteintrag
    SET gps_lat = NULL,
        gps_lng = NULL,
        device_info = NULL,
        gps_consent = false,
        gps_zweck = NULL
    WHERE timestamp < NOW() - INTERVAL '10 years';
END;
$$ LANGUAGE plpgsql;
```

---

## 4.2 GoBD-Grundsätze

### 1. Nachvollziehbarkeit

**Anforderung**: Jede Änderung muss dokumentiert sein.

**Umsetzung**: Audit-Log-Trigger
```sql
CREATE TRIGGER log_zeiteintrag_change
AFTER INSERT OR UPDATE OR DELETE ON zeiteintrag
FOR EACH ROW
EXECUTE FUNCTION log_zeiteintrag_change();

-- Function
CREATE FUNCTION log_zeiteintrag_change() RETURNS TRIGGER AS $$
BEGIN
    INSERT INTO audit_log (
        tenant_id, aktion, entitaet_typ, entitaet_id,
        user_id, alt_wert, neuer_wert, timestamp
    ) VALUES (
        COALESCE(NEW.tenant_id, OLD.tenant_id),
        TG_OP,  -- INSERT/UPDATE/DELETE
        'zeiteintrag',
        COALESCE(NEW.id, OLD.id),
        auth.user_id(),
        to_jsonb(OLD),
        to_jsonb(NEW),
        NOW()
    );
    RETURN COALESCE(NEW, OLD);
END;
$$ LANGUAGE plpgsql;
```

**Bewertung**: ✅ **COMPLIANT**

---

### 2. Nachprüfbarkeit

**Anforderung**: Prüfer müssen Prozesse verstehen können.

**Umsetzung**:
1. ✅ **Verfahrensdokumentation** (dieses Dokument!)
2. ✅ **Datenbankschema-Dokumentation** (siehe Anhang)
3. ✅ **API-Dokumentation** (OpenAPI: http://localhost:8000/docs)
4. ✅ **Audit-Log-Exporte** für Betriebsprüfung

**Bewertung**: ✅ **COMPLIANT**

---

### 3. Unveränderbarkeit

**Anforderung**: Nachträgliche Änderungen dokumentiert oder verhindert.

**Umsetzung**:
1. ✅ **Server-Timestamp** (Client kann nicht fälschen)
2. ✅ **Rundung server-seitig** (Trigger)
3. ✅ **Audit-Log bei Änderungen** (automatisch)
4. ⚠️ **Immutable Audit-Log** (TODO: Hash-Chain implementieren)

**Bewertung**: 🟡 **75% COMPLIANT** (Audit-Log noch nicht immutable)

**TODO**: Migration `20250119_XXX_immutable_audit_log.sql` (siehe Compliance-Report)

---

### 4. Vollständigkeit

**Anforderung**: Alle Geschäftsvorfälle müssen erfasst werden.

**Umsetzung**:
1. ✅ **Strukturierte Erfassung** (Clock-In/Out, Pausen)
2. ⚠️ **Lücken-Erkennung** (TODO: Fehlende Clock-Outs)
3. ⚠️ **Auto-Vervollständigung** (TODO: Auto-Clock-Out)

**Bewertung**: 🟡 **60% COMPLIANT**

**TODO**: Validierungs-Trigger implementieren (siehe Compliance-Report C-005)

---

### 5. Richtigkeit

**Anforderung**: Daten müssen korrekt und plausibel sein.

**Umsetzung**:
1. ✅ **Rundung mathematisch korrekt** (Unit-Tests vorhanden)
2. ✅ **Server-Zeit** (verhindert Manipulation)
3. ⚠️ **Arbeitszeitvalidierung** (TODO: >24h Schichten verhindern)

**Bewertung**: 🟡 **70% COMPLIANT**

---

### 6. Zeitgerechte Buchung

**Anforderung**: Geschäftsvorfälle zeitnah erfassen.

**Umsetzung**:
1. ✅ **Real-time Clock-In/Out** (sofortige Erfassung)
2. ✅ **is_manual Flag** (kennzeichnet nachträgliche Einträge)
3. ⚠️ **Edit-Window 7 Tage** (zu lang! GoBD empfiehlt 24-48h)

**Bewertung**: 🟡 **75% COMPLIANT**

**TODO**: Edit-Window auf 2 Tage reduzieren

---

### 7. Ordnung

**Anforderung**: System muss strukturiert sein.

**Umsetzung**:
1. ✅ **Strukturierte Datenbank** (PostgreSQL, 3NF)
2. ✅ **Indices** (Performance-optimiert)
3. ✅ **Multi-Tenant Isolation** (RLS)
4. ⚠️ **Archivierungsstrategie** (TODO: Archive-Schema)

**Bewertung**: 🟢 **85% COMPLIANT**

---

### 8. Aufbewahrungsfrist (10 Jahre, HGB §257)

**Anforderung**: Daten 10 Jahre aufbewahren.

**Umsetzung**:
1. ✅ **10-Jahres-Frist im Code** (auto_delete_old_gps)
2. ⚠️ **Vollständige Retention-Policy** (TODO: Alle Daten)
3. ⚠️ **Backup-Policy** (TODO: Testen!)

**Bewertung**: 🟡 **50% COMPLIANT**

**TODO**: Archivierungsprozess implementieren (C-007)

---

# 5. BACKUP & ARCHIVIERUNG

## 5.1 Backup-Strategie

### Backup-Typen

#### 1. Täglich (30 Tage Retention)
**Durchführung**: Supabase automatisch (Managed Service)
- **Zeit**: 03:00 Uhr UTC (04:00 MEZ)
- **Methode**: Point-in-Time Recovery (PITR)
- **Speicherort**: Supabase Backup Storage (EU-Central)
- **Verschlüsselung**: AES-256

**Manuelles Backup**:
```bash
# Optional: Zusätzliches tägliches Backup
pg_dump $SUPABASE_DB_URL \
  --format=custom \
  --compress=9 \
  | gpg --encrypt --recipient backup@zeitralle.de \
  > backup-$(date +%Y%m%d).dump.gpg

# Upload to S3 Glacier
aws s3 cp backup-$(date +%Y%m%d).dump.gpg \
  s3://zeitralle-backups/daily/ \
  --storage-class GLACIER
```

---

#### 2. Monatlich (12 Monate Retention)
**Durchführung**: Manuell (1. Tag des Monats)
- **Format**: Custom Format (.dump)
- **Speicherort**: S3 Glacier Deep Archive
- **Test**: Wiederherstellung in Test-Environment

```bash
# Monatliches Backup (am 1. jedes Monats)
pg_dump $SUPABASE_DB_URL \
  --format=custom \
  --compress=9 \
  --file=backup-monthly-$(date +%Y%m).dump

# Verschlüsseln
gpg --encrypt --recipient backup@zeitralle.de \
  backup-monthly-$(date +%Y%m).dump

# Upload
aws s3 cp backup-monthly-$(date +%Y%m).dump.gpg \
  s3://zeitralle-backups/monthly/ \
  --storage-class DEEP_ARCHIVE
```

---

#### 3. Jährlich (10 Jahre Retention)
**Durchführung**: Manuell (31. Dezember)
- **Format**: SQL + Custom Format
- **Speicherort**: Offline Storage (USB/Tape) + Cloud
- **Signatur**: SHA-256 Hash + Timestamp
- **Aufbewahrung**: 10 Jahre (HGB §257)

```bash
# Jährliches Archiv-Backup
YEAR=$(date +%Y)

# 1. SQL-Dump
pg_dump $SUPABASE_DB_URL \
  --format=plain \
  --file=archive-$YEAR.sql

# 2. Custom Format
pg_dump $SUPABASE_DB_URL \
  --format=custom \
  --file=archive-$YEAR.dump

# 3. SHA-256 Hash erstellen
sha256sum archive-$YEAR.* > archive-$YEAR.sha256

# 4. Timestamp-Signatur (RFC 3161)
# TODO: Qualifizierter Zeitstempel

# 5. Verschlüsseln
tar -czf archive-$YEAR.tar.gz archive-$YEAR.*
gpg --encrypt --recipient backup@zeitralle.de archive-$YEAR.tar.gz

# 6. Upload
aws s3 cp archive-$YEAR.tar.gz.gpg \
  s3://zeitralle-backups/yearly/ \
  --storage-class DEEP_ARCHIVE

# 7. Offline-Kopie (USB/Tape)
# Manuell auf physisches Medium kopieren und sicher lagern
```

---

### Wiederherstellung (Recovery)

#### RTO (Recovery Time Objective)
- **Kritisch**: 4 Stunden
- **Normal**: 24 Stunden

#### RPO (Recovery Point Objective)
- **Kritisch**: 1 Stunde (PITR)
- **Normal**: 24 Stunden

#### Wiederherstellungs-Prozedur
```bash
# 1. Neues Supabase-Projekt erstellen (oder Test-Environment)
supabase projects create zeitralle-restore

# 2. Backup entschlüsseln
gpg --decrypt backup-20251119.dump.gpg > backup.dump

# 3. Restore
pg_restore --dbname=$NEW_DB_URL \
  --clean \
  --if-exists \
  backup.dump

# 4. Validierung
psql $NEW_DB_URL -c "SELECT COUNT(*) FROM zeiteintrag;"
psql $NEW_DB_URL -c "SELECT MAX(timestamp) FROM zeiteintrag;"

# 5. Test: Login, Clock-In, Reporting
```

---

## 5.2 Archivierungsprozess

### Archivierungs-Strategie

#### Hot/Cold Storage

| **Daten** | **Storage** | **Zugriffszeit** | **Kosten** |
|-----------|-------------|------------------|------------|
| **Aktiv** (0-12 Monate) | PostgreSQL (Supabase) | Echtzeit | Hoch |
| **Archiv** (1-10 Jahre) | Archive-Schema (Supabase) | Sekunden | Mittel |
| **Cold Archive** (>10 Jahre) | S3 Glacier Deep Archive | Stunden | Niedrig |

#### Archivierungs-Trigger
**Automatisch**: Jährlich am 1. Januar

```sql
-- Function: Archivierung alter Daten (>1 Jahr)
CREATE OR REPLACE FUNCTION archive_old_data(p_before_date date)
RETURNS integer AS $$
DECLARE
    v_archived_count integer;
BEGIN
    -- 1. Archive-Schema erstellen (falls nicht vorhanden)
    CREATE SCHEMA IF NOT EXISTS archive;

    -- 2. Archive-Tabellen erstellen (gleiche Struktur wie Haupt-Tabellen)
    CREATE TABLE IF NOT EXISTS archive.zeiteintrag (LIKE zeiteintrag INCLUDING ALL);
    CREATE TABLE IF NOT EXISTS archive.audit_log (LIKE audit_log INCLUDING ALL);

    -- 3. Daten verschieben (DELETE + INSERT)
    WITH moved AS (
        DELETE FROM zeiteintrag
        WHERE DATE(timestamp) < p_before_date
        RETURNING *
    )
    INSERT INTO archive.zeiteintrag
    SELECT * FROM moved;

    GET DIAGNOSTICS v_archived_count = ROW_COUNT;

    -- 4. Audit-Logs archivieren (älter als 1 Jahr)
    WITH moved_logs AS (
        DELETE FROM audit_log
        WHERE DATE(timestamp) < p_before_date
        RETURNING *
    )
    INSERT INTO archive.audit_log
    SELECT * FROM moved_logs;

    -- 5. Log-Eintrag
    INSERT INTO audit_log (
        tenant_id, aktion, entitaet_typ, neuer_wert
    ) VALUES (
        NULL,  -- System-Aktion
        'archive_data',
        'system',
        jsonb_build_object(
            'before_date', p_before_date,
            'archived_count', v_archived_count
        )
    );

    RETURN v_archived_count;
END;
$$ LANGUAGE plpgsql;

-- Cronjob: Jährlich ausführen
-- SELECT archive_old_data(CURRENT_DATE - INTERVAL '1 year');
```

---

### Löschung nach 10 Jahren

```sql
-- Function: Löschung von Daten älter als 10 Jahre
CREATE OR REPLACE FUNCTION delete_data_after_10_years()
RETURNS void AS $$
BEGIN
    -- 1. Zeiteintrag löschen (>10 Jahre)
    DELETE FROM archive.zeiteintrag
    WHERE timestamp < NOW() - INTERVAL '10 years';

    -- 2. Audit-Logs löschen (>10 Jahre)
    DELETE FROM archive.audit_log
    WHERE timestamp < NOW() - INTERVAL '10 years';

    -- 3. GPS-Daten in aktiven Einträgen löschen
    UPDATE zeiteintrag
    SET gps_lat = NULL,
        gps_lng = NULL,
        device_info = NULL,
        gps_consent = false,
        gps_zweck = NULL
    WHERE timestamp < NOW() - INTERVAL '10 years';

    -- 4. Log-Eintrag
    INSERT INTO audit_log (
        tenant_id, aktion, entitaet_typ
    ) VALUES (
        NULL,
        'delete_data_after_10_years',
        'system'
    );
END;
$$ LANGUAGE plpgsql;
```

---

# 6. AUDIT-TRAIL & PROTOKOLLIERUNG

## 6.1 Was wird geloggt?

### Ereignis-Typen

| **Aktion** | **Entitätstyp** | **Wann** | **Alt-Wert** | **Neu-Wert** |
|------------|-----------------|----------|--------------|--------------|
| `clockin` | zeiteintrag | Bei jedem Clock-In | - | {typ, timestamp, ...} |
| `clockout` | zeiteintrag | Bei jedem Clock-Out | - | {typ, timestamp, ...} |
| `pause_start` | zeiteintrag | Pause-Start | - | {typ, timestamp} |
| `pause_ende` | zeiteintrag | Pause-Ende | - | {typ, timestamp} |
| `edit_zeiteintrag` | zeiteintrag | Notiz/Auftrag geändert | {alt_notiz} | {neu_notiz} |
| `delete_zeiteintrag` | zeiteintrag | Eintrag gelöscht | {gesamter_eintrag} | - |
| `rundung` | zeiteintrag | Jede Rundung | {original_timestamp} | {gerundet_timestamp} |
| `approve_antrag` | antrag | Urlaub genehmigt | {status: offen} | {status: genehmigt} |
| `reject_antrag` | antrag | Urlaub abgelehnt | {status: offen} | {status: abgelehnt, grund} |
| `admin_correction` | zeiteintrag | Admin-Korrektur | {alt_wert} | {neu_wert, grund} |
| `login` | system | Erfolgreicher Login | - | {user_id, ip, timestamp} |
| `logout` | system | Logout | - | {user_id, timestamp} |
| `failed_login` | system | Fehlgeschlagener Login | - | {email, ip, reason} |
| `dsgvo_export` | mitarbeiter | Datenexport (Art. 15) | - | {user_id, timestamp} |
| `dsgvo_deletion` | mitarbeiter | Account-Löschung (Art. 17) | {personal_data} | {pseudonymized} |
| `gps_consent_given` | mitarbeiter | GPS-Consent erteilt | {consent: false} | {consent: true, zweck} |
| `gps_consent_revoked` | mitarbeiter | GPS-Consent widerrufen | {consent: true} | {consent: false} |

---

## 6.2 Audit-Log-Struktur

### Datenbank-Tabelle
```sql
CREATE TABLE audit_log (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID REFERENCES tenants(id) ON DELETE CASCADE,
    aktion TEXT NOT NULL,           -- z.B. "clockin", "edit_zeiteintrag"
    entitaet_typ TEXT NOT NULL,     -- z.B. "zeiteintrag", "antrag"
    entitaet_id UUID NOT NULL,      -- ID des betroffenen Objekts
    user_id UUID REFERENCES mitarbeiter(id) ON DELETE SET NULL,
    alt_wert JSONB,                 -- Wert VOR Änderung
    neuer_wert JSONB,               -- Wert NACH Änderung
    ip_adresse INET,                -- IP des Clients
    user_agent TEXT,                -- Browser/App
    timestamp TIMESTAMPTZ DEFAULT NOW()
);

-- Indices für Performance
CREATE INDEX idx_audit_log_tenant_timestamp ON audit_log(tenant_id, timestamp DESC);
CREATE INDEX idx_audit_log_entitaet ON audit_log(entitaet_typ, entitaet_id);
CREATE INDEX idx_audit_log_user ON audit_log(user_id, timestamp DESC);
```

---

## 6.3 Unveränderlicher Audit-Trail (Hash-Chain)

### TODO: Implementierung (C-002)

**Ziel**: Audit-Log manipulationssicher machen (Blockchain-ähnlich)

```sql
-- Migration: 20250119_XXX_immutable_audit_log.sql

-- 1. Spalten hinzufügen
ALTER TABLE audit_log
ADD COLUMN previous_hash TEXT,
ADD COLUMN current_hash TEXT;

-- 2. Hash-Berechnung
CREATE OR REPLACE FUNCTION calculate_audit_hash()
RETURNS TRIGGER AS $$
DECLARE
    v_previous_hash text;
    v_data text;
BEGIN
    -- Letzter Hash abrufen
    SELECT current_hash INTO v_previous_hash
    FROM audit_log
    WHERE tenant_id = NEW.tenant_id
    ORDER BY timestamp DESC
    LIMIT 1;

    -- Aktuellen Hash berechnen (SHA-256)
    v_data := NEW.id::text || NEW.aktion || NEW.timestamp::text || NEW.neuer_wert::text;
    NEW.current_hash := encode(digest(v_data, 'sha256'), 'hex');
    NEW.previous_hash := COALESCE(v_previous_hash, '0');

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- 3. Trigger
CREATE TRIGGER audit_hash_chain
BEFORE INSERT ON audit_log
FOR EACH ROW
EXECUTE FUNCTION calculate_audit_hash();

-- 4. Append-Only Policy
ALTER TABLE audit_log ENABLE ROW LEVEL SECURITY;

CREATE POLICY "audit_log_append_only"
    ON audit_log
    FOR DELETE
    USING (false);  -- DELETE verboten!

CREATE POLICY "audit_log_no_updates"
    ON audit_log
    FOR UPDATE
    USING (false);  -- UPDATE verboten!

CREATE POLICY "audit_log_insert_only"
    ON audit_log
    FOR INSERT
    WITH CHECK (tenant_id = auth.tenant_id());
```

**Validierung**:
```sql
-- Prüfung der Hash-Chain
SELECT
    id,
    timestamp,
    previous_hash,
    current_hash,
    -- Nächster Eintrag sollte current_hash als previous_hash haben
    LEAD(previous_hash) OVER (ORDER BY timestamp) as next_previous_hash,
    current_hash = LEAD(previous_hash) OVER (ORDER BY timestamp) as chain_valid
FROM audit_log
WHERE tenant_id = 'xxx'
ORDER BY timestamp;
```

---

# 7. KONTROLLMECHANISMEN

## 7.1 Automatische Validierungen

### 1. Doppelte Clock-Ins verhindern

**Problem**: User könnte zweimal "kommen" ohne "gehen" klicken.

**Lösung**: Validierungs-Trigger
```sql
CREATE OR REPLACE FUNCTION prevent_double_clockin()
RETURNS TRIGGER AS $$
DECLARE
    v_last_typ text;
BEGIN
    -- Letzter Eintrag des Users
    SELECT typ INTO v_last_typ
    FROM zeiteintrag
    WHERE user_id = NEW.user_id
      AND tenant_id = NEW.tenant_id
    ORDER BY timestamp DESC
    LIMIT 1;

    -- Validierung
    IF NEW.typ = 'kommen' AND v_last_typ = 'kommen' THEN
        RAISE EXCEPTION 'Cannot clock-in twice without clock-out';
    END IF;

    IF NEW.typ = 'gehen' AND v_last_typ = 'gehen' THEN
        RAISE EXCEPTION 'Cannot clock-out twice without clock-in';
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER validate_clockin_state
BEFORE INSERT ON zeiteintrag
FOR EACH ROW
EXECUTE FUNCTION prevent_double_clockin();
```

---

### 2. Lücken-Erkennung (Fehlende Clock-Outs)

**Problem**: User vergisst auszustempeln.

**Lösung**: Query-Function
```sql
CREATE OR REPLACE FUNCTION detect_missing_clockout()
RETURNS TABLE(
    user_id uuid,
    last_clockin timestamptz,
    hours_since numeric
) AS $$
    SELECT
        z.user_id,
        MAX(z.timestamp) as last_clockin,
        EXTRACT(EPOCH FROM (NOW() - MAX(z.timestamp))) / 3600 as hours_since
    FROM zeiteintrag z
    WHERE z.typ = 'kommen'
      AND NOT EXISTS (
          SELECT 1 FROM zeiteintrag z2
          WHERE z2.user_id = z.user_id
            AND z2.typ = 'gehen'
            AND z2.timestamp > z.timestamp
      )
    GROUP BY z.user_id
    HAVING EXTRACT(EPOCH FROM (NOW() - MAX(z.timestamp))) / 3600 > 24;
$$ LANGUAGE sql;

-- Ausführen: SELECT * FROM detect_missing_clockout();
```

---

### 3. Arbeitszeitgrenzen (EU-Richtlinie)

**Problem**: Überschreitung der 48h/Woche (EU 2003/88/EG).

**Lösung**: Validierungs-Function
```sql
CREATE OR REPLACE FUNCTION validate_weekly_hours(
    p_user_id uuid,
    p_week_start date
) RETURNS TABLE(
    week_start date,
    total_hours numeric,
    exceeds_limit boolean
) AS $$
DECLARE
    v_total_hours numeric;
BEGIN
    -- Berechne Wochenstunden
    SELECT SUM(
        EXTRACT(EPOCH FROM (gehen.timestamp - kommen.timestamp)) / 3600
    ) INTO v_total_hours
    FROM zeiteintrag kommen
    JOIN zeiteintrag gehen ON (
        gehen.user_id = kommen.user_id
        AND gehen.typ = 'gehen'
        AND gehen.timestamp > kommen.timestamp
    )
    WHERE kommen.user_id = p_user_id
      AND kommen.typ = 'kommen'
      AND DATE(kommen.timestamp) >= p_week_start
      AND DATE(kommen.timestamp) < p_week_start + INTERVAL '7 days';

    RETURN QUERY SELECT
        p_week_start,
        COALESCE(v_total_hours, 0),
        COALESCE(v_total_hours, 0) > 48;
END;
$$ LANGUAGE plpgsql;
```

---

### 4. Plausibilitätsprüfung

**Szenarien**:
- ❌ Arbeitszeit >24h (unmöglich)
- ❌ Pausen <5 Minuten (zu kurz)
- ❌ >20 Clock-Ins/Tag (verdächtig)

**Lösung**: Constraints + Warnings
```sql
-- Constraint: Arbeitszeit ≤24h
ALTER TABLE zeiteintrag
ADD CONSTRAINT plausible_working_hours
CHECK (
    typ != 'gehen' OR
    timestamp - LAG(timestamp) OVER (PARTITION BY user_id ORDER BY timestamp) <= INTERVAL '24 hours'
);

-- Warning bei >10 Clock-Ins/Tag
CREATE OR REPLACE FUNCTION warn_excessive_clockins()
RETURNS TRIGGER AS $$
DECLARE
    v_count integer;
BEGIN
    -- Anzahl Clock-Ins heute
    SELECT COUNT(*) INTO v_count
    FROM zeiteintrag
    WHERE user_id = NEW.user_id
      AND DATE(timestamp) = CURRENT_DATE
      AND typ IN ('kommen', 'gehen');

    IF v_count > 10 THEN
        RAISE WARNING 'User % has % clock-ins today (suspicious!)',
                      NEW.user_id, v_count;
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
```

---

## 7.2 Manuelle Kontrollen

### Monatliche Arbeitszeitreports

**Verantwortlich**: Personalabteilung
**Turnus**: Monatlich (1. Werktag des Folgemonats)

**Checkliste**:
- [ ] Export aller Zeiteinträge des Vormonats
- [ ] Prüfung auf Lücken (fehlende Clock-Outs)
- [ ] Prüfung auf Überstunden (>48h/Woche)
- [ ] Prüfung auf Anomalien (>10h/Tag)
- [ ] Abgleich mit Urlaubsanträgen
- [ ] DATEV-Export für Lohnabrechnung

**Tool**: Admin-Dashboard → "Monatliche Auswertung"

---

### Admin-Dashboard (Violations)

**Features**:
- **Lücken-Übersicht**: Alle fehlenden Clock-Outs
- **Überstunden-Warnings**: User mit >48h/Woche
- **Anomalien**: Ungewöhnliche Muster (z.B. Clock-In um 03:00 Uhr)
- **Audit-Log-Viewer**: Filterbar nach User, Datum, Aktion

---

### Anomalie-Alerts

**Automatische Email-Benachrichtigung** (optional):
- User hat >12h/Tag gearbeitet
- User hat vergessen auszustempeln (>24h Clock-In)
- >20 Clock-Ins an einem Tag
- GPS-Tracking ohne Consent versucht

---

# 8. ANHÄNGE

## 8.1 Anhang A: Rollen & Berechtigungen
**Datei**: `/docs/compliance/anhaenge/rollen_berechtigungen.md`

## 8.2 Anhang B: Datenschutzmaßnahmen (TOM)
**Datei**: `/docs/compliance/anhaenge/datenschutz_massnahmen.md`

## 8.3 Anhang C: Schulungskonzept
**Datei**: `/docs/compliance/anhaenge/schulungskonzept.md`

## 8.4 Anhang D: Flowcharts
- `/docs/compliance/flowcharts/zeiterfassung_prozess.md`
- `/docs/compliance/flowcharts/aenderungsprozess.md`
- `/docs/compliance/flowcharts/genehmigungs_workflow.md`

## 8.5 Anhang E: Datenbank-Schema (ERD)
**Generiert aus**: `/supabase/migrations/20250116_001_initial_schema.sql`

## 8.6 Anhang F: API-Dokumentation
**OpenAPI Spec**: http://localhost:8000/api/v1/docs

## 8.7 Anhang G: Prüfungs-Checkliste
**Datei**: `/docs/compliance/PRUEFUNGS_CHECKLISTE.md`

---

# FREIGABE-VERMERK

**Dieses Dokument muss vor Produktivbetrieb freigegeben werden durch**:

| **Rolle** | **Name** | **Datum** | **Unterschrift** |
|-----------|----------|-----------|------------------|
| **Geschäftsführung** | [Name eintragen] | [Datum] | [Unterschrift] |
| **Datenschutzbeauftragter** | [Name eintragen] | [Datum] | [Unterschrift] |
| **IT-Leitung** | [Name eintragen] | [Datum] | [Unterschrift] |
| **Compliance-Beauftragter** | [Name eintragen] | [Datum] | [Unterschrift] |

---

**Ende der Verfahrensdokumentation**

**Nächste Revision**: 2026-11-19 (jährlich oder bei wesentlichen Änderungen)
