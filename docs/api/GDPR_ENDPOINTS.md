# GDPR/DSGVO API Endpoints

## �bersicht

Diese API-Endpoints implementieren das **Auskunftsrecht nach Art. 15 DSGVO** und erm�glichen Mitarbeitern den vollst�ndigen Export ihrer gespeicherten Personendaten.

**Rechtsgrundlage**: DSGVO Art. 15 (Auskunftsrecht der betroffenen Person)

**Bu�geld bei Nichteinhaltung**: Bis zu 20 Mio. EUR oder 4% des Jahresumsatzes

---

## Endpoints

### 1. Vollst�ndiger Datenexport

#### `GET /api/v1/gdpr/export-my-data`

Exportiert **ALLE** Personendaten des aktuellen Users in JSON, CSV oder PDF Format.

**Authentifizierung**: JWT Token erforderlich

**Query Parameter**:
- `format` (optional): Export-Format (`json`, `csv`, `pdf`)
  - Default: `json`
- `date_from` (optional): Start-Datum f�r Zeiteintr�ge-Filter (ISO 8601)
- `date_to` (optional): End-Datum f�r Zeiteintr�ge-Filter (ISO 8601)

**Rate Limiting**: 30 Requests/Minute (Export ist rechenintensiv)

**Exportierte Daten**:

| Kategorie | Datenquelle | Inhalt |
|-----------|-------------|--------|
| **Stammdaten** | `mitarbeiter` Tabelle | Name, Vorname, Email, Personalnummer, Rolle, Kolonne, Telefon, created_at, updated_at |
| **Zeiterfassung** | `zeiteintrag` Tabelle | ALLE Zeiteintr�ge (Kommen/Gehen/Pausen), Timestamps, Notizen, GPS-Daten (falls consent gegeben) |
| **Antr�ge** | `antrag` Tabelle | Alle Urlaubs-/Krankheitsantr�ge, Status, Genehmigungen, Ablehnungsgr�nde |
| **Arbeitszeitkonto** | `arbeitszeitkonto` Tabelle | Monatliche Soll/Ist-Stunden, �berstunden, Urlaubs-/Krankheitstage |
| **Audit-Log** | `audit_log` Tabelle | Alle User-Aktionen (nur eigene Eintr�ge), IP-Adressen, User-Agent |
| **GPS-Consent** | `gps_consent` Tabelle | GPS-Einwilligungshistorie, Zwecke, Widerrufe |

**Export-Formate**:

##### JSON Export
```json
{
  "export_timestamp": "2025-11-19T12:00:00Z",
  "export_format": "json",
  "user_id": "123e4567-e89b-12d3-a456-426614174000",
  "tenant_id": "789e0123-e89b-12d3-a456-426614174000",
  "stammdaten": {
    "user_id": "...",
    "vorname": "Max",
    "nachname": "Mustermann",
    "email": "max.mustermann@example.com",
    "rolle": "mitarbeiter",
    ...
  },
  "zeiterfassung": [
    {
      "id": "...",
      "timestamp": "2025-11-19T08:00:00Z",
      "typ": "kommen",
      "notiz": "Arbeitsbeginn",
      ...
    }
  ],
  "antraege": [...],
  "arbeitszeitkonto": [...],
  "audit_log": [...],
  "gps_consents": [...],
  "total_time_entries": 1234,
  "total_leave_requests": 45,
  "total_audit_entries": 567,
  "data_retention_info": {
    "zeiterfassung": "10 Jahre (HGB �257)",
    ...
  },
  "legal_basis": {
    "zeiterfassung": "Art. 6 Abs. 1 lit. b DSGVO",
    ...
  }
}
```

##### CSV Export
```csv
Kategorie;Datum/Zeit;Typ;Details;Zusatzinfo
Zeiterfassung;2025-11-19T08:00:00Z;kommen;Arbeitsbeginn;Auftrag: Projekt A
Antrag;2025-11-15T09:00:00Z;urlaub;2025-12-20 - 2025-12-31;Status: genehmigt, Tage: 10
```

##### PDF Export
Strukturiertes PDF-Dokument mit:
- Deckblatt (Datum, Format)
- Stammdaten-Tabelle
- Zeiterfassungs-�bersicht
- Antr�ge-Zusammenfassung
- Arbeitszeitkonto-Statistik
- DSGVO-Informationen (Rechte, Aufbewahrungsfristen)

**Response Headers**:
```
Content-Type: application/json | text/csv | application/pdf
Content-Disposition: attachment; filename=gdpr-export-{user_id}-{date}.{ext}
X-Export-Format: json | csv | pdf
X-Export-Date: 2025-11-19T12:00:00Z
```

**Beispiele**:

```bash
# JSON Export (vollst�ndig)
curl -X GET "https://api.timestamps.de/api/v1/gdpr/export-my-data?format=json" \
  -H "Authorization: Bearer {JWT_TOKEN}" \
  -o my-data.json

# CSV Export (Excel-kompatibel)
curl -X GET "https://api.timestamps.de/api/v1/gdpr/export-my-data?format=csv" \
  -H "Authorization: Bearer {JWT_TOKEN}" \
  -o my-data.csv

# PDF Export (Human-readable)
curl -X GET "https://api.timestamps.de/api/v1/gdpr/export-my-data?format=pdf" \
  -H "Authorization: Bearer {JWT_TOKEN}" \
  -o my-data.pdf

# JSON Export mit Datumsfilter (nur 2024)
curl -X GET "https://api.timestamps.de/api/v1/gdpr/export-my-data?format=json&date_from=2024-01-01T00:00:00Z&date_to=2024-12-31T23:59:59Z" \
  -H "Authorization: Bearer {JWT_TOKEN}" \
  -o my-data-2024.json
```

**Error Responses**:

| Status Code | Bedeutung | Reason |
|-------------|-----------|--------|
| `200 OK` | Export erfolgreich | Download bereit |
| `401 Unauthorized` | Nicht authentifiziert | JWT Token fehlt/ung�ltig |
| `422 Unprocessable Entity` | Ung�ltiger Format-Parameter | Format muss `json`, `csv` oder `pdf` sein |
| `429 Too Many Requests` | Rate Limit erreicht | Max 30 Requests/Minute |
| `500 Internal Server Error` | Export fehlgeschlagen | Technischer Fehler (siehe Logs) |

---

### 2. Selektiver Datenexport

#### `GET /api/v1/gdpr/export-my-data/custom`

Exportiert **ausgew�hlte Datenkategorien** (selektiver Export).

**Authentifizierung**: JWT Token erforderlich

**Query Parameter**:
- `format` (optional): Export-Format (`json`, `csv`, `pdf`)
- `categories` (optional): Komma-getrennte Liste von Kategorien
  - Erlaubte Werte: `stammdaten`, `zeiterfassung`, `antraege`, `arbeitszeitkonto`, `audit_log`, `gps_consent`
  - Default: Alle Kategorien
- `date_from` (optional): Start-Datum Filter
- `date_to` (optional): End-Datum Filter

**Beispiele**:

```bash
# Nur Stammdaten und Zeiterfassung
curl -X GET "https://api.timestamps.de/api/v1/gdpr/export-my-data/custom?format=json&categories=stammdaten,zeiterfassung" \
  -H "Authorization: Bearer {JWT_TOKEN}"

# Nur Antr�ge als CSV
curl -X GET "https://api.timestamps.de/api/v1/gdpr/export-my-data/custom?format=csv&categories=antraege" \
  -H "Authorization: Bearer {JWT_TOKEN}"
```

**Error Responses**:

| Status Code | Bedeutung |
|-------------|-----------|
| `400 Bad Request` | Ung�ltige Kategorie angegeben |
| `401 Unauthorized` | Nicht authentifiziert |
| `429 Too Many Requests` | Rate Limit erreicht |

---

### 3. Datennutzungsinformationen

#### `GET /api/v1/gdpr/data-usage-info`

Informiert User �ber gespeicherte Daten und deren Verwendung (DSGVO Art. 13/14 - Informationspflicht).

**Authentifizierung**: JWT Token erforderlich

**Rate Limiting**: 60 Requests/Minute

**Response**:

```json
{
  "categories": [
    {
      "name": "Stammdaten",
      "data": "Name, Email, Telefon, Personalnummer, Rolle",
      "purpose": "Verwaltung des Arbeitsverh�ltnisses",
      "legal_basis": "Art. 6 Abs. 1 lit. b DSGVO (Vertragserf�llung)"
    },
    {
      "name": "Zeiterfassung",
      "data": "Arbeitszeiteintr�ge (Kommen/Gehen/Pausen)",
      "purpose": "Arbeitszeiterfassung gem�� ArbZG",
      "legal_basis": "Art. 6 Abs. 1 lit. c DSGVO (Rechtliche Verpflichtung)"
    },
    ...
  ],
  "retention_periods": {
    "zeiterfassung": "10 Jahre (HGB �257 - Buchhaltungsrelevant)",
    "antraege": "10 Jahre (HGB �257 - Buchhaltungsrelevant)",
    "stammdaten": "Bis Beendigung des Arbeitsverh�ltnisses + 10 Jahre",
    "audit_log": "3 Jahre (DSGVO Rechenschaftspflicht)",
    "gps_daten": "10 Jahre (Auto-Delete nach Ablauf)"
  },
  "recipients": [
    "Arbeitgeber (Gesch�ftsf�hrung)",
    "Personalverwaltung",
    "Lohnbuchhaltung (extern)",
    "IT-Administration",
    "Keine Weitergabe an Dritte au�er rechtlicher Verpflichtung"
  ],
  "rights": [
    "Recht auf Auskunft (Art. 15 DSGVO)",
    "Recht auf Berichtigung (Art. 16 DSGVO)",
    "Recht auf L�schung (Art. 17 DSGVO) - Eingeschr�nkt durch HGB �257",
    "Recht auf Einschr�nkung der Verarbeitung (Art. 18 DSGVO)",
    "Recht auf Daten�bertragbarkeit (Art. 20 DSGVO)",
    "Widerspruchsrecht (Art. 21 DSGVO)",
    "Beschwerderecht bei Aufsichtsbeh�rde (Art. 77 DSGVO)"
  ],
  "contact": {
    "name": "Datenschutzbeauftragter",
    "email": "noreply@example.com",
    "phone": "+49 XXX XXXXXXX",
    "address": "Musterstra�e 1, 12345 Musterstadt"
  },
  "last_updated": "2025-11-19T12:00:00Z"
}
```

**Beispiel**:

```bash
curl -X GET "https://api.timestamps.de/api/v1/gdpr/data-usage-info" \
  -H "Authorization: Bearer {JWT_TOKEN}"
```

---

### 4. Daten�bersicht (Summary)

#### `GET /api/v1/gdpr/my-data-summary`

Gibt eine schnelle �bersicht �ber gespeicherte Daten (ohne vollst�ndigen Export).

**Authentifizierung**: JWT Token erforderlich

**Rate Limiting**: 60 Requests/Minute

**Use Case**: Dashboard-Anzeige, schnelle Statistik ohne rechenintensiven Export

**Response**:

```json
{
  "user_id": "123e4567-e89b-12d3-a456-426614174000",
  "tenant_id": "789e0123-e89b-12d3-a456-426614174000",
  "statistics": {
    "total_time_entries": 1234,
    "total_leave_requests": 45,
    "total_audit_entries": 567
  },
  "personal_data": {
    "vorname": "Max",
    "nachname": "Mustermann",
    "email": "max.mustermann@example.com",
    "rolle": "mitarbeiter"
  },
  "current_overtime": 23.5,
  "gps_consent_active": true,
  "data_retention_periods": {
    "zeiterfassung": "10 Jahre (HGB �257)",
    ...
  }
}
```

**Beispiel**:

```bash
curl -X GET "https://api.timestamps.de/api/v1/gdpr/my-data-summary" \
  -H "Authorization: Bearer {JWT_TOKEN}"
```

---

### 5. Health Check

#### `GET /api/v1/gdpr/health`

Health Check f�r GDPR Export Service.

**Authentifizierung**: Nicht erforderlich (�ffentlich)

**Response**:

```json
{
  "status": "healthy",
  "service": "GDPR Export Service",
  "timestamp": "2025-11-19T12:00:00Z"
}
```

---

## Security & Compliance

### 1. Authentifizierung

- **Erforderlich**: JWT Bearer Token in Authorization Header
- **Format**: `Authorization: Bearer {JWT_TOKEN}`
- **G�ltigkeit**: Token muss g�ltig und nicht abgelaufen sein
- **User Context**: Token enth�lt `user_id` und `tenant_id`

### 2. Autorisierung

- **RLS Policies**: PostgreSQL 16 Row-Level Security stellt sicher, dass User **NUR eigene Daten** exportieren k�nnen
- **Tenant Isolation**: Queries sind automatisch auf `tenant_id` gefiltert
- **Kein Admin-Zugriff**: Admins k�nnen NICHT die Daten anderer User exportieren (ohne deren Token)

### 3. Rate Limiting

| Endpoint | Limit | Grund |
|----------|-------|-------|
| `/export-my-data` | 30 Requests/Minute | Export ist rechenintensiv (DB-Queries, PDF-Generierung) |
| `/export-my-data/custom` | 30 Requests/Minute | Selektiver Export ebenfalls teuer |
| `/data-usage-info` | 60 Requests/Minute | Lightweight, nur Metadaten |
| `/my-data-summary` | 60 Requests/Minute | Lightweight, aggregierte Daten |

**Rate Limit Response**:
```json
{
  "detail": "Too many requests. Please try again later."
}
```

### 4. Audit Logging

Alle GDPR-Export-Requests werden im Audit-Log protokolliert:

```json
{
  "action": "gdpr_export_requested",
  "user_id": "...",
  "tenant_id": "...",
  "timestamp": "2025-11-19T12:00:00Z",
  "ip_address": "198.51.100.10",
  "user_agent": "Mozilla/5.0...",
  "details": {
    "format": "json",
    "categories": "all",
    "file_size": 123456
  }
}
```

### 5. Datenschutz

- **Kein Caching**: Exports werden NICHT gecached (sensible Daten!)
- **Keine Speicherung**: Exports werden on-the-fly generiert und NICHT auf Server gespeichert
- **Verschl�sselung**: HTTPS/TLS erforderlich (keine HTTP-Verbindungen)
- **Download-Headers**: `Content-Disposition: attachment` (sofortiger Download)

---

## DSGVO Compliance

### Artikel 15 DSGVO - Auskunftsrecht

**Betroffene Person hat das Recht**:
1.  Best�tigung, ob Daten verarbeitet werden (`/data-usage-info`)
2.  Auskunft �ber gespeicherte Daten (`/export-my-data`)
3.  Kopie der Daten in strukturiertem Format (`/export-my-data?format=json|csv`)
4.  Information �ber Verarbeitungszweck (`/data-usage-info`)
5.  Information �ber Empf�nger (`/data-usage-info`)
6.  Information �ber Speicherdauer (`/data-usage-info`)
7.  Information �ber Rechte (`/data-usage-info`)

**Erf�llungsfrist**: Unverz�glich, sp�testens innerhalb **1 Monat**

### Artikel 20 DSGVO - Daten�bertragbarkeit

-  JSON-Format: Maschinenlesbar, strukturiert
-  CSV-Format: Interoperabel, Excel-kompatibel
-  Vollst�ndiger Export: Alle Personendaten inklusive

### Artikel 5 Abs. 2 DSGVO - Rechenschaftspflicht

-  Audit-Logging: Alle Exports protokolliert
-  Dokumentation: Diese API-Dokumentation
-  Transparenz: Klare Informationen �ber Datenverarbeitung

---

## Aufbewahrungsfristen (HGB �257 & DSGVO)

| Kategorie | Aufbewahrungsfrist | Rechtsgrundlage |
|-----------|-------------------|-----------------|
| Zeiterfassungsdaten | 10 Jahre | HGB �257 (Buchhaltung) |
| Urlaubsantr�ge | 10 Jahre | HGB �257 (Buchhaltung) |
| Arbeitszeitkonto | 10 Jahre | HGB �257 (Buchhaltung) |
| Stammdaten | Bis Vertragsende + 10 Jahre | HGB �257 |
| GPS-Daten | 10 Jahre (Auto-Delete) | HGB �257 + DSGVO Art. 5 |
| Audit-Log | 3 Jahre | DSGVO Rechenschaftspflicht |

**WICHTIG**: L�schung nach Art. 17 DSGVO ist eingeschr�nkt durch HGB �257!

---

## Technische Details

### Abh�ngigkeiten

```txt
# requirements.txt
fastapi==0.108.0
PostgreSQL 16==2.3.0
reportlab==4.0.7  # PDF-Generierung
structlog==24.1.0  # Logging
slowapi==0.1.9     # Rate Limiting
```

### Dateien

```
backend/
   app/
      routers/
         gdpr.py                 # GDPR Router (Endpoints)
      services/
         gdpr_export.py          # Export Service (Logik)
      models/
         gdpr_schemas.py         # Pydantic Schemas
      core/
          auth.py                 # JWT Auth
          rate_limits.py          # Rate Limiting Config
   tests/
       integration/
           test_gdpr_export.py     # Integration Tests
```

### Performance

- **JSON Export**: ~200-500ms (1000 Zeiteintr�ge)
- **CSV Export**: ~300-600ms (1000 Zeiteintr�ge)
- **PDF Export**: ~1-2s (ReportLab Generierung)

**Empfehlung**: F�r gro�e Datens�tze (>10.000 Zeiteintr�ge) sollte Export asynchron erfolgen (Job Queue).

---

## FAQ

### Kann ich nur bestimmte Zeitr�ume exportieren?

Ja! Nutze die `date_from` und `date_to` Parameter:

```bash
curl -X GET "https://api.timestamps.de/api/v1/gdpr/export-my-data?format=json&date_from=2024-01-01T00:00:00Z&date_to=2024-12-31T23:59:59Z" \
  -H "Authorization: Bearer {JWT_TOKEN}"
```

### Kann ich nur bestimmte Kategorien exportieren?

Ja! Nutze den `/export-my-data/custom` Endpoint:

```bash
curl -X GET "https://api.timestamps.de/api/v1/gdpr/export-my-data/custom?categories=stammdaten,zeiterfassung" \
  -H "Authorization: Bearer {JWT_TOKEN}"
```

### Warum gibt es ein Rate Limit?

Datenexport ist rechenintensiv:
- Komplexe DB-Queries �ber mehrere Tabellen
- PDF-Generierung (ReportLab)
- Gro�e Datenmengen (z.B. 10.000 Zeiteintr�ge)

Rate Limit sch�tzt die API vor �berlastung.

### Werden meine Daten auf dem Server gespeichert?

**Nein!** Exports werden on-the-fly generiert und direkt als Download zur�ckgegeben. **Keine Server-seitige Speicherung**.

### Kann mein Chef meine Daten exportieren?

**Nein!** Nur Sie selbst k�nnen Ihre Daten exportieren (mit Ihrem JWT Token). Admins haben **keinen Zugriff** auf den GDPR-Export anderer User.

### Wie lange dauert ein Export?

- **JSON/CSV**: 200-600ms (1000 Zeiteintr�ge)
- **PDF**: 1-2s (ReportLab Generierung)

Bei sehr gro�en Datens�tzen (>10.000 Zeiteintr�ge) kann es l�nger dauern.

### Was ist der Unterschied zwischen `/export-my-data` und `/my-data-summary`?

- **`/export-my-data`**: Vollst�ndiger Export **aller** Daten (rechenintensiv)
- **`/my-data-summary`**: Schnelle Statistik ohne vollst�ndige Daten (lightweight)

Nutze `/my-data-summary` f�r Dashboard-Anzeigen, `/export-my-data` f�r vollst�ndigen DSGVO-Export.

---

## Support

Bei Fragen oder Problemen:

- **Email**: noreply@example.com
- **Dokumentation**: https://docs.timestamps.de/gdpr
- **API Docs**: https://api.timestamps.de/api/v1/docs

---

**Last Updated**: 2025-11-19
**Version**: 1.0.0
**Author**: TimeStamps Development Team
