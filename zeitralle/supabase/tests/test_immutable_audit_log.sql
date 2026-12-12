-- =============================================================================
-- TIMESTAMPS - TESTS FÜR IMMUTABLE AUDIT LOG
-- Test-Suite: test_immutable_audit_log.sql
-- Autor: Ralle
-- Datum: 2025-01-19
-- =============================================================================

-- Cleanup: Test-Tenant erstellen
DO $$
DECLARE
    v_test_tenant_id UUID;
    v_test_user_id UUID;
BEGIN
    -- Erstelle Test-Tenant
    INSERT INTO tenants (name, slug)
    VALUES ('Test Firma GmbH', 'test-firma-audit')
    RETURNING id INTO v_test_tenant_id;

    -- Erstelle Test-User
    INSERT INTO mitarbeiter (tenant_id, email, name, rolle)
    VALUES (v_test_tenant_id, 'test@audit.de', 'Test User', 'admin')
    RETURNING id INTO v_test_user_id;

    -- Speichere IDs für nachfolgende Tests
    CREATE TEMP TABLE test_context (
        tenant_id UUID,
        user_id UUID
    );

    INSERT INTO test_context VALUES (v_test_tenant_id, v_test_user_id);

    RAISE NOTICE 'Test-Tenant erstellt: %', v_test_tenant_id;
    RAISE NOTICE 'Test-User erstellt: %', v_test_user_id;
END $$;

-- =============================================================================
-- TEST 1: INSERT funktioniert (Append-Only erlaubt INSERT)
-- =============================================================================

DO $$
DECLARE
    v_tenant_id UUID;
    v_user_id UUID;
    v_entry_id UUID;
    v_test_entity_id UUID := uuid_generate_v4();
BEGIN
    SELECT tenant_id, user_id INTO v_tenant_id, v_user_id FROM test_context;

    -- Set session variables für RLS
    PERFORM set_config('app.current_tenant_id', v_tenant_id::TEXT, false);
    PERFORM set_config('app.current_user_id', v_user_id::TEXT, false);

    -- Test: INSERT sollte funktionieren
    INSERT INTO audit_log (
        tenant_id,
        user_id,
        aktion,
        entitaet_typ,
        entitaet_id,
        neuer_wert
    ) VALUES (
        v_tenant_id,
        v_user_id,
        'test_clockin',
        'zeiteintrag',
        v_test_entity_id,
        '{"timestamp": "2025-01-19T10:00:00Z"}'::jsonb
    )
    RETURNING id INTO v_entry_id;

    RAISE NOTICE '✅ TEST 1 PASSED: INSERT erfolgreich (Entry ID: %)', v_entry_id;

EXCEPTION
    WHEN OTHERS THEN
        RAISE EXCEPTION '❌ TEST 1 FAILED: INSERT nicht möglich - %', SQLERRM;
END $$;

-- =============================================================================
-- TEST 2: Hash wird automatisch berechnet (Trigger funktioniert)
-- =============================================================================

DO $$
DECLARE
    v_tenant_id UUID;
    v_user_id UUID;
    v_entry RECORD;
    v_test_entity_id UUID := uuid_generate_v4();
BEGIN
    SELECT tenant_id, user_id INTO v_tenant_id, v_user_id FROM test_context;

    -- Set session variables
    PERFORM set_config('app.current_tenant_id', v_tenant_id::TEXT, false);
    PERFORM set_config('app.current_user_id', v_user_id::TEXT, false);

    -- INSERT Entry
    INSERT INTO audit_log (
        tenant_id,
        user_id,
        aktion,
        entitaet_typ,
        entitaet_id,
        neuer_wert
    ) VALUES (
        v_tenant_id,
        v_user_id,
        'test_action',
        'test_entity',
        v_test_entity_id,
        '{"test": "data"}'::jsonb
    );

    -- Prüfe ob Hash gesetzt wurde
    SELECT * INTO v_entry
    FROM audit_log
    WHERE tenant_id = v_tenant_id
      AND entitaet_id = v_test_entity_id;

    -- Assertions
    IF v_entry.current_hash IS NULL THEN
        RAISE EXCEPTION '❌ TEST 2 FAILED: current_hash wurde nicht gesetzt';
    END IF;

    IF v_entry.previous_hash IS NULL THEN
        RAISE EXCEPTION '❌ TEST 2 FAILED: previous_hash wurde nicht gesetzt';
    END IF;

    IF LENGTH(v_entry.current_hash) != 64 THEN
        RAISE EXCEPTION '❌ TEST 2 FAILED: current_hash hat falsche Länge (% statt 64)', LENGTH(v_entry.current_hash);
    END IF;

    RAISE NOTICE '✅ TEST 2 PASSED: Hash automatisch berechnet (Hash: %...)', LEFT(v_entry.current_hash, 16);

END $$;

-- =============================================================================
-- TEST 3: Genesis Block (Erster Eintrag hat previous_hash = 'GENESIS')
-- =============================================================================

DO $$
DECLARE
    v_tenant_id UUID;
    v_first_entry RECORD;
BEGIN
    SELECT tenant_id INTO v_tenant_id FROM test_context;

    -- Hole ersten Eintrag (niedrigste sequence_number)
    SELECT * INTO v_first_entry
    FROM audit_log
    WHERE tenant_id = v_tenant_id
    ORDER BY sequence_number ASC
    LIMIT 1;

    -- Assertion
    IF v_first_entry.previous_hash != 'GENESIS' THEN
        RAISE EXCEPTION '❌ TEST 3 FAILED: Genesis Block hat previous_hash = % (erwartet: GENESIS)', v_first_entry.previous_hash;
    END IF;

    RAISE NOTICE '✅ TEST 3 PASSED: Genesis Block korrekt (previous_hash = GENESIS)';

END $$;

-- =============================================================================
-- TEST 4: Hash-Chain korrekt (previous_hash zeigt auf vorherigen Entry)
-- =============================================================================

DO $$
DECLARE
    v_tenant_id UUID;
    v_user_id UUID;
    v_entry1_hash TEXT;
    v_entry2_prev_hash TEXT;
    v_test_entity_id1 UUID := uuid_generate_v4();
    v_test_entity_id2 UUID := uuid_generate_v4();
BEGIN
    SELECT tenant_id, user_id INTO v_tenant_id, v_user_id FROM test_context;

    PERFORM set_config('app.current_tenant_id', v_tenant_id::TEXT, false);
    PERFORM set_config('app.current_user_id', v_user_id::TEXT, false);

    -- INSERT Entry 1
    INSERT INTO audit_log (
        tenant_id, user_id, aktion, entitaet_typ, entitaet_id, neuer_wert
    ) VALUES (
        v_tenant_id, v_user_id, 'chain_test_1', 'test', v_test_entity_id1, '{}'::jsonb
    );

    -- Hole Hash von Entry 1
    SELECT current_hash INTO v_entry1_hash
    FROM audit_log
    WHERE entitaet_id = v_test_entity_id1;

    -- INSERT Entry 2
    INSERT INTO audit_log (
        tenant_id, user_id, aktion, entitaet_typ, entitaet_id, neuer_wert
    ) VALUES (
        v_tenant_id, v_user_id, 'chain_test_2', 'test', v_test_entity_id2, '{}'::jsonb
    );

    -- Hole previous_hash von Entry 2
    SELECT previous_hash INTO v_entry2_prev_hash
    FROM audit_log
    WHERE entitaet_id = v_test_entity_id2;

    -- Assertion: previous_hash von Entry 2 muss gleich current_hash von Entry 1 sein
    IF v_entry2_prev_hash != v_entry1_hash THEN
        RAISE EXCEPTION '❌ TEST 4 FAILED: Hash-Chain unterbrochen! Entry2.previous_hash (%) != Entry1.current_hash (%)',
            v_entry2_prev_hash, v_entry1_hash;
    END IF;

    RAISE NOTICE '✅ TEST 4 PASSED: Hash-Chain korrekt verknüpft';

END $$;

-- =============================================================================
-- TEST 5: UPDATE blockiert (RLS verhindert UPDATE)
-- =============================================================================

DO $$
DECLARE
    v_tenant_id UUID;
    v_user_id UUID;
    v_entry_id UUID;
    v_test_entity_id UUID := uuid_generate_v4();
BEGIN
    SELECT tenant_id, user_id INTO v_tenant_id, v_user_id FROM test_context;

    PERFORM set_config('app.current_tenant_id', v_tenant_id::TEXT, false);
    PERFORM set_config('app.current_user_id', v_user_id::TEXT, false);

    -- INSERT Entry
    INSERT INTO audit_log (
        tenant_id, user_id, aktion, entitaet_typ, entitaet_id, neuer_wert
    ) VALUES (
        v_tenant_id, v_user_id, 'update_test', 'test', v_test_entity_id, '{}'::jsonb
    )
    RETURNING id INTO v_entry_id;

    -- Versuche UPDATE (sollte durch RLS blockiert werden)
    BEGIN
        UPDATE audit_log
        SET aktion = 'modified'
        WHERE id = v_entry_id;

        -- Wenn wir hier ankommen, ist der Test fehlgeschlagen
        RAISE EXCEPTION '❌ TEST 5 FAILED: UPDATE wurde NICHT blockiert!';

    EXCEPTION
        WHEN insufficient_privilege THEN
            RAISE NOTICE '✅ TEST 5 PASSED: UPDATE korrekt blockiert (RLS)';
        WHEN OTHERS THEN
            -- Andere Fehler sind auch OK (Policy blockiert)
            IF SQLERRM LIKE '%policy%' OR SQLERRM LIKE '%permission%' THEN
                RAISE NOTICE '✅ TEST 5 PASSED: UPDATE korrekt blockiert (%)' , SQLERRM;
            ELSE
                RAISE EXCEPTION '❌ TEST 5 FAILED: Unerwarteter Fehler - %', SQLERRM;
            END IF;
    END;

END $$;

-- =============================================================================
-- TEST 6: DELETE blockiert (RLS verhindert DELETE)
-- =============================================================================

DO $$
DECLARE
    v_tenant_id UUID;
    v_user_id UUID;
    v_entry_id UUID;
    v_test_entity_id UUID := uuid_generate_v4();
BEGIN
    SELECT tenant_id, user_id INTO v_tenant_id, v_user_id FROM test_context;

    PERFORM set_config('app.current_tenant_id', v_tenant_id::TEXT, false);
    PERFORM set_config('app.current_user_id', v_user_id::TEXT, false);

    -- INSERT Entry
    INSERT INTO audit_log (
        tenant_id, user_id, aktion, entitaet_typ, entitaet_id, neuer_wert
    ) VALUES (
        v_tenant_id, v_user_id, 'delete_test', 'test', v_test_entity_id, '{}'::jsonb
    )
    RETURNING id INTO v_entry_id;

    -- Versuche DELETE (sollte durch RLS blockiert werden)
    BEGIN
        DELETE FROM audit_log WHERE id = v_entry_id;

        -- Wenn wir hier ankommen, ist der Test fehlgeschlagen
        RAISE EXCEPTION '❌ TEST 6 FAILED: DELETE wurde NICHT blockiert!';

    EXCEPTION
        WHEN insufficient_privilege THEN
            RAISE NOTICE '✅ TEST 6 PASSED: DELETE korrekt blockiert (RLS)';
        WHEN OTHERS THEN
            -- Andere Fehler sind auch OK (Policy blockiert)
            IF SQLERRM LIKE '%policy%' OR SQLERRM LIKE '%permission%' THEN
                RAISE NOTICE '✅ TEST 6 PASSED: DELETE korrekt blockiert (%)' , SQLERRM;
            ELSE
                RAISE EXCEPTION '❌ TEST 6 FAILED: Unerwarteter Fehler - %', SQLERRM;
            END IF;
    END;

END $$;

-- =============================================================================
-- TEST 7: Integrity Check erkennt VALIDE Chain
-- =============================================================================

DO $$
DECLARE
    v_tenant_id UUID;
    v_invalid_count INTEGER;
BEGIN
    SELECT tenant_id INTO v_tenant_id FROM test_context;

    -- Prüfe Integrität (sollte alles valid sein)
    SELECT COUNT(*) INTO v_invalid_count
    FROM verify_audit_log_integrity(v_tenant_id)
    WHERE is_valid = false;

    IF v_invalid_count > 0 THEN
        RAISE EXCEPTION '❌ TEST 7 FAILED: % ungültige Einträge gefunden (erwartet: 0)', v_invalid_count;
    END IF;

    RAISE NOTICE '✅ TEST 7 PASSED: Integrity Check erkennt valide Chain';

END $$;

-- =============================================================================
-- TEST 8: Integrity Check erkennt MANIPULATION
-- =============================================================================

DO $$
DECLARE
    v_tenant_id UUID;
    v_entry_id UUID;
    v_invalid_count INTEGER;
    v_test_entity_id UUID := uuid_generate_v4();
BEGIN
    SELECT tenant_id INTO v_tenant_id FROM test_context;

    -- Deaktiviere RLS temporär (als Superuser)
    ALTER TABLE audit_log DISABLE ROW LEVEL SECURITY;

    -- Erstelle Entry
    INSERT INTO audit_log (
        tenant_id, aktion, entitaet_typ, entitaet_id, neuer_wert
    ) VALUES (
        v_tenant_id, 'tamper_test', 'test', v_test_entity_id, '{}'::jsonb
    )
    RETURNING id INTO v_entry_id;

    -- MANIPULIERE den Hash (simuliert Angriff)
    UPDATE audit_log
    SET current_hash = 'MANIPULATED_HASH_123456'
    WHERE id = v_entry_id;

    -- Aktiviere RLS wieder
    ALTER TABLE audit_log ENABLE ROW LEVEL SECURITY;

    -- Prüfe Integrität (sollte Manipulation erkennen)
    SELECT COUNT(*) INTO v_invalid_count
    FROM verify_audit_log_integrity(v_tenant_id)
    WHERE is_valid = false;

    IF v_invalid_count = 0 THEN
        RAISE EXCEPTION '❌ TEST 8 FAILED: Manipulation wurde NICHT erkannt!';
    END IF;

    RAISE NOTICE '✅ TEST 8 PASSED: Integrity Check erkennt Manipulation (% ungültige Einträge)', v_invalid_count;

    -- Cleanup: Lösche manipulierten Entry (als Superuser)
    ALTER TABLE audit_log DISABLE ROW LEVEL SECURITY;
    DELETE FROM audit_log WHERE id = v_entry_id;
    ALTER TABLE audit_log ENABLE ROW LEVEL SECURITY;

END $$;

-- =============================================================================
-- TEST 9: Health Check Function
-- =============================================================================

DO $$
DECLARE
    v_tenant_id UUID;
    v_health RECORD;
BEGIN
    SELECT tenant_id INTO v_tenant_id FROM test_context;

    -- Rufe Health Check auf
    SELECT * INTO v_health
    FROM audit_log_health_check(v_tenant_id);

    -- Assertions
    IF v_health.total_entries IS NULL THEN
        RAISE EXCEPTION '❌ TEST 9 FAILED: Health Check liefert keine Daten';
    END IF;

    IF v_health.integrity_percentage < 0 OR v_health.integrity_percentage > 100 THEN
        RAISE EXCEPTION '❌ TEST 9 FAILED: Ungültiger Integritätswert: %', v_health.integrity_percentage;
    END IF;

    RAISE NOTICE '✅ TEST 9 PASSED: Health Check funktioniert (% Einträge, % %% Integrität)',
        v_health.total_entries, v_health.integrity_percentage;

END $$;

-- =============================================================================
-- TEST 10: Audit Log Chain View
-- =============================================================================

DO $$
DECLARE
    v_tenant_id UUID;
    v_view_count INTEGER;
BEGIN
    SELECT tenant_id INTO v_tenant_id FROM test_context;

    -- Prüfe ob View funktioniert
    SELECT COUNT(*) INTO v_view_count
    FROM audit_log_chain_view
    WHERE tenant_id = v_tenant_id;

    IF v_view_count = 0 THEN
        RAISE EXCEPTION '❌ TEST 10 FAILED: View liefert keine Daten';
    END IF;

    RAISE NOTICE '✅ TEST 10 PASSED: Audit Log Chain View funktioniert (% Einträge)', v_view_count;

END $$;

-- =============================================================================
-- CLEANUP
-- =============================================================================

DO $$
DECLARE
    v_tenant_id UUID;
BEGIN
    SELECT tenant_id INTO v_tenant_id FROM test_context;

    -- Lösche Test-Tenant (CASCADE löscht alle abhängigen Einträge)
    ALTER TABLE audit_log DISABLE ROW LEVEL SECURITY;
    DELETE FROM tenants WHERE id = v_tenant_id;
    ALTER TABLE audit_log ENABLE ROW LEVEL SECURITY;

    RAISE NOTICE 'Cleanup abgeschlossen: Test-Tenant gelöscht';
END $$;

-- =============================================================================
-- SUMMARY
-- =============================================================================

DO $$
BEGIN
    RAISE NOTICE '';
    RAISE NOTICE '=============================================================================';
    RAISE NOTICE 'IMMUTABLE AUDIT LOG TEST SUITE - ALLE TESTS ABGESCHLOSSEN';
    RAISE NOTICE '=============================================================================';
    RAISE NOTICE '';
    RAISE NOTICE 'Getestet:';
    RAISE NOTICE '  ✅ INSERT funktioniert (Append-Only)';
    RAISE NOTICE '  ✅ Hash wird automatisch berechnet';
    RAISE NOTICE '  ✅ Genesis Block korrekt';
    RAISE NOTICE '  ✅ Hash-Chain korrekt verknüpft';
    RAISE NOTICE '  ✅ UPDATE blockiert (RLS)';
    RAISE NOTICE '  ✅ DELETE blockiert (RLS)';
    RAISE NOTICE '  ✅ Integrity Check erkennt valide Chain';
    RAISE NOTICE '  ✅ Integrity Check erkennt Manipulation';
    RAISE NOTICE '  ✅ Health Check funktioniert';
    RAISE NOTICE '  ✅ Audit Log Chain View funktioniert';
    RAISE NOTICE '';
    RAISE NOTICE '=============================================================================';
END $$;
