# PRÜFUNGS-CHECKLISTE

**Vorbereitung für Betriebsprüfung (Finanzamt, Arbeitsinspektion, Datenschutzbehörde)**

---

## Dokumenteninformationen

| **Attribut** | **Wert** |
|--------------|----------|
| **Dokumenttitel** | Prüfungs-Checkliste TimeStamps |
| **Version** | 1.0 |
| **Datum** | 2025-11-19 |
| **Zweck** | Vorbereitung auf behördliche Prüfungen |
| **Verantwortlich** | Geschäftsführung + Steuerberater + DSB |

---

## Inhaltsverzeichnis

1. [Was Prüfer sehen wollen](#1-was-pr%C3%BCfer-sehen-wollen)
2. [Wo finden Prüfer es](#2-wo-finden-pr%C3%BCfer-es)
3. [Musterfragen & Antworten](#3-musterfragen--antworten)
4. [Dokumente bereitstellen](#4-dokumente-bereitstellen)
5. [Systemdemo vorbereiten](#5-systemdemo-vorbereiten)

---

# 1. WAS PRÜFER SEHEN WOLLEN

## 1.1 Betriebsprüfung (Finanzamt)

### GoBD-Compliance Checkliste

- [ ] **Verfahrensdokumentation vorhanden**
  - Wo: `/docs/compliance/VERFAHRENSDOKUMENTATION.md`
  - Status: Genehmigt durch Geschäftsführung
  - Version: 1.0

- [ ] **Nachvollziehbarkeit**
  - Audit-Log-Tabelle aktiv: Ja
  - Alle Änderungen geloggt: Ja
  - Alt-Wert/Neu-Wert gespeichert: Ja

- [ ] **Nachprüfbarkeit**
  - Datenbankschema dokumentiert: Ja
  - API-Dokumentation verfügbar: http://localhost:8000/docs
  - Prüfpfad-Export möglich: CSV/JSON

- [ ] **Unveränderbarkeit**
  - Server-Timestamp erzwungen: Ja (Trigger)
  - Rundung server-seitig: Ja
  - Audit-Log immutable: ⚠️ TODO (C-002)

- [ ] **Vollständigkeit**
  - Alle Zeiteinträge erfasst: Ja
  - Lücken-Erkennung: ⚠️ TODO (C-005)
  - Auto-Vervollständigung: ⚠️ TODO

- [ ] **Richtigkeit**
  - Rundung mathematisch korrekt: Ja (Unit-Tests)
  - Server-Zeit verhindert Manipulation: Ja
  - Arbeitszeitvalidierung: ⚠️ TODO (C-009)

- [ ] **Zeitgerechte Buchung**
  - Real-time Clock-In/Out: Ja
  - Edit-Window ≤ 2 Tage: ⚠️ Aktuell 7 Tage (TODO)
  - is_manual Flag: Ja

- [ ] **Ordnung**
  - Strukturierte Datenbank: Ja (PostgreSQL 3NF)
  - Indices vorhanden: Ja
  - Archivierungsstrategie: ⚠️ TODO (C-007)

- [ ] **Aufbewahrungsfrist (10 Jahre)**
  - Backup-Policy vorhanden: Ja
  - Backups getestet: ⚠️ TODO (C-008)
  - Archivierungsprozess: ⚠️ TODO (C-007)

**KRITISCH**: Ohne Verfahrensdokumentation droht **Verwerfung der Buchführung** (§158 AO)!

---

## 1.2 Arbeitsinspektion (Gewerbeaufsicht)

### EU-Arbeitszeitrichtlinie 2003/88/EG Checkliste

- [ ] **Systematische Arbeitszeiterfassung** (EuGH C-55/18)
  - Clock-In/Out-System vorhanden: Ja
  - Objektive Erfassung (Server-Zeit): Ja
  - Zugänglichkeit für Mitarbeiter: Ja

- [ ] **Höchstarbeitszeiten**
  - Max. 48h/Woche-Validierung: ⚠️ TODO (C-009)
  - Max. 8h/Tag-Warning: ⚠️ TODO (C-013)
  - Überstunden-Tracking: Ja (arbeitszeitkonto)

- [ ] **Ruhezeiten**
  - Min. 11h Ruhezeit/Tag-Check: ⚠️ TODO
  - Min. 24h Ruhezeit/Woche: ⚠️ TODO
  - Pausen-Tracking: Ja

- [ ] **Pausenpflicht**
  - Auto-Pause nach 6h: ⚠️ TODO (C-014)
  - Pause-Validierung (min 5 Min): Ja (Constraint)

- [ ] **Reports**
  - Monatliche Arbeitszeitreports: ⚠️ TODO (C-012)
  - Wöchentliche Überstunden-Übersicht: ⚠️ TODO
  - Jahresübersicht: ⚠️ TODO

**KRITISCH**: Fehlende Arbeitszeitvalidierung → **Bußgeld bis 30.000 EUR** (ArbZG §22)!

---

## 1.3 Datenschutzbehörde (DSGVO-Prüfung)

### DSGVO-Compliance Checkliste

- [ ] **Rechtsgrundlage (Art. 6 DSGVO)**
  - Zeiteinträge: Art. 6 Abs. 1 lit. b (Vertrag)
  - GPS-Tracking: Art. 6 Abs. 1 lit. a (Einwilligung)
  - Dokumentiert: Ja (Verfahrensdokumentation)

- [ ] **Informationspflichten (Art. 13-14 DSGVO)**
  - Datenschutzerklärung vorhanden: ⚠️ TODO (C-010)
  - Transparenz-Informationen: ⚠️ TODO
  - Betroffenenrechte dokumentiert: Ja (Verfahrensdokumentation)

- [ ] **Auskunftsrecht (Art. 15 DSGVO)**
  - Datenexport-Funktion: ⚠️ TODO (C-003)
  - Format: JSON/CSV

- [ ] **Berichtigungsrecht (Art. 16 DSGVO)**
  - Update-Endpoints vorhanden: Ja
  - Audit-Logging aktiv: Ja

- [ ] **Löschrecht (Art. 17 DSGVO)**
  - Pseudonymisierung: ⚠️ TODO (C-004)
  - Löschfunktion: ⚠️ TODO
  - HGB §257 berücksichtigt: Ja (Zeiteinträge bleiben 10 Jahre)

- [ ] **Datenportabilität (Art. 20 DSGVO)**
  - CSV-Export: ⚠️ TODO (C-011)
  - JSON-Export: ⚠️ TODO (C-003)

- [ ] **Privacy by Design (Art. 25 DSGVO)**
  - RLS-Isolation: Ja
  - Minimale Datenerfassung: Ja
  - GPS nur mit Consent: Ja (Constraint)

- [ ] **Sicherheit (Art. 32 DSGVO)**
  - TOM-Dokument vorhanden: Ja (Anhang B)
  - Verschlüsselung in Transit (HTTPS): Ja
  - Verschlüsselung at Rest: Ja (Supabase AES-256)
  - Multi-Tenant Isolation: Ja (RLS)

- [ ] **Datenschutz-Folgenabschätzung (Art. 35 DSGVO)**
  - DSFA durchgeführt: ⚠️ TODO (C-020)
  - Risikobewertung: ⚠️ TODO

**KRITISCH**: DSGVO-Verstöße → **Bußgeld bis 20 Mio. EUR oder 4% Jahresumsatz** (Art. 83 DSGVO)!

---

# 2. WO FINDEN PRÜFER ES?

## 2.1 Dokumentation

| **Dokument** | **Pfad** | **Zweck** |
|--------------|----------|-----------|
| **Verfahrensdokumentation** | `/docs/compliance/VERFAHRENSDOKUMENTATION.md` | GoBD-Hauptdokument |
| **Compliance-Report** | `/docs/compliance/GOBD_EU_COMPLIANCE_REPORT.md` | Analyse-Bericht |
| **TOM-Dokument** | `/docs/compliance/anhaenge/datenschutz_massnahmen.md` | DSGVO Art. 32 |
| **Rollen & Berechtigungen** | `/docs/compliance/anhaenge/rollen_berechtigungen.md` | Zugriffskontrolle |
| **Schulungskonzept** | `/docs/compliance/anhaenge/schulungskonzept.md` | Mitarbeiter-Schulungen |
| **Flowcharts** | `/docs/compliance/flowcharts/` | Prozess-Visualisierung |
| **Prüfungs-Checkliste** | `/docs/compliance/PRUEFUNGS_CHECKLISTE.md` | Dieses Dokument |

---

## 2.2 Technische Dokumentation

| **Dokument** | **Pfad/URL** | **Zweck** |
|--------------|--------------|-----------|
| **Datenbankschema** | `/supabase/migrations/20250116_001_initial_schema.sql` | Tabellenstruktur |
| **RLS Policies** | `/supabase/migrations/20250116_002_rls_policies.sql` | Sicherheitsrichtlinien |
| **Security Fixes** | `/supabase/migrations/20250119_003_security_fixes_CORRECTED.sql` | Sicherheits-Fixes |
| **API-Dokumentation** | http://localhost:8000/api/v1/docs | OpenAPI Spec (Swagger) |
| **README** | `/README.md` | Projekt-Übersicht |

---

## 2.3 Code & Tests

| **Komponente** | **Pfad** | **Zweck** |
|----------------|----------|-----------|
| **Rundungslogik** | `/backend/app/utils/rundung.py` | Zeitrundung (KRITISCH!) |
| **Zeiterfassung-Router** | `/backend/app/routers/zeiterfassung.py` | Clock-In/Out-Logik |
| **Auth-Middleware** | `/backend/app/core/auth.py` | JWT-Validierung |
| **Rate Limiting** | `/backend/app/core/rate_limits.py` | Missbrauchsschutz |
| **Security-Tests** | `/backend/tests/security/` | Sicherheitstests |

---

## 2.4 Audit-Logs (Live-Daten)

### Datenbank-Query
```sql
-- Audit-Logs der letzten 30 Tage
SELECT
    id,
    aktion,
    entitaet_typ,
    user_id,
    alt_wert,
    neuer_wert,
    timestamp
FROM audit_log
WHERE tenant_id = '[TENANT-ID]'
  AND timestamp >= NOW() - INTERVAL '30 days'
ORDER BY timestamp DESC
LIMIT 100;
```

**Export**: CSV via Admin-Dashboard

---

## 2.5 Backup-Nachweise

| **Backup-Typ** | **Speicherort** | **Nachweis** |
|----------------|-----------------|--------------|
| **Täglich** | Supabase Backup Storage | Screenshot Supabase Console |
| **Monatlich** | S3 Glacier | `aws s3 ls s3://zeitralle-backups/monthly/` |
| **Jährlich** | Offline Storage + S3 Deep Archive | Physisches Medium + S3-Log |
| **Restore-Tests** | `/docs/operations/RESTORE_TESTS.md` | Protokoll (quartalsweise) |

---

# 3. MUSTERFRAGEN & ANTWORTEN

## 3.1 Betriebsprüfung (Finanzamt)

### Frage 1: "Haben Sie eine Verfahrensdokumentation?"
**Antwort**:
> Ja, die Verfahrensdokumentation liegt vor und wurde am [Datum] durch die Geschäftsführung genehmigt.
> - **Pfad**: `/docs/compliance/VERFAHRENSDOKUMENTATION.md`
> - **Version**: 1.0
> - **Umfang**: 70+ Seiten (organisatorisch, prozessual, technisch)
> - **Anhänge**: Flowcharts, Rollen & Berechtigungen, TOM, Schulungskonzept

**Nachweis bereitstellen**: PDF-Ausdruck + digitale Version (USB-Stick)

---

### Frage 2: "Wie stellen Sie sicher, dass Zeiteinträge nicht nachträglich manipuliert werden?"
**Antwort**:
> Wir verwenden mehrere Schutzmaßnahmen:
> 1. **Server-Timestamp**: Die Zeitstempel werden ausschließlich server-seitig erzeugt. Der Client kann die Zeit nicht manipulieren (Datenbank-Trigger `enforce_server_timestamp_and_round`).
> 2. **Immutable Timestamp**: Der Zeitstempel kann nachträglich nicht geändert werden (Backend-Validierung).
> 3. **Audit-Log**: Jede Änderung (z.B. Notiz-Bearbeitung) wird im Audit-Log protokolliert mit Alt-Wert und Neu-Wert.
> 4. **Edit-Window**: Mitarbeiter können nur 7 Tage rückwirkend Notizen bearbeiten (nicht den Zeitstempel).

**Nachweis bereitstellen**:
- SQL-Trigger: `/supabase/migrations/20250119_003_security_fixes_CORRECTED.sql`
- Audit-Log-Beispiel: CSV-Export mit Änderungsprotokoll

---

### Frage 3: "Welche Rundungsregel verwenden Sie und wie ist sie dokumentiert?"
**Antwort**:
> Wir verwenden mathematische Rundung auf 5 Minuten:
> - **Regel**: Bei ≥ 50% der Rundungsschrittzeit (2:30) wird aufgerundet, sonst abgerundet.
> - **Beispiel**: 07:02:30 → 07:00:00 (abgerundet), 07:02:31 → 07:05:00 (aufgerundet).
> - **Konfigurierbar**: Tenant-Settings erlauben keine/5/15/30 Minuten Rundung.
> - **Dokumentiert**: Verfahrensdokumentation Kapitel 3.2 + Code-Kommentare.
> - **Getestet**: Unit-Tests vorhanden (`/backend/tests/unit/test_rundung.py`).

**Nachweis bereitstellen**:
- Rundungslogik: `/backend/app/utils/rundung.py`
- Unit-Tests: Test-Report (pytest)
- Audit-Log: Beispiele mit Original- und gerundeter Zeit

---

### Frage 4: "Wo bewahren Sie die Daten auf und wie lange?"
**Antwort**:
> - **Speicherort**: PostgreSQL-Datenbank bei Supabase (EU-Central, Frankfurt)
> - **Aufbewahrungsfrist**: 10 Jahre gemäß HGB §257
> - **Backup-Strategie**:
>   - Täglich (30 Tage Retention)
>   - Monatlich (12 Monate)
>   - Jährlich (10 Jahre, verschlüsselt)
> - **Archivierung**: Nach 1 Jahr werden Daten in Archive-Schema verschoben (TODO: C-007).
> - **Löschung**: Nach 10 Jahren automatische Löschung via Cronjob.

**Nachweis bereitstellen**:
- Backup-Policy: Verfahrensdokumentation Kapitel 5
- Supabase-Screenshot: Backup-Konfiguration
- S3-Log: Monatliche/Jährliche Backups

---

### Frage 5: "Können Sie mir einen Prüfpfad zeigen?"
**Antwort**:
> Ja, wir können für jeden Mitarbeiter einen vollständigen Prüfpfad exportieren:
> - **Format**: CSV oder JSON
> - **Inhalt**: Alle Zeiteinträge mit Original- und gerundeter Zeit, Änderungen, Audit-Log
> - **Filterbar**: Nach Zeitraum, Mitarbeiter, Aktion

**Nachweis bereitstellen**:
- CSV-Export: Beispiel-Mitarbeiter (1 Monat)
- Audit-Log-Query: SQL-Statement
- Live-Demo: Admin-Dashboard → Export-Funktion

---

## 3.2 Arbeitsinspektion

### Frage 6: "Wie erfassen Sie die Arbeitszeit Ihrer Mitarbeiter?"
**Antwort**:
> Wir verwenden ein webbasiertes Zeiterfassungssystem (TimeStamps):
> - **Methode**: Clock-In/Out via Progressive Web App (PWA) auf Smartphone/PC
> - **Objektiv**: Server-kontrollierte Zeitstempel (keine Client-Manipulation)
> - **Systematisch**: Alle Mitarbeiter erfassen lückenlos Kommen/Gehen/Pausen
> - **Zugänglich**: Mitarbeiter können eigene Zeiten jederzeit einsehen
> - **Rechtsgrundlage**: EuGH-Urteil C-55/18

**Nachweis bereitstellen**:
- Verfahrensdokumentation Kapitel 2.1
- Live-Demo: Clock-In/Out durchführen
- Beispiel-Report: Monatsübersicht Mitarbeiter

---

### Frage 7: "Wie stellen Sie sicher, dass die 48-Stunden-Woche eingehalten wird?"
**Antwort**:
> Aktuell:
> - ⚠️ **Automatische Validierung fehlt noch** (TODO: C-009)
> - ✅ **Arbeitszeitkonto-Tabelle** vorhanden (zeigt Überstunden)
> - ✅ **Monatliche manuelle Prüfung** durch Personalabteilung

> Geplant:
> - Automatische Warnungen bei >48h/Woche
> - Compliance-Dashboard mit Violations
> - Alerts an Admin bei Überschreitung

**Nachweis bereitstellen**:
- Arbeitszeitkonto-Report: SQL-Query
- Compliance-Report: Punkt C-009 (TODO)
- Roadmap: Phase 1 Plan

---

### Frage 8: "Werden Pausen erfasst?"
**Antwort**:
> Ja:
> - **Erfassung**: Pause Start/Ende via App
> - **Validierung**: Pausen müssen mindestens 5 Minuten dauern (DB-Constraint)
> - **Pausenpflicht**: Bei >6h Arbeitszeit sollte Pause gemacht werden (Warnung in App, TODO: C-014)

**Nachweis bereitstellen**:
- Beispiel-Zeiteinträge: Mit Pausen
- SQL-Constraint: `pause_minimum_duration`

---

## 3.3 Datenschutzbehörde

### Frage 9: "Welche Rechtsgrundlage haben Sie für die Verarbeitung personenbezogener Daten?"
**Antwort**:
> - **Zeiteinträge**: Art. 6 Abs. 1 lit. b DSGVO (Erforderlich zur Vertragserfüllung - Lohnabrechnung)
> - **GPS-Tracking**: Art. 6 Abs. 1 lit. a DSGVO (Einwilligung des Betroffenen)
> - **Audit-Logs**: Art. 6 Abs. 1 lit. f DSGVO (Berechtigtes Interesse - Sicherheit, Compliance)

**Nachweis bereitstellen**:
- Verfahrensdokumentation Kapitel 4.1
- GPS-Consent-Formular: Screenshot
- Datenschutzerklärung (TODO: C-010)

---

### Frage 10: "Wie erfüllen Sie das Auskunftsrecht (Art. 15 DSGVO)?"
**Antwort**:
> ⚠️ **Aktuell**: Manueller Export durch Admin (auf Anfrage)
> ✅ **Geplant**: Self-Service Datenexport-Funktion (TODO: C-003)
> - **Format**: JSON und CSV
> - **Inhalt**: Alle personenbezogenen Daten (Zeiteinträge, Anträge, GPS-Daten, Audit-Log)
> - **Endpunkt**: `/gdpr/export-my-data`

**Nachweis bereitstellen**:
- Compliance-Report: C-003 (TODO)
- Beispiel-Export: JSON-Datei (Muster)

---

### Frage 11: "Wie erfüllen Sie das Löschrecht (Art. 17 DSGVO)?"
**Antwort**:
> Herausforderung: Zeiteinträge müssen 10 Jahre aufbewahrt werden (HGB §257).
>
> Lösung: **Pseudonymisierung statt Löschung**
> - **Personendaten**: Gelöscht (Name, Email, Telefon → anonymisiert)
> - **Zeiteinträge**: Bleiben erhalten (nur User-ID bleibt, verweist auf anonymisierten Mitarbeiter)
> - **GPS-Daten**: Sofort gelöscht
> - **Nach 10 Jahren**: Vollständige Löschung

> ⚠️ **Aktuell**: Manuell durch Admin
> ✅ **Geplant**: Self-Service Löschfunktion (TODO: C-004)

**Nachweis bereitstellen**:
- Verfahrensdokumentation Kapitel 4.1
- SQL-Script: Pseudonymisierung
- Compliance-Report: C-004 (TODO)

---

### Frage 12: "Haben Sie eine Datenschutz-Folgenabschätzung (DSFA) durchgeführt?"
**Antwort**:
> ⚠️ **Aktuell**: Noch nicht durchgeführt (TODO: C-020)
> ✅ **Geplant**: DSFA vor Production-Launch

> **Risikoeinschätzung** (Vorläufig):
> - **Risiko**: MEDIUM (GPS-Tracking, Überwachung von Arbeitszeit)
> - **Maßnahmen**: GPS nur mit Consent, RLS-Isolation, Verschlüsselung
> - **Betroffene**: Mitarbeiter

**Nachweis bereitstellen**:
- Compliance-Report: C-020 (TODO)
- Vorläufige Risikobewertung: GOBD_EU_COMPLIANCE_REPORT.md Kapitel 4

---

# 4. DOKUMENTE BEREITSTELLEN

## 4.1 Prüfungsmappe erstellen

### Ordnerstruktur
```
Prüfungsmappe_TimeStamps/
├── 01_Verfahrensdokumentation/
│   ├── VERFAHRENSDOKUMENTATION.pdf
│   ├── Flowcharts/
│   │   ├── zeiterfassung_prozess.pdf
│   │   ├── aenderungsprozess.pdf
│   │   └── genehmigungs_workflow.pdf
│   └── Anhaenge/
│       ├── rollen_berechtigungen.pdf
│       ├── datenschutz_massnahmen.pdf
│       └── schulungskonzept.pdf
├── 02_Compliance_Berichte/
│   ├── GOBD_EU_COMPLIANCE_REPORT.pdf
│   └── PRUEFUNGS_CHECKLISTE.pdf
├── 03_Technische_Dokumentation/
│   ├── Datenbankschema.pdf
│   ├── API_Dokumentation.pdf
│   └── Security_Audit.pdf
├── 04_Nachweise/
│   ├── Backup_Konfiguration.pdf
│   ├── Schulungsnachweise.xlsx
│   └── Wiederherstellungstests.pdf
├── 05_Beispieldaten/
│   ├── Audit_Log_Beispiel.csv
│   ├── Zeiteintraege_Mustermann.csv
│   └── DSGVO_Export_Muster.json
└── 06_Freigaben/
    ├── Verfahrensdoku_Freigabe_GF.pdf
    └── Datenschutzkonzept_Freigabe_DSB.pdf
```

---

## 4.2 Checkliste: Prüfungsmappe komplett

- [ ] **01 Verfahrensdokumentation**:
  - [ ] VERFAHRENSDOKUMENTATION.pdf (mit Unterschriften)
  - [ ] Flowcharts (3 PDFs)
  - [ ] Anhänge (3 PDFs)

- [ ] **02 Compliance-Berichte**:
  - [ ] GOBD_EU_COMPLIANCE_REPORT.pdf
  - [ ] PRUEFUNGS_CHECKLISTE.pdf (dieses Dokument)

- [ ] **03 Technische Dokumentation**:
  - [ ] Datenbankschema (ERD-Diagramm)
  - [ ] API-Dokumentation (OpenAPI Export)
  - [ ] Security-Audit (falls vorhanden)

- [ ] **04 Nachweise**:
  - [ ] Supabase Backup-Konfiguration (Screenshot)
  - [ ] Schulungsnachweise (Excel)
  - [ ] Wiederherstellungstests (Protokolle)

- [ ] **05 Beispieldaten** (anonymisiert):
  - [ ] Audit-Log-CSV (1 Monat)
  - [ ] Zeiteinträge-CSV (Muster-Mitarbeiter)
  - [ ] DSGVO-Export (JSON-Muster)

- [ ] **06 Freigaben**:
  - [ ] Verfahrensdokumentation (unterschrieben GF)
  - [ ] Datenschutzkonzept (unterschrieben DSB)

---

## 4.3 USB-Stick vorbereiten

### Inhalt
- Komplette Prüfungsmappe (Ordnerstruktur wie oben)
- README.txt (Inhaltsverzeichnis)
- Kontaktdaten (Geschäftsführung, DSB, IT-Administrator)

### Format
- **Dateisystem**: FAT32 (kompatibel)
- **Verschlüsselung**: VeraCrypt (optional, Passwort separat übergeben)

---

# 5. SYSTEMDEMO VORBEREITEN

## 5.1 Live-Demo-Szenario

### Vorbereitung
1. **Demo-Account** erstellen:
   - User: `demo-pruefer@zeitralle.de`
   - Rolle: Administrator (volle Sicht)
   - Tenant: "Demo GmbH"

2. **Test-Daten** anlegen:
   - 5 Mitarbeiter
   - 30 Tage Zeiteinträge
   - Diverse Anträge (genehmigt/abgelehnt)
   - Audit-Log-Einträge

---

### Demo-Ablauf (15 Minuten)

| **Zeit** | **Aktion** | **Zeigen** |
|----------|-----------|------------|
| 0-2 Min | Login | JWT-Authentifizierung |
| 2-5 Min | Clock-In durchführen | Server-Timestamp, Rundung |
| 5-8 Min | Zeiteinträge einsehen | Historie, Audit-Log |
| 8-10 Min | Notiz bearbeiten | Edit-Window, Audit-Log-Eintrag |
| 10-12 Min | Urlaubsantrag genehmigen | Workflow, Benachrichtigung |
| 12-14 Min | Datenexport | CSV-Download |
| 14-15 Min | Audit-Log prüfen | Alt-Wert/Neu-Wert |

---

### Prüfer-Fragen antizipieren

**Frage**: "Kann ich sehen, wer wann was geändert hat?"
**Antwort**: Ja, im Audit-Log.
**Demo**: Audit-Log filtern nach User/Datum → Zeige Änderung mit Alt-Wert/Neu-Wert

**Frage**: "Kann ein Mitarbeiter den Zeitstempel fälschen?"
**Antwort**: Nein, Server überschreibt Client-Zeit.
**Demo**: Backend-Code zeigen (`enforce_server_timestamp_and_round`)

**Frage**: "Was passiert, wenn jemand vergisst auszustempeln?"
**Antwort**: Admin kann manuell nachtragen, mit Begründung im Audit-Log.
**Demo**: Manuellen Eintrag erstellen → Audit-Log zeigen

---

## 5.2 Technische Demo (für IT-Prüfer)

### Datenbankzugriff (Read-Only)

```sql
-- Read-Only User für Prüfer
CREATE USER pruefung_readonly PASSWORD 'secure-password';
GRANT SELECT ON ALL TABLES IN SCHEMA public TO pruefung_readonly;
```

**Verbindung**:
```
Host: db.xxx.supabase.co
Port: 5432
User: pruefung_readonly
Database: postgres
```

---

### Queries für Prüfer

**Query 1: Alle Zeiteinträge eines Mitarbeiters (1 Monat)**
```sql
SELECT
    id,
    typ,
    timestamp,
    timestamp_gerundet,
    EXTRACT(EPOCH FROM (timestamp_gerundet - timestamp)) / 60 as differenz_minuten,
    notiz,
    auftrag_id,
    is_manual
FROM zeiteintrag
WHERE user_id = '[USER-ID]'
  AND DATE(timestamp) BETWEEN '2025-11-01' AND '2025-11-30'
ORDER BY timestamp;
```

**Query 2: Audit-Log (Alle Änderungen)**
```sql
SELECT
    aktion,
    entitaet_typ,
    user_id,
    alt_wert,
    neuer_wert,
    timestamp
FROM audit_log
WHERE tenant_id = '[TENANT-ID]'
  AND timestamp >= '2025-11-01'
ORDER BY timestamp DESC;
```

**Query 3: Arbeitszeitkonto**
```sql
SELECT
    monat,
    soll_stunden,
    ist_stunden,
    überstunden,
    urlaub_stunden,
    krank_stunden
FROM arbeitszeitkonto
WHERE user_id = '[USER-ID]'
ORDER BY monat DESC;
```

---

# 6. ZUSAMMENFASSUNG

## 6.1 Prüfungsbereitschaft-Status

| **Prüfung** | **Bereitschaft** | **Fehlende Komponenten** |
|-------------|------------------|--------------------------|
| **Betriebsprüfung (Finanzamt)** | 🟡 **65%** | - Immutable Audit-Log (C-002)<br/>- Lücken-Erkennung (C-005)<br/>- Archivierung (C-007) |
| **Arbeitsinspektion** | 🟡 **55%** | - 48h/Woche-Validierung (C-009)<br/>- Auto-Pause (C-014)<br/>- Monatliche Reports (C-012) |
| **Datenschutzbehörde** | 🟡 **60%** | - Datenexport (C-003)<br/>- Löschfunktion (C-004)<br/>- Datenschutzerklärung (C-010)<br/>- DSFA (C-020) |

**NICHT PRODUKTIONSBEREIT**: Kritische P0-Features fehlen!

---

## 6.2 Sofortmaßnahmen (vor Prüfung)

### Wenn Prüfung in <1 Woche

1. ✅ **Verfahrensdokumentation finalisieren**
   - Geschäftsführung unterschreiben lassen
   - PDF erstellen und archivieren

2. ✅ **Prüfungsmappe erstellen**
   - Alle Dokumente sammeln
   - USB-Stick vorbereiten

3. ✅ **Demo-Account** einrichten
   - Test-Daten anlegen
   - Demo-Ablauf üben

4. ⚠️ **Kritische TODOs** priorisieren
   - Mindestens: Datenexport (C-003)
   - Optional: Immutable Audit-Log (C-002)

---

### Wenn Prüfung in 1-3 Monaten

5. ✅ **P0-Features implementieren** (siehe Compliance-Report)
   - C-001: Verfahrensdokumentation (DONE!)
   - C-002: Immutable Audit-Log
   - C-003: DSGVO Datenexport
   - C-004: DSGVO Löschung/Pseudonymisierung
   - C-007: Archivierungsprozess
   - C-008: Backup-Tests

6. ✅ **Backup-Tests durchführen**
   - Quartalsweise Wiederherstellung testen
   - Dokumentieren

7. ✅ **Schulungen** durchführen
   - Alle Mitarbeiter geschult
   - Nachweise archivieren

---

## 6.3 Kontakte für Prüfung

| **Rolle** | **Name** | **Email** | **Telefon** |
|-----------|----------|-----------|-------------|
| **Geschäftsführung** | [Name eintragen] | gf@firma.de | +49 XXX |
| **Datenschutzbeauftragter** | [Name eintragen] | dsb@firma.de | +49 XXX |
| **IT-Administrator** | [Name eintragen] | it@firma.de | +49 XXX |
| **Steuerberater** | [Name eintragen] | steuer@example.de | +49 XXX |

---

**Ende Prüfungs-Checkliste**

**Hinweis**: Dieses Dokument sollte regelmäßig aktualisiert werden (nach jedem System-Update, mindestens halbjährlich).
