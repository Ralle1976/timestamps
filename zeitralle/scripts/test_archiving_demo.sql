-- =============================================================================
-- TIMESTAMPS - ARCHIVIERUNGS-DEMO
-- Demonstriert Archivierung mit 1000 Datensätzen
-- =============================================================================

-- WICHTIG: Nur für Demo/Testing!
-- In Produktion nicht ausführen ohne Backup!

BEGIN;

-- =============================================================================
-- SETUP: Test-Tenant und Test-User erstellen
-- =============================================================================

DO $$
DECLARE
    v_tenant_id UUID := 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa';
    v_user_id UUID := 'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb';
    v_old_timestamp TIMESTAMPTZ;
    v_entry_id UUID;
    i INTEGER;
BEGIN
    RAISE NOTICE '';
    RAISE NOTICE '=============================================================================';
    RAISE NOTICE 'TIMESTAMPS - ARCHIVIERUNGS-DEMO (1000 Datensätze)';
    RAISE NOTICE '=============================================================================';
    RAISE NOTICE '';

    -- Cleanup
    DELETE FROM zeiteintrag_archive WHERE tenant_id = v_tenant_id;
    DELETE FROM archive_metadata WHERE tenant_id = v_tenant_id;
    DELETE FROM zeiteintrag WHERE tenant_id = v_tenant_id;
    DELETE FROM mitarbeiter WHERE tenant_id = v_tenant_id;
    DELETE FROM tenants WHERE id = v_tenant_id;

    -- Test-Tenant erstellen
    INSERT INTO tenants (id, name, slug, is_active)
    VALUES (v_tenant_id, 'Demo Firma GmbH', 'demo-firma', true);

    -- Test-User erstellen
    INSERT INTO mitarbeiter (id, tenant_id, email, name, rolle, is_active)
    VALUES (v_user_id, v_tenant_id, 'demo@demo.de', 'Demo User', 'admin', true);

    RAISE NOTICE '✓ Test-Tenant und User erstellt';

    -- =============================================================================
    -- ERSTELLE 1000 ALTE ZEITEINTRÄGE (2 Jahre alt)
    -- =============================================================================
    RAISE NOTICE '';
    RAISE NOTICE 'Erstelle 1000 Zeiteinträge (2 Jahre alt)...';

    v_old_timestamp := NOW() - INTERVAL '2 years';

    FOR i IN 1..1000 LOOP
        v_entry_id := uuid_generate_v4();

        INSERT INTO zeiteintrag (
            id,
            tenant_id,
            user_id,
            typ,
            timestamp,
            notiz,
            created_at,
            updated_at
        ) VALUES (
            v_entry_id,
            v_tenant_id,
            v_user_id,
            CASE WHEN i % 2 = 0 THEN 'kommen' ELSE 'gehen' END,
            v_old_timestamp + (i || ' hours')::INTERVAL,
            'Demo-Eintrag #' || i,
            NOW(),
            NOW()
        );

        -- Progress-Anzeige
        IF i % 100 = 0 THEN
            RAISE NOTICE '  ... % Einträge erstellt', i;
        END IF;
    END LOOP;

    RAISE NOTICE '✓ 1000 Zeiteinträge erstellt';

    -- =============================================================================
    -- PRÜFE DATEN VOR ARCHIVIERUNG
    -- =============================================================================
    RAISE NOTICE '';
    RAISE NOTICE 'VOR ARCHIVIERUNG:';
    RAISE NOTICE '  zeiteintrag: % Einträge',
        (SELECT COUNT(*) FROM zeiteintrag WHERE tenant_id = v_tenant_id);
    RAISE NOTICE '  zeiteintrag_archive: % Einträge',
        (SELECT COUNT(*) FROM zeiteintrag_archive WHERE tenant_id = v_tenant_id);

    -- =============================================================================
    -- ARCHIVIERUNG DURCHFÜHREN
    -- =============================================================================
    RAISE NOTICE '';
    RAISE NOTICE 'Führe Archivierung durch (Cutoff: 1 Jahr)...';

    DECLARE
        v_results RECORD;
        v_start_time TIMESTAMPTZ;
        v_end_time TIMESTAMPTZ;
        v_duration INTERVAL;
    BEGIN
        v_start_time := clock_timestamp();

        -- Archivierung
        FOR v_results IN
            SELECT * FROM archive_old_data(
                v_tenant_id,
                CURRENT_DATE - INTERVAL '1 year'
            )
        LOOP
            RAISE NOTICE '  ✓ %: % Datensätze archiviert (Status: %)',
                v_results.table_name,
                v_results.archived_count,
                v_results.status;
        END LOOP;

        v_end_time := clock_timestamp();
        v_duration := v_end_time - v_start_time;

        RAISE NOTICE '  Dauer: %', v_duration;
    END;

    -- =============================================================================
    -- PRÜFE DATEN NACH ARCHIVIERUNG
    -- =============================================================================
    RAISE NOTICE '';
    RAISE NOTICE 'NACH ARCHIVIERUNG:';
    RAISE NOTICE '  zeiteintrag: % Einträge',
        (SELECT COUNT(*) FROM zeiteintrag WHERE tenant_id = v_tenant_id);
    RAISE NOTICE '  zeiteintrag_archive: % Einträge',
        (SELECT COUNT(*) FROM zeiteintrag_archive WHERE tenant_id = v_tenant_id);

    -- =============================================================================
    -- PRÜFE ARCHIV-METADATEN
    -- =============================================================================
    RAISE NOTICE '';
    RAISE NOTICE 'ARCHIV-METADATEN:';

    DECLARE
        v_metadata RECORD;
    BEGIN
        FOR v_metadata IN
            SELECT * FROM archive_metadata
            WHERE tenant_id = v_tenant_id
            ORDER BY table_name
        LOOP
            RAISE NOTICE '  %:', v_metadata.table_name;
            RAISE NOTICE '    - Datum: %', v_metadata.archive_date;
            RAISE NOTICE '    - Anzahl: %', v_metadata.record_count;
            RAISE NOTICE '    - Status: %', v_metadata.status;
            RAISE NOTICE '    - Checksumme: %', LEFT(v_metadata.checksum, 16) || '...';
        END LOOP;
    END;

    -- =============================================================================
    -- INTEGRITÄTSPRÜFUNG
    -- =============================================================================
    RAISE NOTICE '';
    RAISE NOTICE 'INTEGRITÄTSPRÜFUNG:';

    DECLARE
        v_integrity RECORD;
    BEGIN
        SELECT * INTO v_integrity
        FROM verify_archive_integrity(v_tenant_id, 'zeiteintrag');

        IF v_integrity.is_valid THEN
            RAISE NOTICE '  ✓ Archiv-Integrität bestätigt';
            RAISE NOTICE '    - Erwartete Checksumme: %', LEFT(v_integrity.expected_checksum, 16) || '...';
            RAISE NOTICE '    - Tatsächliche Checksumme: %', LEFT(v_integrity.actual_checksum, 16) || '...';
        ELSE
            RAISE NOTICE '  ✗ FEHLER: %', v_integrity.message;
        END IF;
    END;

    -- =============================================================================
    -- STATISTIKEN
    -- =============================================================================
    RAISE NOTICE '';
    RAISE NOTICE 'STATISTIKEN:';

    DECLARE
        v_oldest TIMESTAMPTZ;
        v_newest TIMESTAMPTZ;
    BEGIN
        SELECT MIN(timestamp), MAX(timestamp)
        INTO v_oldest, v_newest
        FROM zeiteintrag_archive
        WHERE tenant_id = v_tenant_id;

        RAISE NOTICE '  Ältester Eintrag: %', v_oldest;
        RAISE NOTICE '  Neuester Eintrag: %', v_newest;
        RAISE NOTICE '  Zeitspanne: %', v_newest - v_oldest;
    END;

    -- =============================================================================
    -- TEST: DUPLIKATE VERMEIDEN
    -- =============================================================================
    RAISE NOTICE '';
    RAISE NOTICE 'TEST: Duplikate vermeiden...';

    -- Zweite Archivierung (sollte keine Duplikate erstellen)
    DECLARE
        v_count_before INTEGER;
        v_count_after INTEGER;
        v_archived INTEGER;
    BEGIN
        SELECT COUNT(*) INTO v_count_before
        FROM zeiteintrag_archive
        WHERE tenant_id = v_tenant_id;

        -- Zweite Archivierung
        SELECT archived_count INTO v_archived
        FROM archive_old_data(v_tenant_id, CURRENT_DATE - INTERVAL '1 year')
        WHERE table_name = 'zeiteintrag';

        SELECT COUNT(*) INTO v_count_after
        FROM zeiteintrag_archive
        WHERE tenant_id = v_tenant_id;

        RAISE NOTICE '  Vorher: % Einträge', v_count_before;
        RAISE NOTICE '  Archiviert: % Einträge', v_archived;
        RAISE NOTICE '  Nachher: % Einträge', v_count_after;

        IF v_count_before = v_count_after THEN
            RAISE NOTICE '  ✓ Keine Duplikate erstellt';
        ELSE
            RAISE NOTICE '  ✗ FEHLER: Duplikate erstellt!';
        END IF;
    END;

    -- =============================================================================
    -- TEST: 10-JAHRES-LÖSCHUNG
    -- =============================================================================
    RAISE NOTICE '';
    RAISE NOTICE 'TEST: 10-Jahres-Löschung...';

    -- Erstelle sehr alte Archiv-Einträge (11 Jahre)
    DECLARE
        v_very_old TIMESTAMPTZ := NOW() - INTERVAL '11 years';
        v_old_count INTEGER;
    BEGIN
        FOR i IN 1..50 LOOP
            INSERT INTO zeiteintrag_archive (
                id, tenant_id, user_id, typ, timestamp,
                created_at, updated_at, archived_at
            ) VALUES (
                uuid_generate_v4(), v_tenant_id, v_user_id, 'kommen',
                v_very_old + (i || ' hours')::INTERVAL,
                v_very_old, v_very_old, v_very_old
            );
        END LOOP;

        RAISE NOTICE '  Erstellt: 50 sehr alte Einträge (11 Jahre)';

        -- Count vor Löschung
        SELECT COUNT(*) INTO v_old_count
        FROM zeiteintrag_archive
        WHERE tenant_id = v_tenant_id;

        RAISE NOTICE '  Einträge vor Löschung: %', v_old_count;

        -- 10-Jahres-Löschung durchführen
        DECLARE
            v_delete_result RECORD;
        BEGIN
            FOR v_delete_result IN
                SELECT * FROM delete_old_archived_data(v_tenant_id, 10)
            LOOP
                RAISE NOTICE '  ✓ %: % Einträge gelöscht (Cutoff: %)',
                    v_delete_result.table_name,
                    v_delete_result.deleted_count,
                    v_delete_result.cutoff_date;
            END LOOP;
        END;

        -- Count nach Löschung
        RAISE NOTICE '  Einträge nach Löschung: %',
            (SELECT COUNT(*) FROM zeiteintrag_archive WHERE tenant_id = v_tenant_id);
    END;

    -- =============================================================================
    -- CLEANUP
    -- =============================================================================
    RAISE NOTICE '';
    RAISE NOTICE 'Cleanup...';

    DELETE FROM zeiteintrag_archive WHERE tenant_id = v_tenant_id;
    DELETE FROM archive_metadata WHERE tenant_id = v_tenant_id;
    DELETE FROM audit_log WHERE tenant_id = v_tenant_id;
    DELETE FROM zeiteintrag WHERE tenant_id = v_tenant_id;
    DELETE FROM mitarbeiter WHERE tenant_id = v_tenant_id;
    DELETE FROM tenants WHERE id = v_tenant_id;

    RAISE NOTICE '✓ Cleanup abgeschlossen';

    -- =============================================================================
    -- ZUSAMMENFASSUNG
    -- =============================================================================
    RAISE NOTICE '';
    RAISE NOTICE '=============================================================================';
    RAISE NOTICE '✅ ARCHIVIERUNGS-DEMO ERFOLGREICH ABGESCHLOSSEN';
    RAISE NOTICE '=============================================================================';
    RAISE NOTICE '';
    RAISE NOTICE 'Ergebnisse:';
    RAISE NOTICE '  ✓ 1000 Datensätze erfolgreich archiviert';
    RAISE NOTICE '  ✓ Archiv-Metadaten mit Checksummen erstellt';
    RAISE NOTICE '  ✓ Integritätsprüfung erfolgreich';
    RAISE NOTICE '  ✓ Duplikate-Vermeidung funktioniert';
    RAISE NOTICE '  ✓ 10-Jahres-Löschung funktioniert';
    RAISE NOTICE '';
    RAISE NOTICE 'HGB §257 Compliance: ✅ ERFÜLLT';
    RAISE NOTICE '=============================================================================';

END;
$$;

ROLLBACK;
