-- =============================================================================
-- TIMESTAMPS - ROW LEVEL SECURITY (RLS) POLICIES
-- Migration: 20250116_002_rls_policies.sql
-- Zweck: Multi-Tenant Data Isolation via PostgreSQL RLS policies
-- =============================================================================

-- Enable RLS on all tables
ALTER TABLE tenants ENABLE ROW LEVEL SECURITY;
ALTER TABLE tenant_settings ENABLE ROW LEVEL SECURITY;
ALTER TABLE mitarbeiter ENABLE ROW LEVEL SECURITY;
ALTER TABLE kolonnen ENABLE ROW LEVEL SECURITY;
ALTER TABLE auftraege ENABLE ROW LEVEL SECURITY;
ALTER TABLE zeiteintrag ENABLE ROW LEVEL SECURITY;
ALTER TABLE antrag ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_log ENABLE ROW LEVEL SECURITY;
ALTER TABLE arbeitszeitkonto ENABLE ROW LEVEL SECURITY;

-- =============================================================================
-- HELPER FUNCTION: Get Tenant ID from JWT
-- =============================================================================
CREATE OR REPLACE FUNCTION auth.tenant_id()
RETURNS UUID AS $$
    SELECT COALESCE(
        current_setting('request.jwt.claims', true)::json->>'tenant_id',
        NULL
    )::UUID;
$$ LANGUAGE SQL STABLE;

-- =============================================================================
-- HELPER FUNCTION: Get User ID from JWT
-- =============================================================================
CREATE OR REPLACE FUNCTION auth.user_id()
RETURNS UUID AS $$
    SELECT COALESCE(
        auth.uid(),
        NULL
    );
$$ LANGUAGE SQL STABLE;

-- =============================================================================
-- HELPER FUNCTION: Check if User is Admin
-- =============================================================================
CREATE OR REPLACE FUNCTION auth.is_admin()
RETURNS BOOLEAN AS $$
    SELECT EXISTS (
        SELECT 1 FROM mitarbeiter
        WHERE id = auth.user_id()
        AND rolle = 'admin'
    );
$$ LANGUAGE SQL STABLE;

-- =============================================================================
-- TENANTS - RLS Policies
-- =============================================================================
CREATE POLICY "Users can view their own tenant"
    ON tenants FOR SELECT
    USING (id = auth.tenant_id());

CREATE POLICY "Only admins can update tenants"
    ON tenants FOR UPDATE
    USING (id = auth.tenant_id() AND auth.is_admin());

-- =============================================================================
-- TENANT_SETTINGS - RLS Policies
-- =============================================================================
CREATE POLICY "Users can view their tenant settings"
    ON tenant_settings FOR SELECT
    USING (tenant_id = auth.tenant_id());

CREATE POLICY "Only admins can update tenant settings"
    ON tenant_settings FOR UPDATE
    USING (tenant_id = auth.tenant_id() AND auth.is_admin());

-- =============================================================================
-- MITARBEITER - RLS Policies
-- =============================================================================
CREATE POLICY "Users can view mitarbeiter in their tenant"
    ON mitarbeiter FOR SELECT
    USING (tenant_id = auth.tenant_id());

CREATE POLICY "Admins can insert mitarbeiter"
    ON mitarbeiter FOR INSERT
    WITH CHECK (tenant_id = auth.tenant_id() AND auth.is_admin());

CREATE POLICY "Admins can update mitarbeiter"
    ON mitarbeiter FOR UPDATE
    USING (tenant_id = auth.tenant_id() AND auth.is_admin());

CREATE POLICY "Users can update their own profile"
    ON mitarbeiter FOR UPDATE
    USING (id = auth.user_id());

CREATE POLICY "Admins can delete mitarbeiter"
    ON mitarbeiter FOR DELETE
    USING (tenant_id = auth.tenant_id() AND auth.is_admin());

-- =============================================================================
-- KOLONNEN - RLS Policies
-- =============================================================================
CREATE POLICY "Users can view kolonnen in their tenant"
    ON kolonnen FOR SELECT
    USING (tenant_id = auth.tenant_id());

CREATE POLICY "Admins can manage kolonnen"
    ON kolonnen FOR ALL
    USING (tenant_id = auth.tenant_id() AND auth.is_admin());

-- =============================================================================
-- AUFTRÄGE - RLS Policies
-- =============================================================================
CREATE POLICY "Users can view aufträge in their tenant"
    ON auftraege FOR SELECT
    USING (tenant_id = auth.tenant_id());

CREATE POLICY "Admins and Kolonnenführer can manage aufträge"
    ON auftraege FOR ALL
    USING (
        tenant_id = auth.tenant_id()
        AND (auth.is_admin() OR EXISTS (
            SELECT 1 FROM mitarbeiter
            WHERE id = auth.user_id() AND rolle IN ('admin', 'kolonnenführer')
        ))
    );

-- =============================================================================
-- ZEITEINTRAG - RLS Policies
-- =============================================================================
CREATE POLICY "Users can view their own zeiteinträge"
    ON zeiteintrag FOR SELECT
    USING (
        tenant_id = auth.tenant_id()
        AND (user_id = auth.user_id() OR auth.is_admin())
    );

CREATE POLICY "Users can insert their own zeiteinträge"
    ON zeiteintrag FOR INSERT
    WITH CHECK (
        tenant_id = auth.tenant_id()
        AND user_id = auth.user_id()
    );

CREATE POLICY "Users can update recent zeiteinträge"
    ON zeiteintrag FOR UPDATE
    USING (
        tenant_id = auth.tenant_id()
        AND user_id = auth.user_id()
        AND timestamp > NOW() - INTERVAL '7 days' -- Configurable via tenant_settings
    );

CREATE POLICY "Admins can manage all zeiteinträge"
    ON zeiteintrag FOR ALL
    USING (tenant_id = auth.tenant_id() AND auth.is_admin());

-- =============================================================================
-- ANTRAG - RLS Policies
-- =============================================================================
CREATE POLICY "Users can view their own anträge"
    ON antrag FOR SELECT
    USING (
        tenant_id = auth.tenant_id()
        AND (user_id = auth.user_id() OR auth.is_admin())
    );

CREATE POLICY "Users can insert their own anträge"
    ON antrag FOR INSERT
    WITH CHECK (
        tenant_id = auth.tenant_id()
        AND user_id = auth.user_id()
    );

CREATE POLICY "Admins can approve/reject anträge"
    ON antrag FOR UPDATE
    USING (tenant_id = auth.tenant_id() AND auth.is_admin());

-- =============================================================================
-- AUDIT_LOG - RLS Policies
-- =============================================================================
CREATE POLICY "Only admins can view audit logs"
    ON audit_log FOR SELECT
    USING (tenant_id = auth.tenant_id() AND auth.is_admin());

CREATE POLICY "System can insert audit logs"
    ON audit_log FOR INSERT
    WITH CHECK (tenant_id = auth.tenant_id());

-- =============================================================================
-- ARBEITSZEITKONTO - RLS Policies
-- =============================================================================
CREATE POLICY "Users can view their own arbeitszeitkonto"
    ON arbeitszeitkonto FOR SELECT
    USING (
        tenant_id = auth.tenant_id()
        AND (user_id = auth.user_id() OR auth.is_admin())
    );

CREATE POLICY "System can manage arbeitszeitkonto"
    ON arbeitszeitkonto FOR ALL
    USING (tenant_id = auth.tenant_id());

-- =============================================================================
-- SUCCESS MESSAGE
-- =============================================================================
DO $$
BEGIN
    RAISE NOTICE 'RLS Policies erfolgreich erstellt - Multi-Tenant Isolation aktiv!';
END $$;
