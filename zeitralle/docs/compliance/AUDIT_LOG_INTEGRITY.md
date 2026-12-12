# Audit Log Integrity - Unveränderlicher Audit-Log mit Hash-Chain

## Übersicht

TimeStamps implementiert ein **unveränderliches Audit-Log-System** basierend auf dem **Blockchain-Prinzip**. Damit werden unterstützt:

- **Manipulationserkennung**: Nachträgliches Ändern/Löschen wird erkannt (Content-Änderung, Mittel-Kettenbruch); Trunkierung des Kettenendes via Backup-Chain-Anker
- **Nachvollziehbarkeit**: Jede Zustandsänderung inkl. Ausgangszustand (alt_wert, seit Hash-Version 2)
- **GoBD/DSGVO-Unterstützung**: Unveränderbarkeit, Authentizität, Integrität — die Hash-Chain ist eine technische Beweisunterlage, **keine** Garantie "gerichtsfest" oder "erfüllt alle forensischen Anforderungen"
- **Grenzen, ehrlich benannt**: Ein Superuser kann RLS umgehen; wer die Kette **konsistent neu schreibt**, hinterlässt keinen Chain-Break — dagegen schützt nur der externe Backup-Anker. HMAC wurde bewusst NICHT implementiert (App-User ist Superuser/Owner — der Key wäre am selben Ort lesbar, Security-Theater).

## Hash-Versionen (Migration 20250119_006 → b2c1d0e5f4a3, 2026-11-23)

| | v1 (`hash_version=1`, Legacy-Rows) | v2 (`hash_version=2`, neue Rows) |
|---|---|---|
| Framing | `'\|'`-Verkettung (nicht injektiv: Delimiter in Werten → Kollisionen) | kanonisches JSON (`jsonb_build_object`, injektiv) |
| Felder | tenant, aktion, typ, id, user, **neuer_wert**, previous_hash, timestamp | zusätzlich **alt_wert** |
| Timestamp | `::TEXT` (session-TZ-abhängig!) | `extract(epoch ... AT TIME ZONE 'UTC')::bigint` (TZ-unabhängig) |
| Fork-Schutz | keiner (Race zwischen INSERTs) | `pg_advisory_xact_lock` pro Tenant |

- Alt-Rows bleiben v1 und werden **nicht** neu gehasht (KEIN Genesis-Reset — historische Hashes bleiben unangetastet). Die Chain läuft über die Versionsgrenze hinweg: `previous_hash` kommt vom Vorgänger, gleichgültig dessen `hash_version`.
- `verify_audit_log_integrity` dispatcht pro Row nach `hash_version` und rechnet v1 unter UTC-Session nach (passend zum Server-Default).
- **PG16-Hinweis**: Die 006-Version der Verify-Funktion konnte auf Postgres 16 nie erzeugt werden (nackter Typname `timestamp` als OUT-Label → Syntaxfehler). Seit `b2c1d0e5f4a3` ist sie als `"timestamp"` (quoted) erzeugt — Spaltenname für Konsumenten unverändert.
- `audit_log_health_check` zählt v1/v2 getrennt (`v1_entries`, `v2_entries`, `v1_valid_entries`, `v2_valid_entries`).

## Chain-Head-Anker (Trunkierungsschutz, seit 2026-11-23)

Hash-Verifikation allein kann das Löschen des Kettenendes nicht erkennen. Deshalb:

- `server_backup.sh` schreibt **vor** dem Dump pro Tenant den Chain-Head (`max_sequence_number`, `current_hash`, `entry_count`) in `backups/chain_anchor_YYYYmmdd.json` (gebunden an den Dump-Dateinamen).
- Bewusst VOR dem Dump: Append-only ⇒ Anker ≤ Dump ⇒ der Restore-Vergleich ist exakt und ohne False-Positives (ein nachträglicher Anker würde mit zwischenzeitlichen INSERTs kollidieren).
- `server_restore_test.sh` vergleicht den Restore-Zustand gegen den Anker: fehlender Tenant, niedrigere Head-Sequence oder niedrigere Entry-Count = Trunkierung; gleiche Sequence mit anderem Head-Hash = Manipulation. Kein Anker vorhanden (alte Backups) → Skip mit Hinweis (rückwärtskompatibel).
- Für volle Beweiskraft: Backups + Anker extern bewahren (WORM/Cold Storage).

## Wie funktioniert die Hash-Chain?

### Blockchain-Prinzip

Jeder Audit-Log-Eintrag enthält:

1. **Previous Hash**: SHA256-Hash des vorherigen Eintrags
2. **Current Hash**: SHA256-Hash des aktuellen Eintrags (berechnet aus allen Feldern + Previous Hash)
3. **Sequence Number**: Fortlaufende Nummer in der Chain

```
┌─────────────────────────────────────────────────────────────────┐
│                        GENESIS BLOCK                             │
├─────────────────────────────────────────────────────────────────┤
│ Sequence: 1                                                      │
│ Previous Hash: GENESIS                                           │
│ Current Hash: a3f8b9c1...                                        │
│ Action: clockin                                                  │
│ Timestamp: 2025-01-19 08:00:00                                   │
└─────────────────────────────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────────┐
│                         BLOCK 2                                  │
├─────────────────────────────────────────────────────────────────┤
│ Sequence: 2                                                      │
│ Previous Hash: a3f8b9c1... ◀─── Verweist auf Block 1            │
│ Current Hash: 7e2d4f6a...                                        │
│ Action: clockout                                                 │
│ Timestamp: 2025-01-19 16:30:00                                   │
└─────────────────────────────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────────┐
│                         BLOCK 3                                  │
├─────────────────────────────────────────────────────────────────┤
│ Sequence: 3                                                      │
│ Previous Hash: 7e2d4f6a... ◀─── Verweist auf Block 2            │
│ Current Hash: 9b5c8d2e...                                        │
│ Action: edit_zeiteintrag                                         │
│ Timestamp: 2025-01-19 17:00:00                                   │
└─────────────────────────────────────────────────────────────────┘
```

### Hash-Berechnung

**v2 (seit 2026-11-23, `hash_version=2`)** — kanonisches JSON-Framing (injektiv), inkl. alt_wert, UTC-Epoch:

```sql
SHA256(
  jsonb_build_object(
    'tenant_id',     ...,
    'aktion',        ...,
    'entitaet_typ',  ...,
    'entitaet_id',   ...,
    'user_id',       ...,          -- NULL → JSON null
    'alt_wert',      ...,          -- NEU in v2
    'neuer_wert',    ...,
    'previous_hash', ...,          -- NULL → 'GENESIS'
    'epoch',         extract(epoch FROM ts AT TIME ZONE 'UTC')::bigint
  )::text
)
```

**v1 (Legacy-Rows, unverändert)** — `'|'`-Verkettung; bekannt nicht injektiv (Delimiter in Werten) und ohne alt_wert:

```sql
SHA256(
  tenant_id || '|' ||
  aktion || '|' ||
  entitaet_typ || '|' ||
  entitaet_id || '|' ||
  user_id || '|' ||
  neuer_wert || '|' ||
  previous_hash || '|' ||  ◀── Wichtig: Verkettung mit Previous Hash!
  timestamp   -- ::TEXT, session-TZ-abhängig (Legacy-Defekt)
)
```

## Append-Only Prinzip

### Was ist erlaubt?

✅ **INSERT** - Neue Einträge hinzufügen
```sql
INSERT INTO audit_log (tenant_id, aktion, entitaet_typ, ...)
VALUES (...);  -- ERLAUBT
```

❌ **UPDATE** - Einträge ändern (BLOCKIERT durch RLS)
```sql
UPDATE audit_log SET aktion = 'modified' WHERE id = ...;
-- ERROR: Policy violation (Audit logs cannot be updated)
```

❌ **DELETE** - Einträge löschen (BLOCKIERT durch RLS)
```sql
DELETE FROM audit_log WHERE id = ...;
-- ERROR: Policy violation (Audit logs cannot be deleted)
```

### Row Level Security (RLS) Policies

```sql
-- 1. INSERT erlaubt (nur für System)
CREATE POLICY "System can insert audit logs"
    ON audit_log FOR INSERT
    WITH CHECK (tenant_id = auth.tenant_id());

-- 2. UPDATE BLOCKIERT (niemand kann ändern, auch nicht Admin!)
CREATE POLICY "Audit logs cannot be updated"
    ON audit_log FOR UPDATE
    USING (false);  -- IMMER false = BLOCKIERT

-- 3. DELETE BLOCKIERT (niemand kann löschen, auch nicht Admin!)
CREATE POLICY "Audit logs cannot be deleted"
    ON audit_log FOR DELETE
    USING (false);  -- IMMER false = BLOCKIERT
```

## Integrität prüfen

### 1. Via API (Admin-Only)

**Vollständiger Integrity Check**:
```bash
GET /api/v1/audit/verify-integrity
Authorization: Bearer <admin-token>
```

**Response**:
```json
{
  "tenant_id": "abc-123",
  "total_entries": 1523,
  "valid_entries": 1523,
  "invalid_entries": 0,
  "integrity_percentage": 100.0,
  "first_tampered_entry": null,
  "check_timestamp": "2025-01-19T15:30:00Z",
  "entries": [
    {
      "entry_id": "xyz-789",
      "sequence_number": 1,
      "is_valid": true,
      "error_message": null,
      "timestamp": "2025-01-19T08:00:00Z"
    },
    ...
  ]
}
```

**Quick Health Check**:
```bash
GET /api/v1/audit/health
Authorization: Bearer <admin-token>
```

**Response**:
```json
{
  "total_entries": 1523,
  "valid_entries": 1523,
  "invalid_entries": 0,
  "integrity_percentage": 100.0
}
```

### 2. Via SQL (Datenbankebene)

**Vollständiger Check**:
```sql
SELECT * FROM verify_audit_log_integrity('tenant-uuid');
```

**Ergebnis**:
```
entry_id                | sequence_num | is_valid | error_message | timestamp
------------------------|--------------|----------|---------------|-------------------
abc-123                 | 1            | true     | NULL          | 2025-01-19 08:00:00
xyz-789                 | 2            | true     | NULL          | 2025-01-19 16:30:00
...
```

**Health Check**:
```sql
SELECT * FROM audit_log_health_check('tenant-uuid');
```

**Ergebnis**:
```
total_entries | valid_entries | invalid_entries | integrity_percentage
--------------|---------------|-----------------|---------------------
1523          | 1523          | 0               | 100.00
```

## Manipulation erkennen

### Szenario: Angreifer ändert einen Hash

**Vor Manipulation**:
```
Block 2: previous_hash = "a3f8b9c1...", current_hash = "7e2d4f6a..."
Block 3: previous_hash = "7e2d4f6a...", current_hash = "9b5c8d2e..."
```

**Nach Manipulation** (Angreifer ändert Block 2):
```
Block 2: previous_hash = "a3f8b9c1...", current_hash = "MANIPULATED"  ◀── Geändert!
Block 3: previous_hash = "7e2d4f6a...", current_hash = "9b5c8d2e..."  ◀── Zeigt auf alten Hash!
```

**Integrity Check erkennt**:
```sql
SELECT * FROM verify_audit_log_integrity('tenant-uuid');
```

**Ergebnis**:
```
entry_id | sequence_num | is_valid | error_message
---------|--------------|----------|------------------------------------------
block-2  | 2            | FALSE    | TAMPERING DETECTED! Hash mismatch - Entry was modified.
block-3  | 3            | FALSE    | CHAIN BROKEN! previous_hash does not match previous entry.
```

### Alert-System

Bei erkannter Manipulation:

1. **Automatischer Alert** (Monitoring Service):
   - Email an Admin
   - SMS an Security Team (optional)
   - Slack/Teams Notification
   - Entry in separatem Security-Log

2. **Forensischer Export**:
   - Komplette Audit-Chain als JSON
   - Gerichtsverwertbare Beweise
   - Timestamp der Manipulation

3. **Sofortmaßnahmen**:
   - System-Zugriff einfrieren
   - Security-Team informieren
   - Forensische Untersuchung starten

## Forensische Beweise sammeln

### Export via API

```bash
POST /api/v1/audit/export-forensic
Authorization: Bearer <admin-token>
```

**Erstellt JSON-Datei**:
```json
{
  "export_metadata": {
    "export_timestamp": "2025-01-19T15:30:00Z",
    "tenant_id": "abc-123",
    "tenant_name": "Firma Müller GmbH",
    "purpose": "FORENSIC_EVIDENCE",
    "export_version": "1.0"
  },
  "integrity_summary": {
    "total_entries": 1523,
    "valid_entries": 1520,
    "invalid_entries": 3,
    "integrity_percentage": 99.80
  },
  "audit_log_chain": [
    {
      "id": "xyz-789",
      "sequence_number": 1,
      "aktion": "clockin",
      "entitaet_typ": "zeiteintrag",
      "timestamp": "2025-01-19T08:00:00Z",
      "previous_hash": "GENESIS",
      "current_hash": "a3f8b9c1e5d7f2a4b6c8e0f1a3b5c7d9e1f3a5b7c9e1f3a5b7c9e1f3a5b7c9e1",
      "neuer_wert": {...},
      "ip_adresse": "192.0.2.100",
      "user_agent": "Mozilla/5.0..."
    },
    ...
  ],
  "integrity_verification": [
    {
      "entry_id": "xyz-789",
      "sequence_number": 1,
      "is_valid": true,
      "error_message": null
    },
    {
      "entry_id": "abc-456",
      "sequence_number": 2,
      "is_valid": false,
      "error_message": "TAMPERING DETECTED! Hash mismatch"
    },
    ...
  ]
}
```

### Export via Python Script

```bash
python scripts/audit_integrity_check.py --export --tenant-id=abc-123
```

**Output**:
```
Forensic export created: ./forensic_exports/audit_log_forensic_firma-mueller_20250119_153045.json
```

## Monitoring & Cronjob

### Täglicher Integrity Check

**Cronjob** (täglich um 3:00 AM):
```bash
0 3 * * * /usr/bin/python /path/to/scripts/audit_integrity_check.py
```

**Was passiert**:
1. Prüft Integrität für ALLE Tenants
2. Sendet Alert bei Manipulation
3. Erstellt Report (JSON)
4. Loggt Ergebnis

**Report-Beispiel**:
```json
{
  "timestamp": "2025-01-19T03:00:00Z",
  "tenants_checked": 25,
  "tenants_ok": 24,
  "tenants_with_issues": 1,
  "details": [
    {
      "tenant_id": "abc-123",
      "tenant_name": "Firma Müller GmbH",
      "status": "CRITICAL",
      "total_entries": 1523,
      "invalid_entries": 3,
      "first_tampered": "xyz-789"
    },
    ...
  ]
}
```

## Performance-Optimierung

### Indizes

```sql
-- Schnelle Sequence-Abfragen
CREATE INDEX idx_audit_log_sequence ON audit_log(tenant_id, sequence_number DESC);

-- Hash-Lookup
CREATE INDEX idx_audit_log_hash ON audit_log(current_hash);

-- Timestamp-Abfragen
CREATE INDEX idx_audit_log_tenant_timestamp ON audit_log(tenant_id, timestamp DESC);
```

### Benchmark-Ergebnisse

| Operation | Einträge | Dauer | Ziel |
|-----------|----------|-------|------|
| INSERT (mit Hash) | 1 | ~2ms | <10ms |
| Integrity Check | 1.000 | ~80ms | <100ms |
| Integrity Check | 10.000 | ~650ms | <1s |
| Integrity Check | 100.000 | ~6s | <10s |

## Compliance & Gesetzliche Anforderungen

### GoBD (Deutschland)

✅ **Unveränderbarkeit**: RLS blockiert UPDATE/DELETE (Owner-Bypass: Rollen-Härtung offener Deploy-Task)
✅ **Nachvollziehbarkeit**: Hash-Chain zeigt jede Änderung (v2 inkl. alt_wert)
✅ **Vollständigkeit**: Append-only garantiert lückenlose Historie; Trunkierung via Chain-Anchor erkennbar
✅ **Zeitgerechte Buchung**: Timestamp in Hash eingefroren (v2: UTC-Epoch)
✅ **Ordnungsmäßigkeit**: Manipulationserkennung durch Hash-Verifikation (v1/v2-Dispatch)

### DSGVO (EU)

✅ **Transparenz**: Admins können Audit-Log einsehen
✅ **Rechenschaftspflicht**: Forensische Exporte für Audits
✅ **Integrität**: Hash-Chain nachweisbar verifizierbar (v1/v2-Dispatch)
❗ **Recht auf Löschung**: Konflikt! Audit-Logs DÜRFEN NICHT gelöscht werden (gesetzliche Aufbewahrungspflicht überwiegt)

### Aufbewahrungsfristen

- **Steuerrechtlich**: 10 Jahre (§ 147 AO)
- **Handelsrechtlich**: 10 Jahre (§ 257 HGB)
- **Arbeitsrechtlich**: 2-5 Jahre (je nach Dokumenttyp)

**Lösung**: Audit-Logs werden für **10 Jahre** aufbewahrt, danach automatisch archiviert (nicht gelöscht, sondern verschoben in Cold Storage).

## FAQ

### Kann ein Superuser den Audit-Log manipulieren?

**Technisch ja** (mit direktem DB-Zugriff als Superuser kann man RLS umgehen).
**ABER**: Einzelne/gezielte Änderungen werden durch Integrity Check erkannt — **solange der Angreifer die Kette nicht konsistent neu schreibt**.

**Beispiel**:
```sql
-- Als Superuser RLS deaktivieren
ALTER TABLE audit_log DISABLE ROW LEVEL SECURITY;

-- Hash manipulieren
UPDATE audit_log SET current_hash = 'MANIPULATED' WHERE id = 'xyz';

-- RLS wieder aktivieren
ALTER TABLE audit_log ENABLE ROW LEVEL SECURITY;

-- Integrity Check läuft...
SELECT * FROM verify_audit_log_integrity('tenant-uuid');
-- Result: is_valid = FALSE, error_message = "TAMPERING DETECTED!"
```

**Grenze (ehrlich)**: Wer die gesamte Kette ab einem Punkt konsistent neu schreibt (Row + alle Folgehashes), erzeugt keinen Chain-Break. Dagegen hilft nur der **Backup-Chain-Anker** (extern bewahrt), nicht die Chain selbst. Deshalb: kein HMAC (App-User ist Superuser — der Key wäre am selben Ort lesbar), sondern externer Anker + Rollen-Härtung (offener Deploy-Task).

**Schutz**:
- Superuser-Zugriff nur für DevOps (nicht für Admins)
- Alle Superuser-Aktionen werden in PostgreSQL-Logs protokolliert
- Täglicher Integrity Check erkennt gezielte Manipulation (v2 auch alt_wert-Änderungen)
- Restore-Gate vergleicht gegen Chain-Head-Anker (Trunkierung + konsistentes Neu-Schreiben erkennbar, solange der Anker extern unverändert bleibt)

### Was passiert bei versehentlicher Manipulation durch Migration?

**Szenario**: Eine DB-Migration ändert versehentlich Audit-Logs.

**Lösung**:
1. Integrity Check läuft und erkennt Manipulation
2. Alert wird gesendet
3. Migration wird zurückgerollt
4. Backup wird wiederhergestellt

**Best Practice**:
- **NIEMALS** Audit-Logs in Migrations ändern
- Vor jeder Migration: Backup + Integrity Check
- Nach jeder Migration: Integrity Check

### Wie skaliert das System bei Millionen Einträgen?

**Performance-Optimierung**:
1. **Partitionierung**: Audit-Logs pro Monat partitionieren
   ```sql
   CREATE TABLE audit_log_2025_01 PARTITION OF audit_log
   FOR VALUES FROM ('2025-01-01') TO ('2025-02-01');
   ```

2. **Archivierung**: Alte Logs (>1 Jahr) in Cold Storage
3. **Indizes**: Tenant + Sequence + Timestamp
4. **Streaming Verification**: Integrity Check in Batches (nicht komplett)

**Benchmark**:
- 10 Mio. Einträge: Integrity Check ~60s (mit Partitionierung)
- INSERT: Bleibt konstant bei ~2ms (unabhängig von Gesamtanzahl)

### Kann ich Audit-Logs für DSGVO-Anfragen löschen?

**Nein!** Audit-Logs sind gesetzlich **aufbewahrungspflichtig** (GoBD/HGB).

**ABER**: Personenbezogene Daten können pseudonymisiert werden:
```sql
-- User-ID durch Pseudonym ersetzen (KEIN DELETE!)
-- WICHTIG: Dies würde Hash brechen → NICHT empfohlen!
```

**Empfohlene Lösung**:
- Audit-Logs bleiben unverändert
- Bei DSGVO-Anfrage: Mitarbeiter-Daten pseudonymisieren (nicht Audit-Log!)
- Nach Aufbewahrungsfrist (10 Jahre): Archivierung in Cold Storage

## Zusammenfassung (Stand 2026-11-23)

✅ **Append-only**: durch RLS (Owner-Bypass siehe Härtungs-Task)
✅ **Manipulationserkennung**: Content-Änderungen (inkl. alt_wert seit v2), Mittel-Kettenbruch, Trunkierung via Anker
⚠️ **Beweiskraft**: Technische Beweisunterlage — nicht per se gerichtsfest; kein HMAC (bewusst), Superuser/RLS-Härtung offen als Deploy-Task, externe Bewahrung von Backups+Ankern empfohlen
✅ **GoBD/DSGVO**: unterstützt (Unveränderbarkeit, Nachvollziehbarkeit, Authentizität, Integrität)
✅ **Automatisiert**: Tägliche Integrity Checks + Restore-Gate mit Chain-Anchor
✅ **Performant**: <10ms INSERT, <1s Integrity Check (10K Einträge)
✅ **Verifiziert**: Alembic upgrade/downgrade/upgrade + 8/8 Integration-Tests live gegen Postgres 16 (2026-11-23)

**Blockchain ohne Blockchain** - die Vorteile von Blockchain (Unveränderlichkeit, Hash-Chain) ohne die Nachteile (Komplexität, Performance).
