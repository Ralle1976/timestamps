# DSGVO-konforme Löschung & Pseudonymisierung

## Rechtliche Grundlagen

### Art. 17 DSGVO - Recht auf Löschung ("Recht auf Vergessenwerden")

Betroffene Personen haben das Recht, die Löschung ihrer personenbezogenen Daten zu verlangen, wenn:

1. Die Daten für die Zwecke nicht mehr erforderlich sind
2. Die Einwilligung widerrufen wurde
3. Die Daten unrechtmäßig verarbeitet wurden
4. Eine rechtliche Verpflichtung zur Löschung besteht

### HGB §257 - Aufbewahrungspflicht für Buchungsunterlagen

**PROBLEM**: Arbeitgeber haben eine **10-Jahres-Aufbewahrungspflicht** für:
- Buchungsbelege
- Arbeitszeiten
- Lohnabrechnungen
- Geschäftsunterlagen

**KONFLIKT**: Art. 17 DSGVO (Löschung) vs. HGB §257 (Aufbewahrung)

### Lösung: Pseudonymisierung

**Pseudonymisierung** (Art. 4 Nr. 5 DSGVO):
> Verarbeitung personenbezogener Daten in einer Weise, dass die Daten ohne Hinzuziehung zusätzlicher Informationen nicht mehr einer spezifischen Person zugeordnet werden können.

**Vorteil**:
- ✅ Erfüllt Art. 17 DSGVO (personenbezogene Daten entfernt)
- ✅ Erfüllt HGB §257 (Geschäftsdaten bleiben erhalten)
- ✅ Minimiert Risiko bei Datenpannen
- ✅ Reduziert Bußgeldrisiko

---

## Ablauf des Löschprozesses

### 1. User stellt Löschantrag (Art. 17 DSGVO)

**Endpoint**: `POST /api/v1/gdpr/request-deletion`

**Request**:
```json
{
  "reason": "Ich möchte meine Daten löschen lassen gemäß Art. 17 DSGVO."
}
```

**Response**:
```json
{
  "id": "123e4567-e89b-12d3-a456-426614174000",
  "status": "pending",
  "user_id": "user-uuid",
  "tenant_id": "tenant-uuid",
  "requested_at": "2025-01-19T10:30:00Z",
  "requested_reason": "Ich möchte meine Daten löschen lassen..."
}
```

**System-Aktionen**:
1. Löschantrag wird in `deletion_requests` Tabelle gespeichert
2. Status: `pending`
3. Email-Bestätigung an User (siehe Templates)
4. Email-Benachrichtigung an Admin/Kolonnenführer

---

### 2. Admin prüft Löschantrag

**Wartezeit**: Max. **30 Tage** (Art. 12(3) DSGVO)

**Admin-Prüfung**:
```
✅ Ist die HGB-Aufbewahrungsfrist erfüllt?
   - Zeiteinträge älter als 10 Jahre? → Ja → Genehmigen
   - Zeiteinträge jünger als 10 Jahre? → Nein → Ablehnen

✅ Gibt es laufende Verfahren/Streitigkeiten?
   - Ja → Ablehnen (Art. 17(3)(e) DSGVO)
   - Nein → Genehmigen

✅ Gibt es andere rechtliche Verpflichtungen?
   - Ja → Ablehnen mit Begründung
   - Nein → Genehmigen
```

**Admin kann Löschanträge abrufen**:

**Endpoint**: `GET /api/v1/gdpr/deletion-requests`

**Response**:
```json
{
  "total": 5,
  "requests": [
    {
      "id": "request-uuid",
      "user_email": "max.mustermann@firma.de",
      "user_name": "Max Mustermann",
      "requested_at": "2025-01-19T10:30:00Z",
      "requested_reason": "...",
      "status": "pending",
      "days_pending": 5
    }
  ]
}
```

---

### 3a. Admin genehmigt Löschung → Pseudonymisierung

**Endpoint**: `POST /api/v1/gdpr/execute-deletion/{request_id}`

**Request**:
```json
{
  "approved": true,
  "reason": "HGB-Aufbewahrungspflicht erfüllt. Alle Zeiteinträge älter als 10 Jahre."
}
```

**System führt Pseudonymisierung aus**:

#### 3a.1 Mitarbeiter-Tabelle

**Vorher**:
```sql
id: 123e4567-e89b-12d3-a456-426614174000
email: max.mustermann@firma.de
name: Max Mustermann
vorname: Max
nachname: Mustermann
personalnummer: 12345
telefon: +49 123 456789
is_active: true
```

**Nachher** (pseudonymisiert):
```sql
id: 123e4567-e89b-12d3-a456-426614174000  ← BLEIBT
email: gelöscht_123e4567-e89b-12d3-a456-426614174000@anonymisiert.local
name: Gelöschter Mitarbeiter 123e4567-e89b-12d3-a456-426614174000
vorname: Gelöscht
nachname: Anonymisiert
personalnummer: NULL
telefon: NULL
is_active: false  ← WICHTIG: User kann sich nicht mehr einloggen
```

#### 3a.2 Zeiteintrag-Tabelle

**Vorher**:
```sql
id: zeiteintrag-uuid
user_id: 123e4567-...  ← BLEIBT (für HGB §257)
timestamp: 2024-06-15 08:00:00  ← BLEIBT (HGB §257)
timestamp_gerundet: 2024-06-15 08:00:00  ← BLEIBT (HGB §257)
typ: kommen
auftrag_id: auftrag-uuid  ← BLEIBT (HGB §257)
kolonne_id: kolonne-uuid  ← BLEIBT (HGB §257)
notiz: "Baustelle Musterstraße, Fundament gegossen"
gps_lat: 51.5074
gps_lng: -0.1278
gps_consent: true
gps_zweck: "Arbeitszeitnachweis"
device_info: "Mozilla/5.0 Chrome/120.0 Android 13"
```

**Nachher** (pseudonymisiert):
```sql
id: zeiteintrag-uuid  ← BLEIBT
user_id: 123e4567-...  ← BLEIBT (für HGB §257)
timestamp: 2024-06-15 08:00:00  ← BLEIBT (HGB §257)
timestamp_gerundet: 2024-06-15 08:00:00  ← BLEIBT (HGB §257)
typ: kommen  ← BLEIBT (HGB §257)
auftrag_id: auftrag-uuid  ← BLEIBT (HGB §257)
kolonne_id: kolonne-uuid  ← BLEIBT (HGB §257)
notiz: NULL  ← GELÖSCHT
gps_lat: NULL  ← GELÖSCHT
gps_lng: NULL  ← GELÖSCHT
gps_consent: false
gps_zweck: NULL  ← GELÖSCHT
device_info: NULL  ← GELÖSCHT
```

**Ergebnis**:
- ✅ Zeitstempel bleiben erhalten (HGB §257)
- ✅ Auftrags-/Kolonnenzuordnung bleibt (HGB §257)
- ✅ Personenbezogene Daten entfernt (Art. 17 DSGVO)

#### 3a.3 Antrag-Tabelle

**Vorher**:
```sql
grund: "Hochzeit meiner Schwester am 15.06.2024 in München"
```

**Nachher**:
```sql
grund: "Gelöscht nach DSGVO Art. 17"
```

#### 3a.4 Audit-Log

**WICHTIG**: Audit-Log wird **NICHT** gelöscht!

**Gründe**:
- Forensische Beweise
- Manipulationsschutz
- Rechtliche Nachweispflicht
- GoBD-Compliance

**Lösung**: Audit-Log wird nach **10 Jahren** pseudonymisiert (separater Prozess).

---

### 3b. Admin lehnt Löschung ab

**Endpoint**: `POST /api/v1/gdpr/reject-deletion/{request_id}`

**Request**:
```json
{
  "approved": false,
  "reason": "HGB §257 Aufbewahrungspflicht noch nicht erfüllt. Zeiteinträge aus 2020 müssen bis 2030 aufbewahrt werden."
}
```

**PFLICHT**: Begründung ist **verpflichtend** (Art. 17(3) DSGVO)!

**System-Aktionen**:
1. Status: `rejected`
2. Email an User mit Begründung
3. Information über Rechte (Beschwerde bei Aufsichtsbehörde)

---

## Fristen & SLAs

| Aktion | Frist | Rechtsgrundlage |
|--------|-------|-----------------|
| **Bearbeitung Löschantrag** | **30 Tage** | Art. 12(3) DSGVO |
| **Verlängerung (komplex)** | +60 Tage (max. 90 Tage) | Art. 12(3) DSGVO |
| **Aufbewahrung Zeiteinträge** | **10 Jahre** | HGB §257 |
| **Aufbewahrung Audit-Log** | **10 Jahre** | GoBD |

**Monitoring**:
- Löschanträge älter als 30 Tage werden als `overdue` markiert
- Admin-Dashboard zeigt Warnung
- Automatische Email-Erinnerung an Admin

---

## Was wird gelöscht/behalten?

### ✅ Wird pseudonymisiert/gelöscht (Art. 17 DSGVO)

| Tabelle | Feld | Aktion |
|---------|------|--------|
| `mitarbeiter` | `email` | Pseudonymisiert: `gelöscht_<UUID>@anonymisiert.local` |
| `mitarbeiter` | `name` | Pseudonymisiert: `Gelöschter Mitarbeiter <UUID>` |
| `mitarbeiter` | `vorname` | → `Gelöscht` |
| `mitarbeiter` | `nachname` | → `Anonymisiert` |
| `mitarbeiter` | `personalnummer` | → `NULL` |
| `mitarbeiter` | `telefon` | → `NULL` |
| `mitarbeiter` | `is_active` | → `false` (User kann sich nicht mehr einloggen) |
| `zeiteintrag` | `notiz` | → `NULL` |
| `zeiteintrag` | `gps_lat` | → `NULL` |
| `zeiteintrag` | `gps_lng` | → `NULL` |
| `zeiteintrag` | `gps_zweck` | → `NULL` |
| `zeiteintrag` | `device_info` | → `NULL` |
| `antrag` | `grund` | → `"Gelöscht nach DSGVO Art. 17"` |

### 🔒 Bleibt erhalten (HGB §257)

| Tabelle | Feld | Grund |
|---------|------|-------|
| `zeiteintrag` | `timestamp` | 10-Jahres-Pflicht (HGB §257) |
| `zeiteintrag` | `timestamp_gerundet` | 10-Jahres-Pflicht (HGB §257) |
| `zeiteintrag` | `typ` | 10-Jahres-Pflicht (HGB §257) |
| `zeiteintrag` | `auftrag_id` | 10-Jahres-Pflicht (HGB §257) |
| `zeiteintrag` | `kolonne_id` | 10-Jahres-Pflicht (HGB §257) |
| `antrag` | `von_datum` | 10-Jahres-Pflicht (HGB §257) |
| `antrag` | `bis_datum` | 10-Jahres-Pflicht (HGB §257) |
| `antrag` | `typ` | 10-Jahres-Pflicht (HGB §257) |
| `audit_log` | **ALLE Felder** | Forensische Beweise (GoBD) |

---

## Bußgeldrisiko

### Bei fehlendem Löschrecht (Art. 17 DSGVO)

**Bußgeld**: Bis zu **20 Mio. EUR** oder **4% des weltweiten Jahresumsatzes**

**Beispiele**:
- Google: 50 Mio. EUR (CNIL, Frankreich, 2019)
- WhatsApp: 225 Mio. EUR (DPC, Irland, 2021)

### Bei fehlender Aufbewahrung (HGB §257)

**Bußgeld**: Bis zu **25.000 EUR** (§ 334 HGB)

**Risiken**:
- Verlust Betriebsprüfungen
- Schätzung durch Finanzamt
- Steuernachzahlungen

---

## Email-Benachrichtigungen

### 1. Löschantrag erhalten (User)

**Betreff**: TimeStamps - Bestätigung Ihres Löschantrags

**Inhalt**:
```
Sehr geehrte/r [Name],

Ihr Löschantrag wurde erfolgreich eingereicht.

Antragsnummer: [Request-ID]
Eingereicht am: [Datum]
Begründung: [Reason]

Bearbeitungszeit: Max. 30 Tage (Art. 12(3) DSGVO)

Sie erhalten eine Email, sobald Ihr Antrag bearbeitet wurde.

Mit freundlichen Grüßen
Ihr TimeStamps Team
```

### 2. Löschantrag genehmigt (User)

**Betreff**: TimeStamps - Ihr Löschantrag wurde genehmigt

**Inhalt**:
```
Sehr geehrte/r [Name],

Ihr Löschantrag wurde genehmigt und ausgeführt.

Antragsnummer: [Request-ID]
Genehmigt am: [Datum]
Ausgeführt am: [Datum]

Ihre personenbezogenen Daten wurden pseudonymisiert:
✅ Email, Name, Telefon entfernt
✅ GPS-Daten, Notizen gelöscht
ℹ️  Zeitstempel bleiben erhalten (HGB §257 - 10 Jahre)

Sie können sich nicht mehr bei TimeStamps einloggen.

Ihre Rechte:
- Beschwerde bei Aufsichtsbehörde
- Kontakt: [Datenschutzbeauftragter]

Mit freundlichen Grüßen
Ihr TimeStamps Team
```

### 3. Löschantrag abgelehnt (User)

**Betreff**: TimeStamps - Ihr Löschantrag wurde abgelehnt

**Inhalt**:
```
Sehr geehrte/r [Name],

Ihr Löschantrag wurde abgelehnt.

Antragsnummer: [Request-ID]
Abgelehnt am: [Datum]

Begründung:
[Admin Reason]

Rechtliche Grundlage:
Art. 17(3) DSGVO - Aufbewahrungspflicht nach HGB §257

Ihre Rechte:
✅ Beschwerde bei Aufsichtsbehörde
   Bundesbeauftragter für Datenschutz (BfDI)
   www.bfdi.bund.de

✅ Erneuter Antrag möglich nach Ablauf der Aufbewahrungsfrist

Kontakt Datenschutzbeauftragter:
[Email/Telefon]

Mit freundlichen Grüßen
Ihr TimeStamps Team
```

### 4. Löschantrag eingegangen (Admin)

**Betreff**: TimeStamps - Neuer Löschantrag zur Prüfung

**Inhalt**:
```
Neuer Löschantrag eingegangen!

User: [Name] ([Email])
Antragsnummer: [Request-ID]
Eingereicht am: [Datum]
Begründung: [Reason]

Bearbeitungsfrist: 30 Tage (bis [Datum])

Bitte prüfen:
✅ HGB-Aufbewahrungspflicht erfüllt?
✅ Laufende Verfahren?
✅ Andere rechtliche Verpflichtungen?

→ Antrag bearbeiten: [Link zum Admin-Dashboard]
```

---

## API-Dokumentation

### POST `/api/v1/gdpr/request-deletion`

**Beschreibung**: User stellt Löschantrag

**Authentication**: JWT (User)

**Request**:
```json
{
  "reason": "string (min 10, max 1000 chars)"
}
```

**Response** (201 Created):
```json
{
  "id": "uuid",
  "status": "pending",
  "user_id": "uuid",
  "tenant_id": "uuid",
  "requested_at": "datetime",
  "requested_reason": "string"
}
```

**Rate Limit**: 30 requests/minute

---

### POST `/api/v1/gdpr/execute-deletion/{request_id}`

**Beschreibung**: Admin genehmigt/lehnt Löschung ab

**Authentication**: JWT (Admin/Kolonnenführer)

**Request**:
```json
{
  "approved": true,
  "reason": "string (optional if approved, required if rejected)"
}
```

**Response** (200 OK):
```json
{
  "user_id": "uuid",
  "pseudonymized_at": "datetime",
  "tables_affected": ["mitarbeiter", "zeiteintrag", "antrag"],
  "records_modified": {
    "mitarbeiter": 1,
    "zeiteintrag": 42,
    "antrag": 3
  }
}
```

**Rate Limit**: 30 requests/minute

---

### GET `/api/v1/gdpr/deletion-requests`

**Beschreibung**: Liste aller Löschanträge

**Authentication**: JWT (Admin/Kolonnenführer)

**Query Parameters**:
- `status_filter`: `pending` | `approved` | `rejected`
- `limit`: 1-1000 (default: 100)
- `offset`: Pagination offset

**Response** (200 OK):
```json
{
  "total": 5,
  "requests": [
    {
      "id": "uuid",
      "user_id": "uuid",
      "user_email": "string",
      "user_name": "string",
      "requested_at": "datetime",
      "requested_reason": "string",
      "status": "pending",
      "admin_id": "uuid (nullable)",
      "admin_email": "string (nullable)",
      "admin_decision_at": "datetime (nullable)",
      "executed_at": "datetime (nullable)"
    }
  ]
}
```

**Rate Limit**: 100 requests/minute

---

## Datenbank-Schema

### Tabelle: `deletion_requests`

```sql
CREATE TABLE deletion_requests (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    user_id UUID NOT NULL,
    requested_at TIMESTAMPTZ NOT NULL,
    requested_reason TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('pending', 'approved', 'rejected')),
    admin_id UUID,
    admin_decision_at TIMESTAMPTZ,
    admin_decision_reason TEXT,
    executed_at TIMESTAMPTZ
);
```

### Funktion: `pseudonymize_user()`

```sql
CREATE FUNCTION pseudonymize_user(p_user_id UUID, p_tenant_id UUID)
RETURNS TABLE (table_name TEXT, records_modified INTEGER);
```

**Führt aus**:
1. Pseudonymisiert `mitarbeiter`
2. Löscht personenbezogene Daten in `zeiteintrag`
3. Löscht `grund` in `antrag`
4. Erstellt Audit-Log Eintrag

---

## Compliance-Checkliste

### ✅ DSGVO Art. 17 - Recht auf Löschung

- [x] User kann Löschantrag stellen
- [x] Bestätigung innerhalb 30 Tage
- [x] Begründung bei Ablehnung (Art. 17(3))
- [x] Information über Rechte (Beschwerde)
- [x] Löschung/Pseudonymisierung dokumentiert

### ✅ HGB §257 - Aufbewahrungspflicht

- [x] Zeitstempel bleiben 10 Jahre erhalten
- [x] Geschäftsdaten (Aufträge, Kolonnen) bleiben erhalten
- [x] Pseudonymisierung statt vollständiger Löschung

### ✅ GoBD - Unveränderbarkeit

- [x] Audit-Log bleibt erhalten
- [x] Manipulationsschutz (Hash-Chain)
- [x] Forensische Nachvollziehbarkeit

### ✅ Security

- [x] Admin-Genehmigung erforderlich
- [x] Rate Limiting
- [x] Tenant-Isolation
- [x] Audit-Logging
- [x] XSS-Sanitization

---

## Kontakt & Support

**Datenschutzbeauftragter**:
- Email: datenschutz@zeitralle.de
- Telefon: +49 (0) 123 456789

**Aufsichtsbehörde**:
- Bundesbeauftragter für Datenschutz und Informationsfreiheit (BfDI)
- Website: www.bfdi.bund.de
- Email: poststelle@bfdi.bund.de

---

## Version & Änderungshistorie

| Version | Datum | Änderung |
|---------|-------|----------|
| 1.0 | 2025-01-19 | Initiale Version |

---

**Autor**: Ralle
**Datum**: 2025-01-19
**Status**: ✅ Produktionsbereit
