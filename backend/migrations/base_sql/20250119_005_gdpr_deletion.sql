-- =============================================================================
-- TIMESTAMPS - GDPR DELETION & PSEUDONYMIZATION
-- Migration: 20250119_005_gdpr_deletion.sql
-- Autor: Ralle
-- Datum: 2025-01-19
-- =============================================================================
--
-- DSGVO Art. 17 - Recht auf Löschung ("Recht auf Vergessenwerden")
-- HGB §257 - 10-Jahres-Aufbewahrungspflicht für Buchungsunterlagen
--
-- LÖSUNG: Pseudonymisierung statt vollständiger Löschung
--
-- Ablauf:
-- 1. User stellt Löschantrag (deletion_request)
-- 2. Admin prüft HGB-Konflikt
-- 3. Admin genehmigt → Pseudonymisierung
-- 4. Admin lehnt ab → User wird informiert
-- =============================================================================

-- =============================================================================
-- DELETION REQUESTS TABLE
-- =============================================================================

CREATE TABLE IF NOT EXISTS deletion_requests (
    -- Primary Key
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),

    -- Foreign Keys
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES mitarbeiter(id) ON DELETE CASCADE,

    -- Request Information
    requested_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    requested_reason TEXT NOT NULL,

    -- Status Tracking
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'approved', 'rejected')),

    -- Admin Decision
    admin_id UUID REFERENCES mitarbeiter(id) ON DELETE SET NULL,
    admin_decision_at TIMESTAMPTZ,
    admin_decision_reason TEXT,

    -- Execution Tracking
    executed_at TIMESTAMPTZ,

    -- Indexes
    CONSTRAINT unique_pending_request UNIQUE (tenant_id, user_id, status)
);

-- Create indexes for performance
CREATE INDEX idx_deletion_requests_tenant
    ON deletion_requests(tenant_id);

CREATE INDEX idx_deletion_requests_status
    ON deletion_requests(status, requested_at DESC);

CREATE INDEX idx_deletion_requests_user
    ON deletion_requests(user_id);

-- Add comment
COMMENT ON TABLE deletion_requests IS
    'DSGVO Art. 17 - User deletion requests with admin approval workflow';

COMMENT ON COLUMN deletion_requests.status IS
    'pending: awaiting admin decision, approved: pseudonymization executed, rejected: request denied';

COMMENT ON CONSTRAINT unique_pending_request ON deletion_requests IS
    'Prevent duplicate pending requests for same user in same tenant';


-- =============================================================================
-- PSEUDONYMIZE USER FUNCTION
-- =============================================================================

CREATE OR REPLACE FUNCTION pseudonymize_user(
    p_user_id UUID,
    p_tenant_id UUID
)
RETURNS TABLE (
    table_name TEXT,
    records_modified INTEGER
) AS $$
DECLARE
    v_mitarbeiter_count INTEGER;
    v_zeiteintrag_count INTEGER;
    v_antrag_count INTEGER;
BEGIN
    -- ==========================================================================
    -- 1. PSEUDONYMIZE MITARBEITER (Personal Data)
    -- ==========================================================================
    -- Remove all personal identifiable information
    -- Keep: id, tenant_id, created_at (for HGB §257)
    -- Pseudonymize: email, name, personal details
    -- ==========================================================================

    UPDATE mitarbeiter
    SET
        email = 'gelöscht_' || id::text || '@anonymisiert.local',
        name = 'Gelöschter Mitarbeiter ' || id::text,
        vorname = 'Gelöscht',
        nachname = 'Anonymisiert',
        personalnummer = NULL,
        telefon = NULL,
        is_active = false,
        updated_at = NOW()
    WHERE id = p_user_id
      AND tenant_id = p_tenant_id;

    GET DIAGNOSTICS v_mitarbeiter_count = ROW_COUNT;

    -- ==========================================================================
    -- 2. PSEUDONYMIZE ZEITEINTRAG (Time Entries)
    -- ==========================================================================
    -- Remove personal notes, GPS data, device info
    -- Keep: timestamps, auftrag_id, kolonne_id (for HGB §257)
    --
    -- WICHTIG: Zeitstempel MÜSSEN erhalten bleiben (10-Jahres-Pflicht!)
    -- ==========================================================================

    UPDATE zeiteintrag
    SET
        notiz = NULL,
        gps_lat = NULL,
        gps_lng = NULL,
        gps_consent = false,
        gps_zweck = NULL,
        device_info = NULL,
        updated_at = NOW()
    WHERE user_id = p_user_id
      AND tenant_id = p_tenant_id;

    GET DIAGNOSTICS v_zeiteintrag_count = ROW_COUNT;

    -- ==========================================================================
    -- 3. PSEUDONYMIZE ANTRAG (Leave Requests)
    -- ==========================================================================
    -- Remove personal reasons
    -- Keep: dates, type, status (for HGB §257)
    -- ==========================================================================

    UPDATE antrag
    SET
        grund = 'Gelöscht nach DSGVO Art. 17',
        updated_at = NOW()
    WHERE user_id = p_user_id
      AND tenant_id = p_tenant_id;

    GET DIAGNOSTICS v_antrag_count = ROW_COUNT;

    -- ==========================================================================
    -- 4. AUDIT LOG - DO NOT DELETE!
    -- ==========================================================================
    -- Audit log must be preserved for:
    -- - Forensic evidence
    -- - Legal compliance
    -- - Manipulation detection
    --
    -- Will be pseudonymized after 10 years (separate job)
    -- ==========================================================================

    -- Create audit log entry for pseudonymization
    INSERT INTO audit_log (
        id,
        tenant_id,
        aktion,
        entitaet_typ,
        entitaet_id,
        user_id,
        neuer_wert,
        timestamp
    )
    VALUES (
        uuid_generate_v4(),
        p_tenant_id,
        'gdpr_pseudonymization',
        'mitarbeiter',
        p_user_id,
        p_user_id,
        jsonb_build_object(
            'pseudonymized', true,
            'mitarbeiter_records', v_mitarbeiter_count,
            'zeiteintrag_records', v_zeiteintrag_count,
            'antrag_records', v_antrag_count,
            'retention_period', '10 Jahre (HGB §257)',
            'legal_basis', 'DSGVO Art. 17 + HGB §257'
        ),
        NOW()
    );

    -- Return statistics
    RETURN QUERY
    SELECT 'mitarbeiter'::TEXT, v_mitarbeiter_count
    UNION ALL
    SELECT 'zeiteintrag'::TEXT, v_zeiteintrag_count
    UNION ALL
    SELECT 'antrag'::TEXT, v_antrag_count;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Add comment
COMMENT ON FUNCTION pseudonymize_user IS
    'GDPR Art. 17 compliant pseudonymization. Removes personal data while preserving timestamps for HGB §257 compliance.';


-- =============================================================================
-- TRIGGER: Auto-update deletion_request on pseudonymization
-- =============================================================================

CREATE OR REPLACE FUNCTION update_deletion_request_executed()
RETURNS TRIGGER AS $$
BEGIN
    -- When mitarbeiter is pseudonymized (is_active = false, email starts with 'gelöscht_')
    -- Update corresponding deletion_request with executed_at timestamp

    IF NEW.is_active = false
       AND NEW.email LIKE 'gelöscht_%@anonymisiert.local'
       AND OLD.is_active = true THEN

        UPDATE deletion_requests
        SET executed_at = NOW()
        WHERE user_id = NEW.id
          AND tenant_id = NEW.tenant_id
          AND status = 'approved'
          AND executed_at IS NULL;
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trigger_update_deletion_request_executed
    AFTER UPDATE ON mitarbeiter
    FOR EACH ROW
    EXECUTE FUNCTION update_deletion_request_executed();

COMMENT ON TRIGGER trigger_update_deletion_request_executed ON mitarbeiter IS
    'Auto-update deletion_request.executed_at when user is pseudonymized';


-- =============================================================================
-- VIEW: Deletion Requests with User Details
-- =============================================================================

CREATE OR REPLACE VIEW deletion_requests_view AS
SELECT
    dr.id,
    dr.tenant_id,
    dr.user_id,
    dr.requested_at,
    dr.requested_reason,
    dr.status,
    dr.admin_id,
    dr.admin_decision_at,
    dr.admin_decision_reason,
    dr.executed_at,

    -- User details
    m.email as user_email,
    m.name as user_name,
    m.is_active as user_active,

    -- Admin details
    a.email as admin_email,
    a.name as admin_name,

    -- Computed fields
    EXTRACT(DAY FROM NOW() - dr.requested_at) as days_pending,
    CASE
        WHEN dr.status = 'pending' AND EXTRACT(DAY FROM NOW() - dr.requested_at) > 30 THEN true
        ELSE false
    END as overdue

FROM deletion_requests dr
LEFT JOIN mitarbeiter m ON dr.user_id = m.id
LEFT JOIN mitarbeiter a ON dr.admin_id = a.id;

COMMENT ON VIEW deletion_requests_view IS
    'Deletion requests with user and admin details, including SLA monitoring';


-- =============================================================================
-- ROW LEVEL SECURITY (RLS)
-- =============================================================================

-- Enable RLS
ALTER TABLE deletion_requests ENABLE ROW LEVEL SECURITY;

-- Policy: Users can only see their own deletion requests
CREATE POLICY deletion_requests_user_select ON deletion_requests
    FOR SELECT
    USING (
        user_id = current_setting('app.current_user_id', true)::uuid
        AND tenant_id = current_setting('app.current_tenant_id', true)::uuid
    );

-- Policy: Users can only create their own deletion requests
CREATE POLICY deletion_requests_user_insert ON deletion_requests
    FOR INSERT
    WITH CHECK (
        user_id = current_setting('app.current_user_id', true)::uuid
        AND tenant_id = current_setting('app.current_tenant_id', true)::uuid
    );

-- Policy: Admins can see all deletion requests in their tenant
CREATE POLICY deletion_requests_admin_all ON deletion_requests
    FOR ALL
    USING (
        tenant_id = current_setting('app.current_tenant_id', true)::uuid
        AND EXISTS (
            SELECT 1 FROM mitarbeiter
            WHERE id = current_setting('app.current_user_id', true)::uuid
            AND tenant_id = deletion_requests.tenant_id
            AND rolle IN ('admin', 'kolonnenführer')
        )
    );


-- =============================================================================
-- DATA RETENTION POLICY (Future: Automatic cleanup after 10 years)
-- =============================================================================

COMMENT ON TABLE deletion_requests IS
    'DSGVO Art. 17 deletion requests. Retention: 10 years (HGB §257) + 1 year = 11 years total';

-- TODO: Implement scheduled job for automatic cleanup after 11 years
-- Example: pg_cron or external cron job
-- DELETE FROM deletion_requests WHERE executed_at < NOW() - INTERVAL '11 years';


-- =============================================================================
-- GRANTS
-- =============================================================================

-- Grant usage to authenticated users (via RLS)
GRANT SELECT, INSERT ON deletion_requests TO authenticated;

-- Grant all to service_role (for admin operations)
GRANT ALL ON deletion_requests TO service_role;

-- Grant execute on function to authenticated
GRANT EXECUTE ON FUNCTION pseudonymize_user TO authenticated;


-- =============================================================================
-- SUCCESS MESSAGE
-- =============================================================================

DO $$
BEGIN
    RAISE NOTICE '✅ GDPR Deletion Migration erfolgreich!';
    RAISE NOTICE '📋 Tabelle: deletion_requests';
    RAISE NOTICE '🔒 Function: pseudonymize_user()';
    RAISE NOTICE '🛡️ RLS Policies aktiviert';
    RAISE NOTICE '📊 View: deletion_requests_view';
    RAISE NOTICE '';
    RAISE NOTICE '⚠️  WICHTIG: Pseudonymisierung statt Löschung (HGB §257)!';
    RAISE NOTICE '📆 Aufbewahrungsfrist: 10 Jahre';
END $$;
