# Quick Start: Immutable Audit Log

## Schnellstart-Anleitung für die Nutzung des unveränderlichen Audit-Logs

### 1. Migration ausführen

```bash
# Navigiere zum Projekt
cd <APP_DIR>/zeitralle

# Führe Migration aus (Supabase)
supabase migration up

# ODER mit psql (lokale Entwicklung)
psql -U postgres -d zeitralle -f supabase/migrations/20250119_006_immutable_audit_log.sql
```

**Erwartete Ausgabe**:
```
✅ Immutable Audit-Log mit Hash-Chain erfolgreich implementiert!
📊 Features:
   - Append-only (kein UPDATE/DELETE)
   - SHA256 Hash-Chain (Blockchain-Prinzip)
   - Tenant-spezifische Chains
   - Automatische Integrity-Checks
   - RLS-basierter Manipulationsschutz
```

### 2. Demo ausführen (Hash-Chain sehen)

```bash
psql -U postgres -d zeitralle -f scripts/demo_hash_chain.sql
```

**Was passiert**:
- Erstellt 4 Beispiel-Einträge (Genesis Block → Clockout → Edit → Approve)
- Zeigt Hash-Chain-Visualisierung
- Führt Integrity Check aus
- Simuliert Manipulation und zeigt Erkennung

**Erwartete Ausgabe**:
```
┌─────────────────────────────────────────────────────────────────┐
│                        GENESIS BLOCK                             │
├─────────────────────────────────────────────────────────────────┤
│ Sequence: 1                                                      │
│ Previous Hash: GENESIS                                           │
│ Current Hash: a3f8b9c1...                                        │
...
✅ Block 1 (Sequence 1): VALID
✅ Block 2 (Sequence 2): VALID
✅ Block 3 (Sequence 3): VALID
✅ Block 4 (Sequence 4): VALID

🎉 ALLE BLÖCKE SIND VALIDE - KEINE MANIPULATION ERKANNT!
```

### 3. Tests ausführen

#### SQL-Tests
```bash
psql -U postgres -d zeitralle -f supabase/tests/test_immutable_audit_log.sql
```

**Erwartete Ausgabe**:
```
✅ TEST 1 PASSED: INSERT erfolgreich
✅ TEST 2 PASSED: Hash automatisch berechnet
✅ TEST 3 PASSED: Genesis Block korrekt
✅ TEST 4 PASSED: Hash-Chain korrekt verknüpft
✅ TEST 5 PASSED: UPDATE korrekt blockiert (RLS)
✅ TEST 6 PASSED: DELETE korrekt blockiert (RLS)
✅ TEST 7 PASSED: Integrity Check erkennt valide Chain
✅ TEST 8 PASSED: Integrity Check erkennt Manipulation
✅ TEST 9 PASSED: Health Check funktioniert
✅ TEST 10 PASSED: Audit Log Chain View funktioniert
```

#### Python Integration Tests
```bash
cd backend
pytest tests/integration/test_audit_immutability.py -v
```

**Erwartete Ausgabe**:
```
test_audit_log_insert_works PASSED
test_hash_automatically_calculated PASSED
test_genesis_block_has_previous_hash_genesis PASSED
test_hash_chain_links_correctly PASSED
test_update_is_blocked PASSED
test_delete_is_blocked PASSED
test_integrity_check_detects_valid_chain PASSED
test_integrity_check_detects_tampering PASSED
test_health_check_function PASSED
test_admin_cannot_delete_via_api PASSED
test_monitoring_service_daily_check PASSED
test_forensic_export PASSED
```

### 4. API testen (mit curl)

#### Backend starten
```bash
cd backend
uvicorn app.main:app --reload
```

#### Integrity Check aufrufen
```bash
# Login als Admin (Token erhalten)
TOKEN="your-admin-token"

# Health Check
curl -H "Authorization: Bearer $TOKEN" \
  http://localhost:8000/api/v1/audit/health

# Vollständiger Integrity Check
curl -H "Authorization: Bearer $TOKEN" \
  http://localhost:8000/api/v1/audit/verify-integrity

# Hash-Chain ansehen
curl -H "Authorization: Bearer $TOKEN" \
  http://localhost:8000/api/v1/audit/chain?limit=10

# Manuellen Check auslösen
curl -X POST -H "Authorization: Bearer $TOKEN" \
  http://localhost:8000/api/v1/audit/manual-check
```

### 5. Cronjob einrichten

#### Systemd Timer (empfohlen)
```bash
# Service erstellen
sudo nano /etc/systemd/system/zeitralle-audit-check.service
```

Siehe: `scripts/README_CRONJOB_SETUP.md` für vollständige Anleitung

#### Klassischer Cronjob
```bash
sudo crontab -e

# Füge hinzu:
0 3 * * * /usr/bin/python3 <APP_DIR>/zeitralle/scripts/audit_integrity_check.py >> /var/log/zeitralle/audit_check.log 2>&1
```

### 6. Manueller Integrity Check

```bash
cd <APP_DIR>/zeitralle

# Check für alle Tenants
python3 scripts/audit_integrity_check.py

# Check für bestimmten Tenant
python3 scripts/audit_integrity_check.py --tenant-id=abc-123-def-456

# Forensischer Export
python3 scripts/audit_integrity_check.py --export --tenant-id=abc-123-def-456

# Dry-run (keine Alerts)
python3 scripts/audit_integrity_check.py --dry-run
```

### 7. Forensischen Export erstellen

```bash
python3 scripts/audit_integrity_check.py \
  --export \
  --tenant-id=abc-123-def-456 \
  --output-dir=/path/to/exports
```

**Erstellt**:
```
/path/to/exports/audit_log_forensic_firma-mueller_20250119_153045.json
```

**JSON-Struktur**:
```json
{
  "export_metadata": {
    "export_timestamp": "2025-01-19T15:30:00Z",
    "tenant_id": "abc-123",
    "purpose": "FORENSIC_EVIDENCE"
  },
  "integrity_summary": {
    "total_entries": 1523,
    "valid_entries": 1523,
    "invalid_entries": 0,
    "integrity_percentage": 100.0
  },
  "audit_log_chain": [...],
  "integrity_verification": [...]
}
```

---

## Häufige Aufgaben

### Hash-Chain ansehen (SQL)
```sql
SELECT
    sequence_number,
    aktion,
    LEFT(previous_hash, 16) || '...' as prev_hash,
    LEFT(current_hash, 16) || '...' as curr_hash,
    timestamp
FROM audit_log
WHERE tenant_id = 'your-tenant-id'
ORDER BY sequence_number ASC
LIMIT 10;
```

### Integrity Check (SQL)
```sql
SELECT * FROM verify_audit_log_integrity('your-tenant-id');
```

### Health Check (SQL)
```sql
SELECT * FROM audit_log_health_check('your-tenant-id');
```

### Ersten manipulierten Eintrag finden (SQL)
```sql
SELECT find_first_tampered_entry('your-tenant-id');
```

---

## Troubleshooting

### Migration schlägt fehl
```bash
# Prüfe ob pgcrypto Extension existiert
psql -U postgres -d zeitralle -c "CREATE EXTENSION IF NOT EXISTS pgcrypto;"

# Führe Migration erneut aus
psql -U postgres -d zeitralle -f supabase/migrations/20250119_006_immutable_audit_log.sql
```

### Tests schlagen fehl
```bash
# Prüfe DB-Verbindung
psql -U postgres -d zeitralle -c "SELECT 1;"

# Prüfe ob Migration ausgeführt wurde
psql -U postgres -d zeitralle -c "SELECT current_hash FROM audit_log LIMIT 1;"
```

### Cronjob läuft nicht
```bash
# Prüfe Cronjob-Status
sudo systemctl status cron

# Prüfe Log
tail -f /var/log/zeitralle/audit_check.log

# Manuell ausführen
sudo -u www-data python3 <APP_DIR>/zeitralle/scripts/audit_integrity_check.py
```

---

## Weitere Ressourcen

- **Vollständige Dokumentation**: `docs/compliance/AUDIT_LOG_INTEGRITY.md`
- **Implementation Report**: `docs/compliance/IMMUTABLE_AUDIT_LOG_IMPLEMENTATION_REPORT.md`
- **Cronjob Setup**: `scripts/README_CRONJOB_SETUP.md`
- **SQL-Tests**: `supabase/tests/test_immutable_audit_log.sql`
- **Python-Tests**: `backend/tests/integration/test_audit_immutability.py`

---

**Bei Fragen oder Problemen**: Siehe Dokumentation oder kontaktiere das DevOps-Team.
