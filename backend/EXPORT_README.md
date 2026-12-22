# GoBD-konforme Betriebsprüfungs-Exports

## Übersicht

Diese Komponente implementiert GoBD-konforme Export-Funktionalität für Betriebsprüfungen (SV-Prüfung, Lohnsteuerprüfung, FKS-Zoll-Prüfung) mit folgenden Kernmerkmalen:

- **Unveränderbarkeit**: Alle Export-Aktivitäten werden lückenlos protokolliert
- **Prüfsummen**: SHA256-Prüfsummen für Datenintegrität
- **Digitale Signatur**: Optionale digitale Signatur für archivierte Exports
- **Multi-Tenant**: Vollständige Mandantenisolation
- **Audit-Trail**: Vollständige Nachvollziehbarkeit aller Aktionen

## API Endpoints

### Export-Jobs

#### Export-Job erstellen
```http
POST /api/v1/export/jobs
Content-Type: application/json

{
  "export_typ": "SV_PRUEFUNG",
  "zeitraum_von": "2024-01-01T00:00:00Z",
  "zeitraum_bis": "2024-01-31T23:59:59Z",
  "format": "CSV"
}
```

#### Export-Jobs abrufen
```http
GET /api/v1/export/jobs?skip=0&limit=100&export_typ=SV_PRUEFUNG&status=PENDING
```

#### Einzelnen Export-Job abrufen
```http
GET /api/v1/export/jobs/{job_id}
```

#### Export-Job aktualisieren
```http
PATCH /api/v1/export/jobs/{job_id}
Content-Type: application/json

{
  "status": "COMPLETED",
  "datei_pfad": "/exports/sv_pruefung_2024_01.csv",
  "pruefsumme_sha256": "a1b2c3d4e5f6..."
}
```

#### Export-Verarbeitung starten
```http
POST /api/v1/export/jobs/{job_id}/process
```

### Export-Vorlagen

#### Vorlage erstellen
```http
POST /api/v1/export/templates
Content-Type: application/json

{
  "name": "SV-Prüfung Monatsbericht",
  "export_typ": "SV_PRUEFUNG",
  "feldschema": {
    "fields": [
      "mitarbeiter_id",
      "mitarbeiter_name", 
      "datum",
      "arbeitsbeginn",
      "arbeitsende",
      "pause_dauer",
      "gesamt_arbeitszeit",
      "überstunden"
    ]
  },
  "encoding": "UTF-8",
  "trennzeichen": ";",
  "aktiv": true
}
```

#### Vorlagen abrufen
```http
GET /api/v1/export/templates?export_typ=SV_PRUEFUNG&aktiv=true
```

#### Vorlage aktualisieren
```http
PATCH /api/v1/export/templates/{template_id}
Content-Type: application/json

{
  "name": "SV-Prüfung Monatsbericht Aktualisiert",
  "aktiv": true
}
```

### Protokollierung

#### Protokoll-Eintrag erstellen
```http
POST /api/v1/export/protokoll
Content-Type: application/json

{
  "export_job_id": "uuid-hier-einfuegen",
  "aktion": "DATEN_VALIDIERT",
  "details": {
    "validierte_datasets": 150,
    "fehlerhafte_datasets": 2
  }
}
```

### Archivierung

#### Export archivieren
```http
POST /api/v1/export/archive
Content-Type: application/json

{
  "export_job_id": "uuid-hier-einfuegen",
  "archiv_pfad": "/archive/exports/2024/sv_pruefung_01.signiert.csv",
  "signatur": "digitale-signatur-hier",
  "signiert_am": "2024-01-31T12:00:00Z",
  "aufbewahrungsfrist_bis": "2034-01-31T23:59:59Z"
}
```

## Export-Typen

### 1. SV-PRÜFUNG (Sozialversicherung)
Exportiert Daten für Sozialversicherungsprüfungen:
- Mitarbeiter-Stammdaten
- Arbeitszeiten (Beginn, Ende, Pausen)
- Überstunden und Gleitzeit
- Schichtarbeit und Nachtarbeit
- Fehlzeiten (Urlaub, Krankheit)

**Rechtsgrundlagen**: § 28 Abs. 1 SGB IV, § 2 Abs. 2 ArbZG

### 2. LOHNSTEUER (Finanzamt)
Exportiert Daten für Lohnsteuerprüfungen:
- Lohnrelevante Zeitdaten
- Reisezeiten und Bereitschaftszeiten
- Homeoffice-Zeiten
- Dienstwagen-Nutzung
- Geldwerte Vorteile

**Rechtsgrundlagen**: § 41 EStG, § 108 AO, § 147 AO

### 3. FKS-ZOLL (Schwarzarbeit)
Exportiert Daten für Zoll- und FKS-Prüfungen:
- Beschäftigungsnachweise
- Mindestlohnnachweise
- Leiharbeitszeiten
- Grenzüberschreitende Dienstleistungen
- Ausweis- und Vertragsnachweise

**Rechtsgrundlagen**: § 2 SchwarzArbG, § 16 MiLoG, § 3 AÜG

## Datenformate

### CSV-Export
- **Encoding**: UTF-8 (konfigurierbar)
- **Trennzeichen**: Semikolon (konfigurierbar)
- **Zeilenende**: LF (Unix-Standard)
- **Header**: Automatisch generiert

### XML-Export
- **Schema**: Validierbares XML-Schema
- **Encoding**: UTF-8
- **Struktur**: Hierarchisch nach Mitarbeitern und Zeiträumen

## GoBD-Konformität

### Unveränderbarkeit
- Alle Aktionen werden protokolliert
- SHA256-Prüfsummen für alle Export-Dateien
- Digitale Signaturen für Langzeitarchivierung
- Audit-Trail für vollständige Nachvollziehbarkeit

### Datenvollständigkeit
- Vollständige Exporte aller relevanten Daten
- Validierung vor jedem Export
- Fehlerbehandlung und -protokollierung
- Versionsverwaltung

### Maschinelle Lesbarkeit
- Standardisierte Formate (CSV, XML)
- Dokumentierte Feldschemas
- Keine proprietären Formate
- Automatisierte Validierung

## Verwendung

### 1. Export-Job erstellen
```python
from app.services.export_service import ExportService
from app.schemas.export import ExportJobCreate

export_service = ExportService(db_session)
export_data = ExportJobCreate(
    export_typ="SV_PRUEFUNG",
    zeitraum_von=datetime(2024, 1, 1),
    zeitraum_bis=datetime(2024, 1, 31),
    format="CSV"
)

job = export_service.create_export_job(
    export_data=export_data,
    tenant_id=current_user.tenant_id,
    user_id=current_user.id
)
```

### 2. Export verarbeiten
```python
# Starte asynchrone Verarbeitung
background_tasks.add_task(
    process_export_job,
    job_id=job.id,
    tenant_id=current_user.tenant_id
)

# Oder synchron verarbeiten
export_data = export_service.generate_export_data(
    tenant_id=current_user.tenant_id,
    export_typ="SV_PRUEFUNG",
    zeitraum_von=job.zeitraum_von,
    zeitraum_bis=job.zeitraum_bis
)
```

### 3. Export archivieren
```python
archiv_data = ArchivierterExportCreate(
    export_job_id=job.id,
    archiv_pfad="/archive/export_2024_01.signiert.csv",
    signatur="digitale_signatur",
    signiert_am=datetime.now(timezone.utc),
    aufbewahrungsfrist_bis=datetime(2034, 1, 31, tzinfo=timezone.utc)
)

archiv = export_service.archive_export(archiv_data)
```

## Konfiguration

### Umgebungsvariablen
```bash
# Export-Konfiguration
EXPORT_FILE_PATH=/app/exports
EXPORT_ARCHIVE_PATH=/app/archive
EXPORT_MAX_FILE_SIZE=100MB
EXPORT_CLEANUP_DAYS=90

# Signatur-Konfiguration
EXPORT_ENABLE_SIGNATURE=true
EXPORT_SIGNATURE_PROVIDER=local
EXPORT_SIGNATURE_CERT_PATH=/certs/export.pem

# Aufbewahrungsfristen (in Jahren)
EXPORT_RETENTION_SV=10
EXPORT_RETENTION_LOHNSTEUER=10
EXPORT_RETENTION_FKS=10
```

### Tenant-spezifische Einstellungen
- Maximale Export-Dateigröße
- Standard-Encoding
- Standard-Trennzeichen
- Aufbewahrungsfristen
- Signatur-Anforderungen

## Sicherheit

### Zugriffskontrolle
- Rollenbasierte Zugriffsrechte
- Mandantenisolation
- Audit-Logging aller Zugriffe

### Datenschutz
- Keine Speicherung von Passwörtern
- Verschlüsselung sensibler Daten
- Löschkonzepte nach DSGVO

### Integrität
- SHA256-Prüfsummen
- Digitale Signaturen
- Versionsverwaltung
- Manipulationsschutz

## Monitoring

### Metriken
- Anzahl Export-Requests
- Erfolgs-/Fehlerraten
- Durchschnittliche Verarbeitungszeit
- Auslastung des Export-Systems

### Alerts
- Export-Fehler
- Integritätsverletzungen
- Kapazitätsgrenzen
- Sicherheitsvorfälle

## Troubleshooting

### Häufige Probleme

#### Export-Job hängt im Status "PROCESSING"
- Überprüfen der Background-Task-Queue
- Logs auf Fehler untersuchen
- Job manuell auf "FAILED" setzen und neu starten

#### Prüfsumme stimmt nicht überein
- Datei auf Manipulation prüfen
- Export erneut durchführen
- Audit-Logs untersuchen

#### Speicherplatz voll
- Alte Export-Dateien aufräumen
- Archivierungsstrategie anpassen
- Kapazität erhöhen

### Support
- Logs unter `/logs/export.log`
- Monitoring-Dashboard verfügbar
- Support-Ticket über Admin-Interface

## Weiterentwicklung

### Geplante Features
- XRechnungs-konforme XML-Exports
- Automatisierte Export-Schedules
- Integration mit ELSTER
- Blockchain-basierte Signatur

### Performance-Optimierung
- Parallelverarbeitung großer Exports
- Caching von Export-Vorlagen
- Streaming für große Datensätze
- Datenbank-Optimierung