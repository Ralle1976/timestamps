-- =============================================================================
-- TIMESTAMPS - IMMUTABLE AUDIT LOG MIT HASH-CHAIN
-- Migration: 20250119_006_immutable_audit_log.sql
-- Autor: Ralle
-- Datum: 2025-01-19
-- Zweck: Implementierung eines unveränderlichen Audit-Logs mit Blockchain-Prinzip
-- =============================================================================

-- Enable pgcrypto for SHA256 hashing
CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- =============================================================================
-- A. ERWEITERE AUDIT_LOG TABELLE
-- =============================================================================

ALTER TABLE audit_log
ADD COLUMN IF NOT EXISTS previous_hash TEXT,
ADD COLUMN IF NOT EXISTS current_hash TEXT,
ADD COLUMN IF NOT EXISTS sequence_number BIGSERIAL UNIQUE,
ADD COLUMN IF NOT EXISTS signature TEXT; -- Optional: digitale Signatur

-- Index für Performance bei Hash-Chain-Abfragen
CREATE INDEX IF NOT EXISTS idx_audit_log_sequence ON audit_log(tenant_id, sequence_number DESC);
CREATE INDEX IF NOT EXISTS idx_audit_log_hash ON audit_log(current_hash);

-- =============================================================================
-- B. HASH-CALCULATION FUNCTION
-- =============================================================================

CREATE OR REPLACE FUNCTION calculate_audit_hash(
    p_tenant_id UUID,
    p_aktion TEXT,
    p_entitaet_typ TEXT,
    p_entitaet_id UUID,
    p_user_id UUID,
    p_neuer_wert JSONB,
    p_previous_hash TEXT,
    p_timestamp TIMESTAMPTZ
) RETURNS TEXT AS $$
DECLARE
    v_data TEXT;
BEGIN
    -- Kombiniere alle Felder zu einem String für Hash-Berechnung
    v_data := p_tenant_id::TEXT || '|' ||
              p_aktion || '|' ||
              p_entitaet_typ || '|' ||
              p_entitaet_id::TEXT || '|' ||
              COALESCE(p_user_id::TEXT, 'NULL') || '|' ||
              COALESCE(p_neuer_wert::TEXT, 'NULL') || '|' ||
              COALESCE(p_previous_hash, 'GENESIS') || '|' ||
              p_timestamp::TEXT;

    -- SHA256 Hash (Blockchain-Standard)
    RETURN encode(digest(v_data, 'sha256'), 'hex');
END;
$$ LANGUAGE plpgsql IMMUTABLE;

COMMENT ON FUNCTION calculate_audit_hash IS
'Berechnet SHA256-Hash für Audit-Log-Eintrag (Blockchain-Prinzip)';

-- =============================================================================
-- C. AUTO-HASH TRIGGER
-- =============================================================================

CREATE OR REPLACE FUNCTION audit_log_hash_trigger()
RETURNS TRIGGER AS $$
DECLARE
    v_previous_hash TEXT;
BEGIN
    -- Hole letzten Hash für diesen Tenant (tenant-spezifische Chain)
    SELECT current_hash INTO v_previous_hash
    FROM audit_log
    WHERE tenant_id = NEW.tenant_id
    ORDER BY sequence_number DESC
    LIMIT 1;

    -- Setze previous_hash (GENESIS für ersten Eintrag)
    NEW.previous_hash := COALESCE(v_previous_hash, 'GENESIS');

    -- Berechne current_hash
    NEW.current_hash := calculate_audit_hash(
        NEW.tenant_id,
        NEW.aktion,
        NEW.entitaet_typ,
        NEW.entitaet_id,
        NEW.user_id,
        NEW.neuer_wert,
        NEW.previous_hash,
        NEW.timestamp
    );

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Drop existing trigger if exists
DROP TRIGGER IF EXISTS audit_log_hash_before_insert ON audit_log;

-- Create new trigger
CREATE TRIGGER audit_log_hash_before_insert
BEFORE INSERT ON audit_log
FOR EACH ROW
EXECUTE FUNCTION audit_log_hash_trigger();

COMMENT ON TRIGGER audit_log_hash_before_insert ON audit_log IS
'Berechnet automatisch Hash-Chain bei jedem INSERT (Append-only)';

-- =============================================================================
-- D. RLS POLICIES FÜR APPEND-ONLY (Unveränderlich)
-- =============================================================================

-- Enable RLS if not already enabled
ALTER TABLE audit_log ENABLE ROW LEVEL SECURITY;

-- DROP OLD POLICIES (falls vorhanden)
DROP POLICY IF EXISTS "System can insert audit logs" ON audit_log;
DROP POLICY IF EXISTS "Only admins can view audit logs" ON audit_log;
DROP POLICY IF EXISTS "Audit logs cannot be updated" ON audit_log;
DROP POLICY IF EXISTS "Audit logs cannot be deleted" ON audit_log;

-- 1. INSERT Policy - System kann Logs einfügen
CREATE POLICY "System can insert audit logs"
    ON audit_log FOR INSERT
    WITH CHECK (tenant_id = (current_setting('app.current_tenant_id', true)::UUID));

-- 2. SELECT Policy - Nur Admins können Audit-Logs lesen
CREATE POLICY "Only admins can view audit logs"
    ON audit_log FOR SELECT
    USING (
        tenant_id = (current_setting('app.current_tenant_id', true)::UUID)
        AND EXISTS (
            SELECT 1 FROM mitarbeiter
            WHERE id = (current_setting('app.current_user_id', true)::UUID)
            AND rolle = 'admin'
        )
    );

-- 3. UPDATE Policy - BLOCKIERT! (Immutability)
CREATE POLICY "Audit logs cannot be updated"
    ON audit_log FOR UPDATE
    USING (false);

-- 4. DELETE Policy - BLOCKIERT! (Immutability)
CREATE POLICY "Audit logs cannot be deleted"
    ON audit_log FOR DELETE
    USING (false);

COMMENT ON POLICY "Audit logs cannot be updated" ON audit_log IS
'IMMUTABLE: Audit-Logs können NIEMALS geändert werden (Compliance)';

COMMENT ON POLICY "Audit logs cannot be deleted" ON audit_log IS
'IMMUTABLE: Audit-Logs können NIEMALS gelöscht werden (Forensik)';

-- =============================================================================
-- E. INTEGRITY CHECK FUNCTION
-- =============================================================================

CREATE OR REPLACE FUNCTION verify_audit_log_integrity(p_tenant_id UUID)
RETURNS TABLE(
    entry_id UUID,
    sequence_num BIGINT,
    is_valid BOOLEAN,
    error_message TEXT,
    -- "timestamp" quoted: als OUT-Label in RETURNS TABLE ist der nackte
    -- Typname ein Syntaxfehler (PG16 verwirft ihn). Gleiche Korrektur in
    -- migrations/versions/b2c1d0e5f4a3_audit_log_hash_v2.py.
    "timestamp" TIMESTAMPTZ
) AS $$
DECLARE
    v_record RECORD;
    v_calculated_hash TEXT;
    v_prev_entry RECORD;
BEGIN
    FOR v_record IN
        SELECT * FROM audit_log
        WHERE tenant_id = p_tenant_id
        ORDER BY sequence_number ASC
    LOOP
        -- Berechne Hash neu mit denselben Parametern
        v_calculated_hash := calculate_audit_hash(
            v_record.tenant_id,
            v_record.aktion,
            v_record.entitaet_typ,
            v_record.entitaet_id,
            v_record.user_id,
            v_record.neuer_wert,
            v_record.previous_hash,
            v_record.timestamp
        );

        entry_id := v_record.id;
        sequence_num := v_record.sequence_number;
        timestamp := v_record.timestamp;

        -- Prüfung 1: Hash-Integrität
        IF v_calculated_hash != v_record.current_hash THEN
            is_valid := false;
            error_message := 'TAMPERING DETECTED! Hash mismatch - Entry was modified.';
            RETURN NEXT;
            CONTINUE;
        END IF;

        -- Prüfung 2: Chain-Integrität (previous_hash zeigt auf vorherigen Entry)
        IF v_record.previous_hash != 'GENESIS' THEN
            SELECT current_hash INTO v_prev_entry
            FROM audit_log
            WHERE tenant_id = p_tenant_id
              AND sequence_number < v_record.sequence_number
            ORDER BY sequence_number DESC
            LIMIT 1;

            IF v_prev_entry IS NULL OR v_prev_entry != v_record.previous_hash THEN
                is_valid := false;
                error_message := 'CHAIN BROKEN! previous_hash does not match previous entry.';
                RETURN NEXT;
                CONTINUE;
            END IF;
        END IF;

        -- Alle Prüfungen bestanden
        is_valid := true;
        error_message := NULL;
        RETURN NEXT;
    END LOOP;
END;
$$ LANGUAGE plpgsql;

COMMENT ON FUNCTION verify_audit_log_integrity IS
'Prüft die Integrität der Audit-Log-Hash-Chain (erkennt Manipulation)';

-- =============================================================================
-- F. HELPER FUNCTIONS FÜR MONITORING
-- =============================================================================

-- Funktion: Zähle gültige vs. ungültige Einträge
CREATE OR REPLACE FUNCTION audit_log_health_check(p_tenant_id UUID)
RETURNS TABLE(
    total_entries BIGINT,
    valid_entries BIGINT,
    invalid_entries BIGINT,
    integrity_percentage NUMERIC
) AS $$
DECLARE
    v_total BIGINT;
    v_valid BIGINT;
BEGIN
    SELECT COUNT(*) INTO v_total
    FROM audit_log
    WHERE tenant_id = p_tenant_id;

    SELECT COUNT(*) INTO v_valid
    FROM verify_audit_log_integrity(p_tenant_id)
    WHERE is_valid = true;

    total_entries := v_total;
    valid_entries := v_valid;
    invalid_entries := v_total - v_valid;
    integrity_percentage := CASE
        WHEN v_total > 0 THEN ROUND((v_valid::NUMERIC / v_total::NUMERIC) * 100, 2)
        ELSE 100.00
    END;

    RETURN NEXT;
END;
$$ LANGUAGE plpgsql;

-- Funktion: Finde erste Manipulation in der Chain
CREATE OR REPLACE FUNCTION find_first_tampered_entry(p_tenant_id UUID)
RETURNS UUID AS $$
DECLARE
    v_first_invalid UUID;
BEGIN
    SELECT entry_id INTO v_first_invalid
    FROM verify_audit_log_integrity(p_tenant_id)
    WHERE is_valid = false
    ORDER BY sequence_num ASC
    LIMIT 1;

    RETURN v_first_invalid;
END;
$$ LANGUAGE plpgsql;

-- =============================================================================
-- G. VIEW FÜR AUDIT-LOG-MONITORING
-- =============================================================================

CREATE OR REPLACE VIEW audit_log_chain_view AS
SELECT
    a.id,
    a.tenant_id,
    a.sequence_number,
    a.aktion,
    a.entitaet_typ,
    a.entitaet_id,
    a.user_id,
    m.name as user_name,
    a.timestamp,
    a.previous_hash,
    a.current_hash,
    CASE
        WHEN a.previous_hash = 'GENESIS' THEN 'GENESIS_BLOCK'
        ELSE 'CHAINED'
    END as block_type,
    LENGTH(a.current_hash) as hash_length
FROM audit_log a
LEFT JOIN mitarbeiter m ON a.user_id = m.id
ORDER BY a.sequence_number ASC;

COMMENT ON VIEW audit_log_chain_view IS
'Übersicht über die Audit-Log-Hash-Chain mit Genesis-Block-Kennzeichnung';

-- =============================================================================
-- H. TEST DATA (Beispiel-Hash-Chain)
-- =============================================================================

-- Kommentar: Testdaten werden in separatem Test-Script eingefügt
-- Hier nur Dokumentation der erwarteten Struktur

-- =============================================================================
-- SUCCESS MESSAGE
-- =============================================================================

DO $$
BEGIN
    RAISE NOTICE '✅ Immutable Audit-Log mit Hash-Chain erfolgreich implementiert!';
    RAISE NOTICE '📊 Features:';
    RAISE NOTICE '   - Append-only (kein UPDATE/DELETE)';
    RAISE NOTICE '   - SHA256 Hash-Chain (Blockchain-Prinzip)';
    RAISE NOTICE '   - Tenant-spezifische Chains';
    RAISE NOTICE '   - Automatische Integrity-Checks';
    RAISE NOTICE '   - RLS-basierter Manipulationsschutz';
END $$;
