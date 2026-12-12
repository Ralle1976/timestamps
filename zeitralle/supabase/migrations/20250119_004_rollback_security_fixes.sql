-- =============================================================================
-- TIMESTAMPS - ROLLBACK SECURITY FIXES
-- Migration: 20250119_004_rollback_security_fixes.sql
-- Purpose: Rollback changes from 20250119_003_security_fixes.sql
-- =============================================================================

-- WARNING: This will undo all security enhancements!
-- Only use in emergency situations.

-- =============================================================================
-- ROLLBACK: Drop Triggers
-- =============================================================================

-- Drop zeiteintrag triggers
DROP TRIGGER IF EXISTS audit_zeiteintrag_changes ON zeiteintrag;
DROP TRIGGER IF EXISTS auto_round_timestamp ON zeiteintrag;
DROP TRIGGER IF EXISTS set_server_timestamp ON zeiteintrag;

-- =============================================================================
-- ROLLBACK: Drop Functions
-- =============================================================================

-- Drop audit and timestamp functions
DROP FUNCTION IF EXISTS log_zeiteintrag_change();
DROP FUNCTION IF EXISTS auto_calculate_rounding();
DROP FUNCTION IF EXISTS calculate_rounded_timestamp(timestamptz, uuid);
DROP FUNCTION IF EXISTS enforce_server_timestamp();
DROP FUNCTION IF EXISTS auto_delete_old_gps();

-- =============================================================================
-- ROLLBACK: Restore Original RLS Helper Functions
-- =============================================================================

-- Restore simple auth.tenant_id() (from 20250116_002_rls_policies.sql)
DROP FUNCTION IF EXISTS auth.tenant_id();
CREATE OR REPLACE FUNCTION auth.tenant_id()
RETURNS UUID AS $$
    SELECT COALESCE(
        current_setting('request.jwt.claims', true)::json->>'tenant_id',
        NULL
    )::UUID;
$$ LANGUAGE SQL STABLE;

-- Restore simple auth.user_id() (from 20250116_002_rls_policies.sql)
DROP FUNCTION IF EXISTS auth.user_id();
CREATE OR REPLACE FUNCTION auth.user_id()
RETURNS UUID AS $$
    SELECT COALESCE(
        auth.uid(),
        NULL
    );
$$ LANGUAGE SQL STABLE;

-- =============================================================================
-- ROLLBACK: Drop Constraints
-- =============================================================================

-- Drop timestamp constraint (CRITICAL: This constraint is broken anyway!)
ALTER TABLE zeiteintrag
DROP CONSTRAINT IF EXISTS timestamp_within_tolerance;

-- Drop rounding validation constraint
ALTER TABLE zeiteintrag
DROP CONSTRAINT IF EXISTS valid_rounding;

-- Drop GPS consent constraint
ALTER TABLE zeiteintrag
DROP CONSTRAINT IF EXISTS gps_requires_consent;

-- =============================================================================
-- ROLLBACK: Remove GPS Consent Columns
-- =============================================================================

-- WARNING: This will delete GPS consent data!
ALTER TABLE zeiteintrag
DROP COLUMN IF EXISTS gps_consent,
DROP COLUMN IF EXISTS gps_zweck;

-- =============================================================================
-- ROLLBACK: Drop Indexes
-- =============================================================================

DROP INDEX IF EXISTS idx_audit_log_user_aktion;
DROP INDEX IF EXISTS idx_audit_log_entitaet_composite;

-- =============================================================================
-- ROLLBACK: Remove Comments
-- =============================================================================

COMMENT ON COLUMN zeiteintrag.timestamp IS NULL;
COMMENT ON COLUMN zeiteintrag.timestamp_gerundet IS NULL;
COMMENT ON FUNCTION auto_delete_old_gps() IS NULL;

-- =============================================================================
-- SUCCESS MESSAGE
-- =============================================================================

DO $$
BEGIN
    RAISE NOTICE '⚠ Security fixes successfully rolled back!';
    RAISE NOTICE '';
    RAISE NOTICE 'Rolled back:';
    RAISE NOTICE '  - Server timestamp enforcement: REMOVED';
    RAISE NOTICE '  - Rounding validation: REMOVED';
    RAISE NOTICE '  - RLS function validation: REMOVED';
    RAISE NOTICE '  - GPS consent: REMOVED';
    RAISE NOTICE '  - Audit logging: REMOVED';
    RAISE NOTICE '';
    RAISE NOTICE 'WARNING: Database is now less secure!';
    RAISE NOTICE 'Re-apply security fixes after resolving issues.';
END $$;
