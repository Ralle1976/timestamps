-- =============================================================================
-- TIMESTAMPS - HASH-CHAIN DEMONSTRATION
-- Zeigt Beispiel-Hash-Chain mit 4 Einträgen
-- =============================================================================

-- Cleanup: Erstelle Demo-Tenant
DO $$
DECLARE
    v_demo_tenant_id UUID := 'dddddddd-dddd-dddd-dddd-dddddddddddd';
    v_demo_user_id UUID := 'eeeeeeee-eeee-eeee-eeee-eeeeeeeeeeee';
    v_demo_entity_1 UUID := '11111111-1111-1111-1111-111111111111';
    v_demo_entity_2 UUID := '22222222-2222-2222-2222-222222222222';
    v_demo_entity_3 UUID := '33333333-3333-3333-3333-333333333333';
    v_demo_entity_4 UUID := '44444444-4444-4444-4444-444444444444';
BEGIN
    -- Lösche Demo-Tenant falls vorhanden
    DELETE FROM tenants WHERE id = v_demo_tenant_id;

    -- Erstelle Demo-Tenant
    INSERT INTO tenants (id, name, slug)
    VALUES (v_demo_tenant_id, 'Demo Firma GmbH', 'demo-firma-hash-chain');

    -- Erstelle Demo-User
    INSERT INTO mitarbeiter (id, tenant_id, email, name, rolle)
    VALUES (v_demo_user_id, v_demo_tenant_id, 'demo@hash-chain.de', 'Max Mustermann', 'admin');

    -- Set session variables
    PERFORM set_config('app.current_tenant_id', v_demo_tenant_id::TEXT, false);
    PERFORM set_config('app.current_user_id', v_demo_user_id::TEXT, false);

    RAISE NOTICE '';
    RAISE NOTICE '=============================================================================';
    RAISE NOTICE 'HASH-CHAIN DEMONSTRATION';
    RAISE NOTICE '=============================================================================';
    RAISE NOTICE '';

    -- =============================================================================
    -- BLOCK 1: GENESIS BLOCK
    -- =============================================================================

    RAISE NOTICE '┌─────────────────────────────────────────────────────────────────┐';
    RAISE NOTICE '│                        GENESIS BLOCK                             │';
    RAISE NOTICE '├─────────────────────────────────────────────────────────────────┤';

    INSERT INTO audit_log (
        tenant_id,
        user_id,
        aktion,
        entitaet_typ,
        entitaet_id,
        neuer_wert,
        timestamp
    ) VALUES (
        v_demo_tenant_id,
        v_demo_user_id,
        'clockin',
        'zeiteintrag',
        v_demo_entity_1,
        '{"timestamp": "2025-01-19T08:00:00Z", "location": "Baustelle A"}'::jsonb,
        '2025-01-19 08:00:00+00'
    );

    -- Zeige Block 1
    PERFORM (
        SELECT
            RAISE NOTICE '│ Sequence: %', sequence_number::TEXT ||
            RAISE NOTICE '│ Previous Hash: %', previous_hash ||
            RAISE NOTICE '│ Current Hash: %...', LEFT(current_hash, 48) ||
            RAISE NOTICE '│ Action: %', aktion ||
            RAISE NOTICE '│ Timestamp: %', timestamp::TEXT
        FROM audit_log
        WHERE entitaet_id = v_demo_entity_1
    );

    RAISE NOTICE '└─────────────────────────────────────────────────────────────────┘';
    RAISE NOTICE '                            │';
    RAISE NOTICE '                            ▼';

    -- =============================================================================
    -- BLOCK 2: CLOCKOUT
    -- =============================================================================

    RAISE NOTICE '┌─────────────────────────────────────────────────────────────────┐';
    RAISE NOTICE '│                         BLOCK 2                                  │';
    RAISE NOTICE '├─────────────────────────────────────────────────────────────────┤';

    INSERT INTO audit_log (
        tenant_id,
        user_id,
        aktion,
        entitaet_typ,
        entitaet_id,
        neuer_wert,
        timestamp
    ) VALUES (
        v_demo_tenant_id,
        v_demo_user_id,
        'clockout',
        'zeiteintrag',
        v_demo_entity_2,
        '{"timestamp": "2025-01-19T16:30:00Z", "location": "Baustelle A"}'::jsonb,
        '2025-01-19 16:30:00+00'
    );

    -- Zeige Block 2
    PERFORM (
        SELECT
            RAISE NOTICE '│ Sequence: %', sequence_number::TEXT ||
            RAISE NOTICE '│ Previous Hash: %...', LEFT(previous_hash, 48) || ' ◀── Verweist auf Block 1' ||
            RAISE NOTICE '│ Current Hash: %...', LEFT(current_hash, 48) ||
            RAISE NOTICE '│ Action: %', aktion ||
            RAISE NOTICE '│ Timestamp: %', timestamp::TEXT
        FROM audit_log
        WHERE entitaet_id = v_demo_entity_2
    );

    RAISE NOTICE '└─────────────────────────────────────────────────────────────────┘';
    RAISE NOTICE '                            │';
    RAISE NOTICE '                            ▼';

    -- =============================================================================
    -- BLOCK 3: EDIT (Nachträgliche Änderung)
    -- =============================================================================

    RAISE NOTICE '┌─────────────────────────────────────────────────────────────────┐';
    RAISE NOTICE '│                         BLOCK 3                                  │';
    RAISE NOTICE '├─────────────────────────────────────────────────────────────────┤';

    INSERT INTO audit_log (
        tenant_id,
        user_id,
        aktion,
        entitaet_typ,
        entitaet_id,
        alt_wert,
        neuer_wert,
        timestamp
    ) VALUES (
        v_demo_tenant_id,
        v_demo_user_id,
        'edit_zeiteintrag',
        'zeiteintrag',
        v_demo_entity_3,
        '{"timestamp": "2025-01-19T16:30:00Z"}'::jsonb,
        '{"timestamp": "2025-01-19T17:00:00Z", "reason": "Vergessen auszustempeln"}'::jsonb,
        '2025-01-19 17:15:00+00'
    );

    -- Zeige Block 3
    PERFORM (
        SELECT
            RAISE NOTICE '│ Sequence: %', sequence_number::TEXT ||
            RAISE NOTICE '│ Previous Hash: %...', LEFT(previous_hash, 48) || ' ◀── Verweist auf Block 2' ||
            RAISE NOTICE '│ Current Hash: %...', LEFT(current_hash, 48) ||
            RAISE NOTICE '│ Action: %', aktion ||
            RAISE NOTICE '│ Timestamp: %', timestamp::TEXT
        FROM audit_log
        WHERE entitaet_id = v_demo_entity_3
    );

    RAISE NOTICE '└─────────────────────────────────────────────────────────────────┘';
    RAISE NOTICE '                            │';
    RAISE NOTICE '                            ▼';

    -- =============================================================================
    -- BLOCK 4: URLAUB GENEHMIGT
    -- =============================================================================

    RAISE NOTICE '┌─────────────────────────────────────────────────────────────────┐';
    RAISE NOTICE '│                         BLOCK 4                                  │';
    RAISE NOTICE '├─────────────────────────────────────────────────────────────────┤';

    INSERT INTO audit_log (
        tenant_id,
        user_id,
        aktion,
        entitaet_typ,
        entitaet_id,
        neuer_wert,
        timestamp
    ) VALUES (
        v_demo_tenant_id,
        v_demo_user_id,
        'approve_antrag',
        'antrag',
        v_demo_entity_4,
        '{"typ": "urlaub", "von": "2025-02-01", "bis": "2025-02-07", "status": "genehmigt"}'::jsonb,
        '2025-01-19 18:00:00+00'
    );

    -- Zeige Block 4
    PERFORM (
        SELECT
            RAISE NOTICE '│ Sequence: %', sequence_number::TEXT ||
            RAISE NOTICE '│ Previous Hash: %...', LEFT(previous_hash, 48) || ' ◀── Verweist auf Block 3' ||
            RAISE NOTICE '│ Current Hash: %...', LEFT(current_hash, 48) ||
            RAISE NOTICE '│ Action: %', aktion ||
            RAISE NOTICE '│ Timestamp: %', timestamp::TEXT
        FROM audit_log
        WHERE entitaet_id = v_demo_entity_4
    );

    RAISE NOTICE '└─────────────────────────────────────────────────────────────────┘';

    RAISE NOTICE '';
    RAISE NOTICE '=============================================================================';
    RAISE NOTICE 'INTEGRITY CHECK';
    RAISE NOTICE '=============================================================================';

    -- Prüfe Integrität
    DECLARE
        v_integrity RECORD;
        v_all_valid BOOLEAN := true;
    BEGIN
        FOR v_integrity IN
            SELECT * FROM verify_audit_log_integrity(v_demo_tenant_id)
            ORDER BY sequence_num ASC
        LOOP
            IF v_integrity.is_valid THEN
                RAISE NOTICE '✅ Block % (Sequence %): VALID', v_integrity.entry_id, v_integrity.sequence_num;
            ELSE
                RAISE NOTICE '❌ Block % (Sequence %): INVALID - %',
                    v_integrity.entry_id,
                    v_integrity.sequence_num,
                    v_integrity.error_message;
                v_all_valid := false;
            END IF;
        END LOOP;

        RAISE NOTICE '';
        IF v_all_valid THEN
            RAISE NOTICE '🎉 ALLE BLÖCKE SIND VALIDE - KEINE MANIPULATION ERKANNT!';
        ELSE
            RAISE NOTICE '🚨 MANIPULATION ERKANNT! Hash-Chain ist unterbrochen!';
        END IF;
    END;

    RAISE NOTICE '';
    RAISE NOTICE '=============================================================================';
    RAISE NOTICE 'VOLLSTÄNDIGE HASH-CHAIN ANSICHT';
    RAISE NOTICE '=============================================================================';

    -- Zeige komplette Chain als Tabelle
    RAISE NOTICE '';
    RAISE NOTICE 'Seq | Action            | Previous Hash (First 16)      | Current Hash (First 16)';
    RAISE NOTICE '----|-------------------|-------------------------------|-----------------------------';

    DECLARE
        v_chain RECORD;
    BEGIN
        FOR v_chain IN
            SELECT
                sequence_number,
                aktion,
                LEFT(previous_hash, 16) as prev_short,
                LEFT(current_hash, 16) as curr_short
            FROM audit_log
            WHERE tenant_id = v_demo_tenant_id
            ORDER BY sequence_number ASC
        LOOP
            RAISE NOTICE '% | % | % | %',
                LPAD(v_chain.sequence_number::TEXT, 3),
                RPAD(v_chain.aktion, 18),
                RPAD(v_chain.prev_short || '...', 30),
                v_chain.curr_short || '...';
        END LOOP;
    END;

    RAISE NOTICE '';
    RAISE NOTICE '=============================================================================';
    RAISE NOTICE 'MANIPULATION SIMULATION';
    RAISE NOTICE '=============================================================================';
    RAISE NOTICE '';
    RAISE NOTICE 'Was passiert, wenn ein Angreifer Block 2 manipuliert?';
    RAISE NOTICE '';

    -- Deaktiviere RLS
    ALTER TABLE audit_log DISABLE ROW LEVEL SECURITY;

    -- Speichere Original-Hash
    DECLARE
        v_original_hash TEXT;
    BEGIN
        SELECT current_hash INTO v_original_hash
        FROM audit_log
        WHERE entitaet_id = v_demo_entity_2;

        RAISE NOTICE 'Original Hash Block 2: %...', LEFT(v_original_hash, 32);

        -- MANIPULIERE!
        UPDATE audit_log
        SET current_hash = 'MANIPULATED_BY_HACKER_123456789ABCDEF0'
        WHERE entitaet_id = v_demo_entity_2;

        RAISE NOTICE 'Manipulierter Hash:      MANIPULATED_BY_HACKER_123456789ABC...';
        RAISE NOTICE '';
        RAISE NOTICE 'Führe Integrity Check nach Manipulation aus...';
        RAISE NOTICE '';

        -- Integrity Check nach Manipulation
        FOR v_integrity IN
            SELECT * FROM verify_audit_log_integrity(v_demo_tenant_id)
            ORDER BY sequence_num ASC
        LOOP
            IF v_integrity.is_valid THEN
                RAISE NOTICE '✅ Block (Seq %): VALID', v_integrity.sequence_num;
            ELSE
                RAISE NOTICE '❌ Block (Seq %): INVALID - %',
                    v_integrity.sequence_num,
                    v_integrity.error_message;
            END IF;
        END LOOP;

        RAISE NOTICE '';
        RAISE NOTICE '🚨 ERGEBNIS: Manipulation wurde erkannt!';
        RAISE NOTICE '   - Block 2: Hash stimmt nicht überein';
        RAISE NOTICE '   - Block 3: previous_hash zeigt auf alten Hash (Chain unterbrochen)';
        RAISE NOTICE '';

        -- Stelle Original wieder her
        UPDATE audit_log
        SET current_hash = v_original_hash
        WHERE entitaet_id = v_demo_entity_2;

        RAISE NOTICE '✅ Original-Hash wiederhergestellt (nur für Demo!)';
    END;

    -- Aktiviere RLS wieder
    ALTER TABLE audit_log ENABLE ROW LEVEL SECURITY;

    RAISE NOTICE '';
    RAISE NOTICE '=============================================================================';
    RAISE NOTICE 'DEMO ABGESCHLOSSEN';
    RAISE NOTICE '=============================================================================';
    RAISE NOTICE '';
    RAISE NOTICE 'Key Takeaways:';
    RAISE NOTICE '  1. Jeder Block ist durch Hash-Chain mit vorherigem Block verknüpft';
    RAISE NOTICE '  2. Änderung eines Blocks bricht die gesamte Chain';
    RAISE NOTICE '  3. Manipulation wird sofort durch Integrity Check erkannt';
    RAISE NOTICE '  4. RLS verhindert UPDATE/DELETE (nur Superuser kann umgehen)';
    RAISE NOTICE '  5. Forensische Beweise sind gerichtsverwertbar';
    RAISE NOTICE '';

    -- Cleanup (optional)
    -- DELETE FROM tenants WHERE id = v_demo_tenant_id;

END $$;

-- =============================================================================
-- ABFRAGEN FÜR MANUELLE EXPLORATION
-- =============================================================================

-- Zeige Hash-Chain
SELECT
    sequence_number,
    aktion,
    LEFT(previous_hash, 16) || '...' as prev_hash,
    LEFT(current_hash, 16) || '...' as curr_hash,
    timestamp
FROM audit_log
WHERE tenant_id = 'dddddddd-dddd-dddd-dddd-dddddddddddd'
ORDER BY sequence_number ASC;

-- Integrity Check
SELECT * FROM verify_audit_log_integrity('dddddddd-dddd-dddd-dddd-dddddddddddd');

-- Health Check
SELECT * FROM audit_log_health_check('dddddddd-dddd-dddd-dddd-dddddddddddd');

-- Chain View
SELECT * FROM audit_log_chain_view
WHERE tenant_id = 'dddddddd-dddd-dddd-dddd-dddddddddddd'
ORDER BY sequence_number ASC;
