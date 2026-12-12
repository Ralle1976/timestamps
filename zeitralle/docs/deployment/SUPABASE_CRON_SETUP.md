# Supabase Cron Setup - Automatische Archivierung

**Version**: 1.0
**Datum**: 2025-01-19
**Status**: Produktiv

---

## 📋 Übersicht

Diese Dokumentation beschreibt die Einrichtung von automatisierten Cron-Jobs in Supabase für:

1. **Monatliche Archivierung** - Daten älter als 1 Jahr → Archive-Schema
2. **Jährliche 10-Jahres-Löschung** - Daten älter als 10 Jahre → DSGVO-konforme Löschung
3. **Quartalsmäßige Integritätsprüfung** - Checksummen-Validierung

---

## 🔧 Installation

### Schritt 1: pg_cron Extension aktivieren

```sql
-- In Supabase SQL Editor ausführen
CREATE EXTENSION IF NOT EXISTS pg_cron;

-- Prüfen ob erfolgreich
SELECT * FROM pg_extension WHERE extname = 'pg_cron';
```

**Hinweis**: `pg_cron` ist in Supabase standardmäßig verfügbar (Pro Plan oder höher).

### Schritt 2: Permissions setzen

```sql
-- Erlaube pg_cron Zugriff auf Zeitralle-Schema
GRANT USAGE ON SCHEMA public TO cron;

-- Erlaube SELECT auf relevanten Tabellen
GRANT SELECT ON tenants TO cron;
GRANT EXECUTE ON FUNCTION archive_old_data TO cron;
GRANT EXECUTE ON FUNCTION delete_old_archived_data TO cron;
GRANT EXECUTE ON FUNCTION verify_archive_integrity TO cron;
```

---

## ⏰ Cron-Jobs konfigurieren

### 1. Monatliche Archivierung

**Frequenz**: Jeden 1. Tag des Monats um 02:00 AM UTC

```sql
-- Erstelle Cron-Job für monatliche Archivierung
SELECT cron.schedule(
    'zeitralle-monthly-archiving',           -- Job-Name
    '0 2 1 * *',                             -- Cron-Syntax: 02:00 AM am 1. des Monats
    $$
    DO $$
    DECLARE
        v_tenant RECORD;
        v_cutoff_date DATE;
        v_results RECORD;
    BEGIN
        -- Cutoff: 1 Jahr alt
        v_cutoff_date := CURRENT_DATE - INTERVAL '1 year';

        -- Für jeden aktiven Tenant
        FOR v_tenant IN
            SELECT id, name FROM tenants WHERE is_active = true
        LOOP
            RAISE NOTICE 'Archivierung für Tenant: % (%)', v_tenant.name, v_tenant.id;

            -- Archivierung durchführen
            FOR v_results IN
                SELECT * FROM archive_old_data(v_tenant.id, v_cutoff_date)
            LOOP
                RAISE NOTICE '  - %: % Datensätze archiviert (Status: %)',
                    v_results.table_name,
                    v_results.archived_count,
                    v_results.status;

                -- Bei Fehler: Log erstellen
                IF v_results.status = 'failed' THEN
                    INSERT INTO audit_log (
                        tenant_id, aktion, entitaet_typ, neuer_wert
                    ) VALUES (
                        v_tenant.id, 'archiving_error', 'archive_cron',
                        jsonb_build_object(
                            'table', v_results.table_name,
                            'error', v_results.error_message,
                            'timestamp', NOW()
                        )
                    );
                END IF;
            END LOOP;
        END LOOP;

        RAISE NOTICE 'Monatliche Archivierung abgeschlossen';
    END;
    $$ LANGUAGE plpgsql;
    $$
);
```

### 2. Jährliche 10-Jahres-Löschung

**Frequenz**: Jedes Jahr am 1. Januar um 03:00 AM UTC

```sql
-- Erstelle Cron-Job für jährliche 10-Jahres-Löschung
SELECT cron.schedule(
    'zeitralle-yearly-10y-deletion',         -- Job-Name
    '0 3 1 1 *',                             -- Cron-Syntax: 03:00 AM am 1. Januar
    $$
    DO $$
    DECLARE
        v_tenant RECORD;
        v_results RECORD;
        v_total_deleted INTEGER := 0;
    BEGIN
        RAISE NOTICE '=== 10-JAHRES-LÖSCHUNG GESTARTET (HGB §257) ===';

        -- Für jeden aktiven Tenant
        FOR v_tenant IN
            SELECT id, name FROM tenants WHERE is_active = true
        LOOP
            RAISE NOTICE 'Löschung für Tenant: % (%)', v_tenant.name, v_tenant.id;

            -- 10-Jahres-Löschung durchführen
            FOR v_results IN
                SELECT * FROM delete_old_archived_data(v_tenant.id, 10)
            LOOP
                RAISE NOTICE '  - %: % Datensätze gelöscht (Cutoff: %)',
                    v_results.table_name,
                    v_results.deleted_count,
                    v_results.cutoff_date;

                v_total_deleted := v_total_deleted + v_results.deleted_count;
            END LOOP;
        END LOOP;

        RAISE NOTICE '=== 10-JAHRES-LÖSCHUNG ABGESCHLOSSEN ===';
        RAISE NOTICE 'Gesamt gelöscht: % Datensätze', v_total_deleted;

        -- Master-Log erstellen
        INSERT INTO audit_log (
            tenant_id, aktion, entitaet_typ, neuer_wert
        ) VALUES (
            NULL, '10y_deletion_completed', 'system',
            jsonb_build_object(
                'total_deleted', v_total_deleted,
                'timestamp', NOW()
            )
        );
    END;
    $$ LANGUAGE plpgsql;
    $$
);
```

### 3. Quartalsmäßige Integritätsprüfung

**Frequenz**: Jeden 1. Tag des Quartals (1. Jan, 1. Apr, 1. Jul, 1. Okt) um 04:00 AM UTC

```sql
-- Erstelle Cron-Job für quartalsmäßige Integritätsprüfung
SELECT cron.schedule(
    'zeitralle-quarterly-integrity-check',   -- Job-Name
    '0 4 1 1,4,7,10 *',                      -- Cron-Syntax: 04:00 AM am 1. Jan/Apr/Jul/Okt
    $$
    DO $$
    DECLARE
        v_tenant RECORD;
        v_integrity RECORD;
    BEGIN
        RAISE NOTICE '=== QUARTALSMÄSSIGE INTEGRITÄTSPRÜFUNG ===';

        -- Für jeden aktiven Tenant
        FOR v_tenant IN
            SELECT id, name FROM tenants WHERE is_active = true
        LOOP
            RAISE NOTICE 'Integritätsprüfung für Tenant: % (%)', v_tenant.name, v_tenant.id;

            -- Prüfe zeiteintrag_archive
            SELECT * INTO v_integrity
            FROM verify_archive_integrity(v_tenant.id, 'zeiteintrag');

            IF v_integrity.is_valid THEN
                RAISE NOTICE '  ✓ zeiteintrag_archive: Integrität bestätigt';
            ELSE
                RAISE WARNING '  ✗ zeiteintrag_archive: INTEGRITÄTSFEHLER!';

                -- CRITICAL Alert: Checksumme ungültig!
                INSERT INTO audit_log (
                    tenant_id, aktion, entitaet_typ, neuer_wert
                ) VALUES (
                    v_tenant.id, 'integrity_check_failed', 'zeiteintrag_archive',
                    jsonb_build_object(
                        'expected_checksum', v_integrity.expected_checksum,
                        'actual_checksum', v_integrity.actual_checksum,
                        'message', v_integrity.message,
                        'timestamp', NOW(),
                        'severity', 'CRITICAL'
                    )
                );
            END IF;
        END LOOP;

        RAISE NOTICE '=== INTEGRITÄTSPRÜFUNG ABGESCHLOSSEN ===';
    END;
    $$ LANGUAGE plpgsql;
    $$
);
```

---

## 📊 Cron-Jobs verwalten

### Cron-Jobs anzeigen

```sql
-- Alle Cron-Jobs auflisten
SELECT
    jobid,
    jobname,
    schedule,
    active,
    command
FROM cron.job
ORDER BY jobid;
```

### Cron-Job deaktivieren/aktivieren

```sql
-- Deaktivieren
SELECT cron.unschedule('zeitralle-monthly-archiving');

-- Wieder aktivieren (Schedule erneut ausführen)
SELECT cron.schedule(
    'zeitralle-monthly-archiving',
    '0 2 1 * *',
    $$ ... $$
);
```

### Cron-Job manuell ausführen (für Tests)

```sql
-- Führe Command manuell aus (ohne Cron-Schedule)
DO $$
DECLARE
    v_tenant RECORD;
    v_cutoff_date DATE;
BEGIN
    v_cutoff_date := CURRENT_DATE - INTERVAL '1 year';

    FOR v_tenant IN SELECT id FROM tenants WHERE is_active = true LOOP
        PERFORM archive_old_data(v_tenant.id, v_cutoff_date);
    END LOOP;
END;
$$ LANGUAGE plpgsql;
```

### Cron-Job Logs anzeigen

```sql
-- Letzte Ausführungen anzeigen
SELECT
    jobid,
    runid,
    job_pid,
    database,
    username,
    command,
    status,
    return_message,
    start_time,
    end_time
FROM cron.job_run_details
WHERE jobid = (SELECT jobid FROM cron.job WHERE jobname = 'zeitralle-monthly-archiving')
ORDER BY start_time DESC
LIMIT 10;
```

---

## 🔔 Monitoring & Alerts

### Alert bei Archivierungs-Fehler

```sql
-- Funktion: Sende Email bei Fehler
CREATE OR REPLACE FUNCTION notify_archiving_failure(
    p_tenant_id UUID,
    p_table_name TEXT,
    p_error_message TEXT
)
RETURNS void AS $$
BEGIN
    -- TODO: Integration mit Email-Service (z.B. SendGrid, Mailgun)
    -- Für jetzt: Log in audit_log

    INSERT INTO audit_log (
        tenant_id, aktion, entitaet_typ, neuer_wert
    ) VALUES (
        p_tenant_id, 'archiving_failure_alert', p_table_name,
        jsonb_build_object(
            'error', p_error_message,
            'timestamp', NOW(),
            'severity', 'HIGH',
            'requires_action', true
        )
    );

    RAISE WARNING 'Archivierungs-Fehler für Tenant %: % - %',
        p_tenant_id, p_table_name, p_error_message;
END;
$$ LANGUAGE plpgsql;
```

### Monitoring Dashboard (SQL Query)

```sql
-- Archivierungs-Status Dashboard
SELECT
    t.name AS tenant_name,
    am.table_name,
    am.archive_date,
    am.record_count,
    am.status,
    am.error_message,
    CASE
        WHEN am.archive_date < CURRENT_DATE - INTERVAL '45 days' THEN 'ÜBERFÄLLIG'
        WHEN am.status = 'failed' THEN 'FEHLER'
        ELSE 'OK'
    END AS health_status
FROM archive_metadata am
JOIN tenants t ON am.tenant_id = t.id
WHERE am.archive_date > CURRENT_DATE - INTERVAL '3 months'
ORDER BY am.archive_date DESC, t.name;
```

---

## 🧪 Testing

### Test 1: Monatliche Archivierung

```sql
-- Erstelle Test-Daten (2 Jahre alt)
DO $$
DECLARE
    v_tenant_id UUID;
    v_user_id UUID;
    v_old_timestamp TIMESTAMPTZ := NOW() - INTERVAL '2 years';
BEGIN
    -- Hole ersten aktiven Tenant
    SELECT id INTO v_tenant_id FROM tenants WHERE is_active = true LIMIT 1;

    -- Hole ersten User
    SELECT id INTO v_user_id FROM mitarbeiter WHERE tenant_id = v_tenant_id LIMIT 1;

    -- Erstelle alte Zeiteinträge
    FOR i IN 1..10 LOOP
        INSERT INTO zeiteintrag (
            tenant_id, user_id, typ, timestamp, created_at, updated_at
        ) VALUES (
            v_tenant_id, v_user_id,
            CASE WHEN i % 2 = 0 THEN 'kommen' ELSE 'gehen' END,
            v_old_timestamp + (i || ' hours')::INTERVAL,
            NOW(), NOW()
        );
    END LOOP;

    RAISE NOTICE 'Test-Daten erstellt: 10 Zeiteinträge (2 Jahre alt)';
END;
$$ LANGUAGE plpgsql;

-- Manuelle Archivierung durchführen
SELECT * FROM archive_old_data(
    (SELECT id FROM tenants WHERE is_active = true LIMIT 1),
    CURRENT_DATE - INTERVAL '1 year'
);

-- Prüfe Archiv
SELECT COUNT(*) FROM zeiteintrag_archive;
```

### Test 2: 10-Jahres-Löschung

```sql
-- Erstelle sehr alte Archiv-Einträge (11 Jahre)
DO $$
DECLARE
    v_tenant_id UUID;
    v_user_id UUID;
    v_very_old TIMESTAMPTZ := NOW() - INTERVAL '11 years';
BEGIN
    SELECT id INTO v_tenant_id FROM tenants WHERE is_active = true LIMIT 1;
    SELECT id INTO v_user_id FROM mitarbeiter WHERE tenant_id = v_tenant_id LIMIT 1;

    -- Direkt in Archive einfügen
    FOR i IN 1..5 LOOP
        INSERT INTO zeiteintrag_archive (
            id, tenant_id, user_id, typ, timestamp,
            created_at, updated_at, archived_at
        ) VALUES (
            uuid_generate_v4(), v_tenant_id, v_user_id, 'kommen',
            v_very_old + (i || ' hours')::INTERVAL,
            v_very_old, v_very_old, v_very_old
        );
    END LOOP;

    RAISE NOTICE 'Test-Daten erstellt: 5 sehr alte Archiv-Einträge (11 Jahre)';
END;
$$ LANGUAGE plpgsql;

-- Count vor Löschung
SELECT COUNT(*) FROM zeiteintrag_archive;

-- 10-Jahres-Löschung durchführen
SELECT * FROM delete_old_archived_data(
    (SELECT id FROM tenants WHERE is_active = true LIMIT 1),
    10
);

-- Count nach Löschung (sollte 5 weniger sein)
SELECT COUNT(*) FROM zeiteintrag_archive;
```

---

## 🔐 Sicherheitshinweise

1. **Backups vor Löschung**: Stelle sicher, dass Backups existieren BEVOR die 10-Jahres-Löschung läuft
2. **Monitoring**: Überwache Cron-Job Logs regelmäßig
3. **Alerts**: Richte Email-Alerts bei Fehlern ein
4. **Audit-Trail**: Alle Löschungen werden in `audit_log` festgehalten
5. **Restore-Tests**: Teste quartalsmäßig ob Restore aus Backup funktioniert

---

## 📝 Cron-Syntax Referenz

```
┌───────────── Minute (0 - 59)
│ ┌───────────── Stunde (0 - 23)
│ │ ┌───────────── Tag des Monats (1 - 31)
│ │ │ ┌───────────── Monat (1 - 12)
│ │ │ │ ┌───────────── Tag der Woche (0 - 6) (Sonntag = 0)
│ │ │ │ │
│ │ │ │ │
* * * * *
```

**Beispiele**:
- `0 2 1 * *` - Jeden 1. Tag des Monats um 02:00 AM
- `0 3 1 1 *` - Jedes Jahr am 1. Januar um 03:00 AM
- `0 4 1 1,4,7,10 *` - Quartalsmäßig (Jan, Apr, Jul, Okt) um 04:00 AM
- `0 0 * * 0` - Jeden Sonntag um Mitternacht
- `*/15 * * * *` - Alle 15 Minuten

---

## 🚨 Troubleshooting

### Problem: Cron-Job läuft nicht

```sql
-- 1. Prüfe ob Job aktiv ist
SELECT jobid, jobname, active FROM cron.job;

-- 2. Prüfe letzte Ausführung
SELECT * FROM cron.job_run_details
WHERE jobid = (SELECT jobid FROM cron.job WHERE jobname = 'zeitralle-monthly-archiving')
ORDER BY start_time DESC LIMIT 1;

-- 3. Prüfe Permissions
SELECT has_function_privilege('cron', 'archive_old_data(uuid,date)', 'EXECUTE');
```

### Problem: Archivierung schlägt fehl

```sql
-- Prüfe Fehler in archive_metadata
SELECT * FROM archive_metadata
WHERE status = 'failed'
ORDER BY created_at DESC;

-- Prüfe Audit-Log
SELECT * FROM audit_log
WHERE aktion LIKE '%archiving%'
  AND neuer_wert->>'error' IS NOT NULL
ORDER BY timestamp DESC;
```

### Problem: Checksumme ungültig

```sql
-- Manuell neu berechnen
UPDATE archive_metadata
SET checksum = (
    SELECT MD5(string_agg(id::TEXT, ',' ORDER BY timestamp))
    FROM zeiteintrag_archive
    WHERE tenant_id = archive_metadata.tenant_id
)
WHERE table_name = 'zeiteintrag';

-- Erneut prüfen
SELECT * FROM verify_archive_integrity(
    (SELECT id FROM tenants LIMIT 1),
    'zeiteintrag'
);
```

---

## 📚 Weiterführende Dokumentation

- [Supabase pg_cron Docs](https://supabase.com/docs/guides/database/extensions/pg_cron)
- [PostgreSQL pg_cron GitHub](https://github.com/citusdata/pg_cron)
- [Backup & Archiving Policy](../compliance/BACKUP_ARCHIVING_POLICY.md)
- [Archive API Dokumentation](../api/ARCHIVE_API.md)

---

## 🔄 Änderungshistorie

| Version | Datum | Änderungen |
|---------|-------|------------|
| 1.0 | 2025-01-19 | Initiale Version |

---

**✅ SETUP ABGESCHLOSSEN**

Nach Ausführung dieser SQL-Befehle sind folgende Cron-Jobs aktiv:

1. ✅ Monatliche Archivierung (1. des Monats, 02:00 AM)
2. ✅ Jährliche 10-Jahres-Löschung (1. Januar, 03:00 AM)
3. ✅ Quartalsmäßige Integritätsprüfung (1. Jan/Apr/Jul/Okt, 04:00 AM)

Monitoring via: `SELECT * FROM cron.job;`
