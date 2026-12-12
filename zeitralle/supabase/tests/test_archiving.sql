-- =============================================================================
-- TIMESTAMPS - ARCHIVIERUNGS-TESTS
-- Test Suite für 10-Jahres-Archivierung (HGB §257)
-- =============================================================================

BEGIN;

-- Setup: Create test tenant and user
DO $$
DECLARE
    v_tenant_id UUID := '11111111-1111-1111-1111-111111111111';
    v_user_id UUID := '22222222-2222-2222-2222-222222222222';
    v_entry_id UUID;
    v_old_timestamp TIMESTAMPTZ;
    v_count INTEGER;
BEGIN

    -- Cleanup
    DELETE FROM zeiteintrag_archive WHERE tenant_id = v_tenant_id;
    DELETE FROM archive_metadata WHERE tenant_id = v_tenant_id;
    DELETE FROM zeiteintrag WHERE tenant_id = v_tenant_id;
    DELETE FROM mitarbeiter WHERE tenant_id = v_tenant_id;
    DELETE FROM tenants WHERE id = v_tenant_id;

    -- Create test tenant
    INSERT INTO tenants (id, name, slug, is_active)
    VALUES (v_tenant_id, 'Archive Test Firma', 'archive-test', true);

    -- Create test user
    INSERT INTO mitarbeiter (id, tenant_id, email, name, rolle, is_active)
    VALUES (v_user_id, v_tenant_id, 'archive@example.de', 'Archive Test User', 'admin', true);

    -- =============================================================================
    -- TEST 1: Archivierung von alten Zeiteinträgen
    -- =============================================================================
    RAISE NOTICE 'TEST 1: Archivierung von alten Zeiteinträgen';

    -- Erstelle Zeiteinträge (2 Jahre alt)
    v_old_timestamp := NOW() - INTERVAL '2 years';

    FOR i IN 1..5 LOOP
        v_entry_id := uuid_generate_v4();
        INSERT INTO zeiteintrag (
            id, tenant_id, user_id, typ, timestamp, created_at, updated_at
        ) VALUES (
            v_entry_id, v_tenant_id, v_user_id,
            CASE WHEN i % 2 = 0 THEN 'kommen' ELSE 'gehen' END,
            v_old_timestamp + (i || ' hours')::INTERVAL,
            NOW(), NOW()
        );
    END LOOP;

    -- Archivierung durchführen
    PERFORM archive_old_data(v_tenant_id, CURRENT_DATE - INTERVAL '1 year');

    -- Prüfe Archiv-Count
    SELECT COUNT(*) INTO v_count
    FROM zeiteintrag_archive
    WHERE tenant_id = v_tenant_id;

    IF v_count = 5 THEN
        RAISE NOTICE '  ✓ 5 Zeiteinträge erfolgreich archiviert';
    ELSE
        RAISE EXCEPTION '  ✗ FEHLER: Erwartet 5 archivierte Einträge, gefunden: %', v_count;
    END IF;

    -- =============================================================================
    -- TEST 2: Archive sind Read-Only (RLS Policy)
    -- =============================================================================
    RAISE NOTICE 'TEST 2: Archive sind Read-Only';

    -- Versuche UPDATE (sollte fehlschlagen durch RLS)
    BEGIN
        UPDATE zeiteintrag_archive
        SET typ = 'pause_start'
        WHERE tenant_id = v_tenant_id;

        -- Wenn wir hier ankommen, ist der Test fehlgeschlagen
        RAISE EXCEPTION '  ✗ FEHLER: UPDATE sollte durch RLS blockiert sein!';
    EXCEPTION WHEN insufficient_privilege THEN
        RAISE NOTICE '  ✓ UPDATE korrekt blockiert durch RLS';
    END;

    -- Versuche DELETE (sollte fehlschlagen durch RLS)
    BEGIN
        DELETE FROM zeiteintrag_archive
        WHERE tenant_id = v_tenant_id;

        RAISE EXCEPTION '  ✗ FEHLER: DELETE sollte durch RLS blockiert sein!';
    EXCEPTION WHEN insufficient_privilege THEN
        RAISE NOTICE '  ✓ DELETE korrekt blockiert durch RLS';
    END;

    -- =============================================================================
    -- TEST 3: Archivierungs-Metadaten erstellt
    -- =============================================================================
    RAISE NOTICE 'TEST 3: Archivierungs-Metadaten erstellt';

    SELECT COUNT(*) INTO v_count
    FROM archive_metadata
    WHERE tenant_id = v_tenant_id
      AND table_name = 'zeiteintrag'
      AND status = 'completed';

    IF v_count >= 1 THEN
        RAISE NOTICE '  ✓ Archivierungs-Metadaten korrekt erstellt';
    ELSE
        RAISE EXCEPTION '  ✗ FEHLER: Keine Metadaten gefunden';
    END IF;

    -- Prüfe Checksumme vorhanden
    IF EXISTS (
        SELECT 1 FROM archive_metadata
        WHERE tenant_id = v_tenant_id
          AND table_name = 'zeiteintrag'
          AND checksum IS NOT NULL
    ) THEN
        RAISE NOTICE '  ✓ Checksumme für Integrität vorhanden';
    ELSE
        RAISE EXCEPTION '  ✗ FEHLER: Checksumme fehlt';
    END IF;

    -- =============================================================================
    -- TEST 4: Integritätsprüfung funktioniert
    -- =============================================================================
    RAISE NOTICE 'TEST 4: Integritätsprüfung';

    DECLARE
        v_integrity_result RECORD;
    BEGIN
        SELECT * INTO v_integrity_result
        FROM verify_archive_integrity(v_tenant_id, 'zeiteintrag');

        IF v_integrity_result.is_valid THEN
            RAISE NOTICE '  ✓ Archiv-Integrität bestätigt';
        ELSE
            RAISE EXCEPTION '  ✗ FEHLER: Integritätsprüfung fehlgeschlagen: %',
                v_integrity_result.message;
        END IF;
    END;

    -- =============================================================================
    -- TEST 5: Duplikate werden verhindert
    -- =============================================================================
    RAISE NOTICE 'TEST 5: Duplikate werden verhindert';

    -- Zweite Archivierung (sollte keine Duplikate erstellen)
    PERFORM archive_old_data(v_tenant_id, CURRENT_DATE - INTERVAL '1 year');

    SELECT COUNT(*) INTO v_count
    FROM zeiteintrag_archive
    WHERE tenant_id = v_tenant_id;

    IF v_count = 5 THEN
        RAISE NOTICE '  ✓ Keine Duplikate erstellt (immer noch 5 Einträge)';
    ELSE
        RAISE EXCEPTION '  ✗ FEHLER: Duplikate erstellt! Anzahl: %', v_count;
    END IF;

    -- =============================================================================
    -- TEST 6: 10-Jahres-Löschung
    -- =============================================================================
    RAISE NOTICE 'TEST 6: 10-Jahres-Löschung';

    -- Erstelle sehr alte Archiv-Einträge (11 Jahre alt)
    DECLARE
        v_very_old_timestamp TIMESTAMPTZ := NOW() - INTERVAL '11 years';
    BEGIN
        FOR i IN 1..3 LOOP
            v_entry_id := uuid_generate_v4();
            INSERT INTO zeiteintrag_archive (
                id, tenant_id, user_id, typ, timestamp,
                created_at, updated_at, archived_at
            ) VALUES (
                v_entry_id, v_tenant_id, v_user_id, 'kommen',
                v_very_old_timestamp + (i || ' hours')::INTERVAL,
                v_very_old_timestamp, v_very_old_timestamp, v_very_old_timestamp
            );
        END LOOP;

        -- Count vor Löschung
        SELECT COUNT(*) INTO v_count
        FROM zeiteintrag_archive
        WHERE tenant_id = v_tenant_id;

        RAISE NOTICE '  Einträge vor Löschung: %', v_count;

        -- 10-Jahres-Löschung durchführen
        PERFORM delete_old_archived_data(v_tenant_id, 10);

        -- Count nach Löschung
        SELECT COUNT(*) INTO v_count
        FROM zeiteintrag_archive
        WHERE tenant_id = v_tenant_id;

        RAISE NOTICE '  Einträge nach Löschung: %', v_count;

        -- Nur die alten (11 Jahre) sollten gelöscht sein, die 2 Jahre alten bleiben
        IF v_count = 5 THEN
            RAISE NOTICE '  ✓ 10-Jahres-Löschung erfolgreich (3 alte Einträge gelöscht)';
        ELSE
            RAISE EXCEPTION '  ✗ FEHLER: Falsche Anzahl nach Löschung: %', v_count;
        END IF;
    END;

    -- =============================================================================
    -- TEST 7: Audit-Log für Löschung
    -- =============================================================================
    RAISE NOTICE 'TEST 7: Audit-Log für 10-Jahres-Löschung';

    IF EXISTS (
        SELECT 1 FROM audit_log
        WHERE tenant_id = v_tenant_id
          AND aktion = 'archive_deletion_10y'
          AND entitaet_typ = 'zeiteintrag_archive'
    ) THEN
        RAISE NOTICE '  ✓ Audit-Log für Löschung erstellt';
    ELSE
        RAISE EXCEPTION '  ✗ FEHLER: Audit-Log für Löschung fehlt';
    END IF;

    -- =============================================================================
    -- CLEANUP
    -- =============================================================================
    DELETE FROM zeiteintrag_archive WHERE tenant_id = v_tenant_id;
    DELETE FROM archive_metadata WHERE tenant_id = v_tenant_id;
    DELETE FROM audit_log WHERE tenant_id = v_tenant_id;
    DELETE FROM zeiteintrag WHERE tenant_id = v_tenant_id;
    DELETE FROM mitarbeiter WHERE tenant_id = v_tenant_id;
    DELETE FROM tenants WHERE id = v_tenant_id;

    RAISE NOTICE '';
    RAISE NOTICE '=============================================================================';
    RAISE NOTICE '✓ ALLE ARCHIVIERUNGS-TESTS ERFOLGREICH!';
    RAISE NOTICE '=============================================================================';

END;
$$;

ROLLBACK;
