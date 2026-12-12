-- =============================================================================
-- TIMESTAMPS - SECURITY FIXES TESTS
-- Test File: test_security_fixes.sql
-- Purpose: Validate 20250119_003_security_fixes.sql implementation
-- =============================================================================

-- =============================================================================
-- TEST SETUP
-- =============================================================================

-- Create test tenant if not exists
DO $$
DECLARE
    v_tenant_id uuid;
    v_user_id uuid;
    v_auftrag_id uuid;
BEGIN
    -- Create test tenant
    INSERT INTO tenants (id, name, slug, is_active)
    VALUES (
        '00000000-0000-0000-0000-000000000001',
        'Test Tenant',
        'test-tenant',
        true
    )
    ON CONFLICT (id) DO NOTHING;

    v_tenant_id := '00000000-0000-0000-0000-000000000001';

    -- Create tenant settings (5-minute rounding)
    INSERT INTO tenant_settings (tenant_id, rundung)
    VALUES (v_tenant_id, '5_min')
    ON CONFLICT (tenant_id) DO UPDATE SET rundung = '5_min';

    -- Create test user
    INSERT INTO mitarbeiter (
        id,
        tenant_id,
        auth_user_id,
        email,
        name,
        vorname,
        nachname,
        rolle,
        is_active
    )
    VALUES (
        '00000000-0000-0000-0000-000000000002',
        v_tenant_id,
        '00000000-0000-0000-0000-000000000003',
        'test@example.com',
        'Test User',
        'Test',
        'User',
        'mitarbeiter',
        true
    )
    ON CONFLICT (id) DO UPDATE SET is_active = true;

    v_user_id := '00000000-0000-0000-0000-000000000002';

    -- Create test auftrag
    INSERT INTO auftraege (id, tenant_id, name, nummer, status)
    VALUES (
        '00000000-0000-0000-0000-000000000004',
        v_tenant_id,
        'Test Baustelle',
        'TEST-001',
        'aktiv'
    )
    ON CONFLICT (id) DO NOTHING;

    RAISE NOTICE '✓ Test data setup complete';
END $$;

-- =============================================================================
-- TEST 1: Server Timestamp Enforcement
-- =============================================================================

DO $$
DECLARE
    v_inserted_timestamp timestamptz;
    v_client_timestamp timestamptz := '2020-01-01 00:00:00+00'::timestamptz;
    v_zeiteintrag_id uuid;
BEGIN
    RAISE NOTICE '';
    RAISE NOTICE '=== TEST 1: Server Timestamp Enforcement ===';

    -- Insert with old client timestamp
    INSERT INTO zeiteintrag (
        tenant_id,
        user_id,
        typ,
        timestamp
    )
    VALUES (
        '00000000-0000-0000-0000-000000000001',
        '00000000-0000-0000-0000-000000000002',
        'kommen',
        v_client_timestamp  -- Trying to set old timestamp
    )
    RETURNING id, timestamp INTO v_zeiteintrag_id, v_inserted_timestamp;

    -- Validate: Timestamp should be NOW(), not client value
    IF ABS(EXTRACT(EPOCH FROM (v_inserted_timestamp - NOW()))) < 5 THEN
        RAISE NOTICE '✓ TEST 1 PASSED: Server timestamp enforced';
        RAISE NOTICE '  Client sent: %', v_client_timestamp;
        RAISE NOTICE '  Server set:  %', v_inserted_timestamp;
    ELSE
        RAISE WARNING '✗ TEST 1 FAILED: Client timestamp was not overridden!';
        RAISE WARNING '  Expected: NOW() (within 5s)';
        RAISE WARNING '  Got: %', v_inserted_timestamp;
    END IF;

    -- Cleanup
    DELETE FROM zeiteintrag WHERE id = v_zeiteintrag_id;

EXCEPTION
    WHEN OTHERS THEN
        RAISE WARNING '✗ TEST 1 FAILED with exception: %', SQLERRM;
END $$;

-- =============================================================================
-- TEST 2: Rounding Logic Validation
-- =============================================================================

DO $$
DECLARE
    v_zeiteintrag_id uuid;
    v_timestamp timestamptz;
    v_timestamp_gerundet timestamptz;
    v_diff_seconds numeric;
BEGIN
    RAISE NOTICE '';
    RAISE NOTICE '=== TEST 2: Rounding Logic Validation ===';

    -- Test 2a: Valid rounding (within 30 minutes)
    BEGIN
        INSERT INTO zeiteintrag (
            tenant_id,
            user_id,
            typ
        )
        VALUES (
            '00000000-0000-0000-0000-000000000001',
            '00000000-0000-0000-0000-000000000002',
            'kommen'
        )
        RETURNING id, timestamp, timestamp_gerundet
        INTO v_zeiteintrag_id, v_timestamp, v_timestamp_gerundet;

        v_diff_seconds := ABS(EXTRACT(EPOCH FROM (v_timestamp_gerundet - v_timestamp)));

        IF v_diff_seconds <= 1800 THEN  -- 30 minutes
            RAISE NOTICE '✓ TEST 2a PASSED: Rounding within tolerance';
            RAISE NOTICE '  Original:  %', v_timestamp;
            RAISE NOTICE '  Rounded:   %', v_timestamp_gerundet;
            RAISE NOTICE '  Diff:      % seconds', v_diff_seconds;
        ELSE
            RAISE WARNING '✗ TEST 2a FAILED: Rounding exceeds 30 minutes';
            RAISE WARNING '  Diff: % seconds (max: 1800)', v_diff_seconds;
        END IF;

        DELETE FROM zeiteintrag WHERE id = v_zeiteintrag_id;

    EXCEPTION
        WHEN check_violation THEN
            RAISE WARNING '✗ TEST 2a FAILED: valid_rounding constraint violated';
        WHEN OTHERS THEN
            RAISE WARNING '✗ TEST 2a FAILED: %', SQLERRM;
    END;

    -- Test 2b: Invalid rounding should fail
    BEGIN
        -- Try to manually insert invalid rounded timestamp
        -- This should fail due to valid_rounding constraint
        INSERT INTO zeiteintrag (
            tenant_id,
            user_id,
            typ,
            timestamp,
            timestamp_gerundet
        )
        VALUES (
            '00000000-0000-0000-0000-000000000001',
            '00000000-0000-0000-0000-000000000002',
            'kommen',
            NOW(),
            NOW() + INTERVAL '2 hours'  -- Invalid: 2 hours difference
        );

        RAISE WARNING '✗ TEST 2b FAILED: Invalid rounding was accepted!';

    EXCEPTION
        WHEN check_violation THEN
            RAISE NOTICE '✓ TEST 2b PASSED: Invalid rounding rejected by constraint';
        WHEN OTHERS THEN
            RAISE WARNING '✗ TEST 2b FAILED with unexpected error: %', SQLERRM;
    END;

END $$;

-- =============================================================================
-- TEST 3: GPS Consent Validation
-- =============================================================================

DO $$
DECLARE
    v_zeiteintrag_id uuid;
BEGIN
    RAISE NOTICE '';
    RAISE NOTICE '=== TEST 3: GPS Consent Validation ===';

    -- Test 3a: GPS without consent should FAIL
    BEGIN
        INSERT INTO zeiteintrag (
            tenant_id,
            user_id,
            typ,
            gps_lat,
            gps_lng,
            gps_consent  -- false by default
        )
        VALUES (
            '00000000-0000-0000-0000-000000000001',
            '00000000-0000-0000-0000-000000000002',
            'kommen',
            52.520008,
            13.404954,
            false
        );

        RAISE WARNING '✗ TEST 3a FAILED: GPS without consent was accepted!';
        -- Cleanup if it somehow passed
        DELETE FROM zeiteintrag WHERE gps_lat = 52.520008;

    EXCEPTION
        WHEN check_violation THEN
            RAISE NOTICE '✓ TEST 3a PASSED: GPS without consent rejected';
        WHEN OTHERS THEN
            RAISE WARNING '✗ TEST 3a FAILED with unexpected error: %', SQLERRM;
    END;

    -- Test 3b: GPS without purpose should FAIL
    BEGIN
        INSERT INTO zeiteintrag (
            tenant_id,
            user_id,
            typ,
            gps_lat,
            gps_lng,
            gps_consent,
            gps_zweck
        )
        VALUES (
            '00000000-0000-0000-0000-000000000001',
            '00000000-0000-0000-0000-000000000002',
            'kommen',
            52.520008,
            13.404954,
            true,
            NULL  -- Missing purpose
        );

        RAISE WARNING '✗ TEST 3b FAILED: GPS without purpose was accepted!';
        DELETE FROM zeiteintrag WHERE gps_lat = 52.520008;

    EXCEPTION
        WHEN check_violation THEN
            RAISE NOTICE '✓ TEST 3b PASSED: GPS without purpose rejected';
        WHEN OTHERS THEN
            RAISE WARNING '✗ TEST 3b FAILED with unexpected error: %', SQLERRM;
    END;

    -- Test 3c: GPS with consent AND purpose should SUCCEED
    BEGIN
        INSERT INTO zeiteintrag (
            tenant_id,
            user_id,
            typ,
            gps_lat,
            gps_lng,
            gps_consent,
            gps_zweck
        )
        VALUES (
            '00000000-0000-0000-0000-000000000001',
            '00000000-0000-0000-0000-000000000002',
            'kommen',
            52.520008,
            13.404954,
            true,
            'Baustellenzuordnung'
        )
        RETURNING id INTO v_zeiteintrag_id;

        RAISE NOTICE '✓ TEST 3c PASSED: GPS with consent and purpose accepted';

        -- Cleanup
        DELETE FROM zeiteintrag WHERE id = v_zeiteintrag_id;

    EXCEPTION
        WHEN OTHERS THEN
            RAISE WARNING '✗ TEST 3c FAILED: Valid GPS insert failed: %', SQLERRM;
    END;

    -- Test 3d: No GPS should always work
    BEGIN
        INSERT INTO zeiteintrag (
            tenant_id,
            user_id,
            typ
        )
        VALUES (
            '00000000-0000-0000-0000-000000000001',
            '00000000-0000-0000-0000-000000000002',
            'gehen'
        )
        RETURNING id INTO v_zeiteintrag_id;

        RAISE NOTICE '✓ TEST 3d PASSED: Entry without GPS accepted';

        -- Cleanup
        DELETE FROM zeiteintrag WHERE id = v_zeiteintrag_id;

    EXCEPTION
        WHEN OTHERS THEN
            RAISE WARNING '✗ TEST 3d FAILED: %', SQLERRM;
    END;

END $$;

-- =============================================================================
-- TEST 4: RLS Helper Function Validation
-- =============================================================================

DO $$
DECLARE
    v_tenant_id uuid;
    v_inactive_tenant_id uuid;
    v_result uuid;
BEGIN
    RAISE NOTICE '';
    RAISE NOTICE '=== TEST 4: RLS Helper Function Validation ===';

    -- Test 4a: auth.tenant_id() with inactive tenant
    BEGIN
        -- Create inactive tenant
        INSERT INTO tenants (id, name, slug, is_active)
        VALUES (
            '00000000-0000-0000-0000-000000000099',
            'Inactive Tenant',
            'inactive-tenant',
            false
        )
        ON CONFLICT (id) DO UPDATE SET is_active = false;

        v_inactive_tenant_id := '00000000-0000-0000-0000-000000000099';

        -- Simulate JWT with inactive tenant
        -- Note: This test requires actual JWT context which we can't fully simulate
        -- Manual testing required in actual environment

        RAISE NOTICE '⚠ TEST 4a: Manual testing required (JWT context needed)';
        RAISE NOTICE '  Test: auth.tenant_id() should return NULL for inactive tenant';

    EXCEPTION
        WHEN OTHERS THEN
            RAISE WARNING '✗ TEST 4a FAILED: %', SQLERRM;
    END;

    -- Test 4b: Verify function exists and has correct signature
    BEGIN
        SELECT EXISTS (
            SELECT 1 FROM pg_proc p
            JOIN pg_namespace n ON p.pronamespace = n.oid
            WHERE n.nspname = 'auth'
            AND p.proname = 'tenant_id'
            AND p.prorettype = 'uuid'::regtype
        ) INTO v_result;

        IF v_result THEN
            RAISE NOTICE '✓ TEST 4b PASSED: auth.tenant_id() function exists';
        ELSE
            RAISE WARNING '✗ TEST 4b FAILED: auth.tenant_id() function not found';
        END IF;

    EXCEPTION
        WHEN OTHERS THEN
            RAISE WARNING '✗ TEST 4b FAILED: %', SQLERRM;
    END;

    -- Test 4c: Verify auth.user_id() exists
    BEGIN
        SELECT EXISTS (
            SELECT 1 FROM pg_proc p
            JOIN pg_namespace n ON p.pronamespace = n.oid
            WHERE n.nspname = 'auth'
            AND p.proname = 'user_id'
            AND p.prorettype = 'uuid'::regtype
        ) INTO v_result;

        IF v_result THEN
            RAISE NOTICE '✓ TEST 4c PASSED: auth.user_id() function exists';
        ELSE
            RAISE WARNING '✗ TEST 4c FAILED: auth.user_id() function not found';
        END IF;

    EXCEPTION
        WHEN OTHERS THEN
            RAISE WARNING '✗ TEST 4c FAILED: %', SQLERRM;
    END;

END $$;

-- =============================================================================
-- TEST 5: Audit Logging
-- =============================================================================

DO $$
DECLARE
    v_zeiteintrag_id uuid;
    v_audit_count integer;
    v_audit_aktion text;
BEGIN
    RAISE NOTICE '';
    RAISE NOTICE '=== TEST 5: Audit Logging ===';

    -- Test 5a: INSERT creates audit log
    BEGIN
        INSERT INTO zeiteintrag (
            tenant_id,
            user_id,
            typ
        )
        VALUES (
            '00000000-0000-0000-0000-000000000001',
            '00000000-0000-0000-0000-000000000002',
            'kommen'
        )
        RETURNING id INTO v_zeiteintrag_id;

        -- Check audit log
        SELECT COUNT(*), MAX(aktion)
        INTO v_audit_count, v_audit_aktion
        FROM audit_log
        WHERE entitaet_typ = 'zeiteintrag'
          AND entitaet_id = v_zeiteintrag_id;

        IF v_audit_count > 0 AND v_audit_aktion = 'clockin' THEN
            RAISE NOTICE '✓ TEST 5a PASSED: INSERT created audit log entry';
            RAISE NOTICE '  Aktion: %', v_audit_aktion;
        ELSE
            RAISE WARNING '✗ TEST 5a FAILED: Audit log not created or wrong action';
            RAISE WARNING '  Count: %, Aktion: %', v_audit_count, v_audit_aktion;
        END IF;

    EXCEPTION
        WHEN OTHERS THEN
            RAISE WARNING '✗ TEST 5a FAILED: %', SQLERRM;
    END;

    -- Test 5b: UPDATE creates audit log
    BEGIN
        UPDATE zeiteintrag
        SET notiz = 'Test update'
        WHERE id = v_zeiteintrag_id;

        SELECT COUNT(*), MAX(aktion)
        INTO v_audit_count, v_audit_aktion
        FROM audit_log
        WHERE entitaet_typ = 'zeiteintrag'
          AND entitaet_id = v_zeiteintrag_id
          AND aktion = 'edit_zeiteintrag';

        IF v_audit_count > 0 THEN
            RAISE NOTICE '✓ TEST 5b PASSED: UPDATE created audit log entry';
        ELSE
            RAISE WARNING '✗ TEST 5b FAILED: UPDATE audit log not created';
        END IF;

    EXCEPTION
        WHEN OTHERS THEN
            RAISE WARNING '✗ TEST 5b FAILED: %', SQLERRM;
    END;

    -- Test 5c: DELETE creates audit log
    BEGIN
        DELETE FROM zeiteintrag WHERE id = v_zeiteintrag_id;

        SELECT COUNT(*), MAX(aktion)
        INTO v_audit_count, v_audit_aktion
        FROM audit_log
        WHERE entitaet_typ = 'zeiteintrag'
          AND entitaet_id = v_zeiteintrag_id
          AND aktion = 'delete_zeiteintrag';

        IF v_audit_count > 0 THEN
            RAISE NOTICE '✓ TEST 5c PASSED: DELETE created audit log entry';
        ELSE
            RAISE WARNING '✗ TEST 5c FAILED: DELETE audit log not created';
        END IF;

    EXCEPTION
        WHEN OTHERS THEN
            RAISE WARNING '✗ TEST 5c FAILED: %', SQLERRM;
    END;

    -- Cleanup audit logs
    DELETE FROM audit_log
    WHERE entitaet_typ = 'zeiteintrag'
      AND entitaet_id = v_zeiteintrag_id;

END $$;

-- =============================================================================
-- TEST 6: Auto-Delete Old GPS Function
-- =============================================================================

DO $$
DECLARE
    v_old_id uuid;
    v_recent_id uuid;
    v_gps_count integer;
BEGIN
    RAISE NOTICE '';
    RAISE NOTICE '=== TEST 6: Auto-Delete Old GPS Function ===';

    -- Test 6a: Create old entry (11 years ago)
    BEGIN
        INSERT INTO zeiteintrag (
            tenant_id,
            user_id,
            typ,
            timestamp,
            gps_lat,
            gps_lng,
            gps_consent,
            gps_zweck
        )
        VALUES (
            '00000000-0000-0000-0000-000000000001',
            '00000000-0000-0000-0000-000000000002',
            'kommen',
            NOW() - INTERVAL '11 years',
            52.520008,
            13.404954,
            true,
            'Test purpose'
        )
        RETURNING id INTO v_old_id;

        -- Create recent entry (should not be deleted)
        INSERT INTO zeiteintrag (
            tenant_id,
            user_id,
            typ,
            gps_lat,
            gps_lng,
            gps_consent,
            gps_zweck
        )
        VALUES (
            '00000000-0000-0000-0000-000000000001',
            '00000000-0000-0000-0000-000000000002',
            'gehen',
            52.520008,
            13.404954,
            true,
            'Test purpose'
        )
        RETURNING id INTO v_recent_id;

        -- Run auto-delete function
        PERFORM auto_delete_old_gps();

        -- Check: Old entry should have NULL GPS
        SELECT COUNT(*)
        INTO v_gps_count
        FROM zeiteintrag
        WHERE id = v_old_id
          AND gps_lat IS NULL
          AND gps_lng IS NULL;

        IF v_gps_count = 1 THEN
            RAISE NOTICE '✓ TEST 6a PASSED: Old GPS data deleted';
        ELSE
            RAISE WARNING '✗ TEST 6a FAILED: Old GPS data not deleted';
        END IF;

        -- Check: Recent entry should still have GPS
        SELECT COUNT(*)
        INTO v_gps_count
        FROM zeiteintrag
        WHERE id = v_recent_id
          AND gps_lat IS NOT NULL
          AND gps_lng IS NOT NULL;

        IF v_gps_count = 1 THEN
            RAISE NOTICE '✓ TEST 6b PASSED: Recent GPS data preserved';
        ELSE
            RAISE WARNING '✗ TEST 6b FAILED: Recent GPS data was deleted!';
        END IF;

        -- Cleanup
        DELETE FROM zeiteintrag WHERE id IN (v_old_id, v_recent_id);
        DELETE FROM audit_log WHERE entitaet_id IN (v_old_id, v_recent_id);

    EXCEPTION
        WHEN OTHERS THEN
            RAISE WARNING '✗ TEST 6 FAILED: %', SQLERRM;
    END;

END $$;

-- =============================================================================
-- TEST 7: Performance Indexes
-- =============================================================================

DO $$
DECLARE
    v_index_exists boolean;
BEGIN
    RAISE NOTICE '';
    RAISE NOTICE '=== TEST 7: Performance Indexes ===';

    -- Test 7a: Check idx_audit_log_user_aktion exists
    SELECT EXISTS (
        SELECT 1 FROM pg_indexes
        WHERE schemaname = 'public'
          AND indexname = 'idx_audit_log_user_aktion'
    ) INTO v_index_exists;

    IF v_index_exists THEN
        RAISE NOTICE '✓ TEST 7a PASSED: idx_audit_log_user_aktion exists';
    ELSE
        RAISE WARNING '✗ TEST 7a FAILED: idx_audit_log_user_aktion not found';
    END IF;

    -- Test 7b: Check idx_audit_log_entitaet_composite exists
    SELECT EXISTS (
        SELECT 1 FROM pg_indexes
        WHERE schemaname = 'public'
          AND indexname = 'idx_audit_log_entitaet_composite'
    ) INTO v_index_exists;

    IF v_index_exists THEN
        RAISE NOTICE '✓ TEST 7b PASSED: idx_audit_log_entitaet_composite exists';
    ELSE
        RAISE WARNING '✗ TEST 7b FAILED: idx_audit_log_entitaet_composite not found';
    END IF;

END $$;

-- =============================================================================
-- TEST SUMMARY
-- =============================================================================

DO $$
BEGIN
    RAISE NOTICE '';
    RAISE NOTICE '=============================================================================';
    RAISE NOTICE 'SECURITY FIXES TEST SUITE COMPLETE';
    RAISE NOTICE '=============================================================================';
    RAISE NOTICE '';
    RAISE NOTICE 'Review the output above for any ✗ FAILED tests.';
    RAISE NOTICE '';
    RAISE NOTICE 'Manual tests required:';
    RAISE NOTICE '  - TEST 4a: RLS helper validation with real JWT context';
    RAISE NOTICE '  - Performance benchmarks (see MIGRATION_20250119_003.md)';
    RAISE NOTICE '';
END $$;

-- =============================================================================
-- CLEANUP (Optional - comment out to keep test data)
-- =============================================================================

-- Uncomment to clean up test data:
/*
DELETE FROM zeiteintrag WHERE tenant_id = '00000000-0000-0000-0000-000000000001';
DELETE FROM audit_log WHERE tenant_id = '00000000-0000-0000-0000-000000000001';
DELETE FROM auftraege WHERE id = '00000000-0000-0000-0000-000000000004';
DELETE FROM mitarbeiter WHERE id = '00000000-0000-0000-0000-000000000002';
DELETE FROM tenant_settings WHERE tenant_id = '00000000-0000-0000-0000-000000000001';
DELETE FROM tenants WHERE id IN (
    '00000000-0000-0000-0000-000000000001',
    '00000000-0000-0000-0000-000000000099'
);
*/
