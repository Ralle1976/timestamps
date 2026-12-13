-- =============================================================================
-- TIMESTAMPS - INITIAL DATABASE SCHEMA
-- Migration: 20250116_001_initial_schema.sql
-- Autor: Ralle
-- Datum: 2025-01-16
-- =============================================================================

-- Enable UUID Extension
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- =============================================================================
-- TENANTS (Multi-Tenant Support)
-- =============================================================================
CREATE TABLE tenants (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name TEXT NOT NULL,
    slug TEXT UNIQUE NOT NULL, -- z.B. "firma-mueller-gmbh"
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    is_active BOOLEAN DEFAULT true,
    max_users INTEGER DEFAULT 50,
    subscription_tier TEXT DEFAULT 'basic' -- basic, pro, enterprise
);

-- =============================================================================
-- TENANT SETTINGS (Rundung, Auto-Ausstempelung, etc.)
-- =============================================================================
CREATE TABLE tenant_settings (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID UNIQUE NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    rundung TEXT DEFAULT '5_min' CHECK (rundung IN ('keine', '5_min', '15_min', '30_min')),
    auto_ausstempelung BOOLEAN DEFAULT false,
    auto_ausstempelung_zeit TIME DEFAULT '18:00:00',
    pause_automatisch BOOLEAN DEFAULT false,
    pause_dauer INTERVAL DEFAULT '30 minutes',
    erlaubte_edit_tage INTEGER DEFAULT 7, -- Wie viele Tage rückwirkend editierbar
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- =============================================================================
-- MITARBEITER (Users)
-- =============================================================================
CREATE TABLE mitarbeiter (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    auth_user_id UUID, -- Optional legacy external auth user ID
    email TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    vorname TEXT,
    nachname TEXT,
    personalnummer TEXT,
    rolle TEXT CHECK (rolle IN ('admin', 'kolonnenführer', 'mitarbeiter')),
    kolonne_id UUID, -- Standard-Kolonne (FK wird später erstellt)
    telefon TEXT,
    is_active BOOLEAN DEFAULT true,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(tenant_id, email)
);

-- =============================================================================
-- KOLONNEN
-- =============================================================================
CREATE TABLE kolonnen (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    beschreibung TEXT,
    kolonnenführer_id UUID REFERENCES mitarbeiter(id) ON DELETE SET NULL,
    is_active BOOLEAN DEFAULT true,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(tenant_id, name)
);

-- Add FK constraint for mitarbeiter.kolonne_id (circular reference)
ALTER TABLE mitarbeiter ADD CONSTRAINT fk_mitarbeiter_kolonne
    FOREIGN KEY (kolonne_id) REFERENCES kolonnen(id) ON DELETE SET NULL;

-- =============================================================================
-- AUFTRÄGE (Projects/Jobs)
-- =============================================================================
CREATE TABLE auftraege (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    name TEXT NOT NULL, -- z.B. "Baustelle Musterstraße 12"
    nummer TEXT, -- Auftragsnummer (optional)
    beschreibung TEXT,
    kunde TEXT,
    adresse TEXT,
    start_datum DATE,
    ende_datum DATE,
    status TEXT DEFAULT 'aktiv' CHECK (status IN ('aktiv', 'pausiert', 'abgeschlossen', 'archiviert')),
    budget_stunden NUMERIC(10,2),
    is_active BOOLEAN DEFAULT true,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(tenant_id, nummer)
);

-- =============================================================================
-- ZEITERFASSUNG (Clock In/Out)
-- =============================================================================
CREATE TABLE zeiteintrag (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES mitarbeiter(id) ON DELETE CASCADE,
    typ TEXT NOT NULL CHECK (typ IN ('kommen', 'gehen', 'pause_start', 'pause_ende', 'dienstgang')),
    auftrag_id UUID REFERENCES auftraege(id) ON DELETE SET NULL,
    kolonne_id UUID REFERENCES kolonnen(id) ON DELETE SET NULL,
    timestamp TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    timestamp_gerundet TIMESTAMPTZ, -- Nach Rundungsregel
    notiz TEXT,
    gps_lat NUMERIC(10,8), -- Optional: GPS-Koordinaten
    gps_lng NUMERIC(11,8),
    device_info TEXT, -- Optional: Browser/App Info
    is_manual BOOLEAN DEFAULT false, -- Manuell nachgetragen?
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Index für Performance
CREATE INDEX idx_zeiteintrag_user_tenant ON zeiteintrag(user_id, tenant_id);
CREATE INDEX idx_zeiteintrag_timestamp ON zeiteintrag(timestamp DESC);
CREATE INDEX idx_zeiteintrag_auftrag ON zeiteintrag(auftrag_id);

-- =============================================================================
-- ANTRÄGE (Urlaub, Krankheit, Gleitzeit)
-- =============================================================================
CREATE TABLE antrag (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES mitarbeiter(id) ON DELETE CASCADE,
    typ TEXT NOT NULL CHECK (typ IN ('urlaub', 'krank', 'gleitzeit', 'sonderurlaub', 'unbezahlt')),
    von_datum DATE NOT NULL,
    bis_datum DATE NOT NULL,
    dauer_stunden NUMERIC(10,2), -- Berechnet aus von/bis
    grund TEXT,
    status TEXT DEFAULT 'offen' CHECK (status IN ('offen', 'genehmigt', 'abgelehnt', 'zurückgezogen')),
    genehmigt_von UUID REFERENCES mitarbeiter(id) ON DELETE SET NULL,
    genehmigt_am TIMESTAMPTZ,
    ablehnungsgrund TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_antrag_user_status ON antrag(user_id, status);

-- =============================================================================
-- AUDIT LOG (Manipulationsschutz & DSGVO-Compliance)
-- =============================================================================
CREATE TABLE audit_log (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    aktion TEXT NOT NULL, -- 'clockin', 'edit', 'delete', 'approve_antrag', etc.
    entitaet_typ TEXT NOT NULL, -- 'zeiteintrag', 'antrag', 'mitarbeiter', etc.
    entitaet_id UUID NOT NULL,
    user_id UUID REFERENCES mitarbeiter(id) ON DELETE SET NULL,
    alt_wert JSONB,
    neuer_wert JSONB,
    ip_adresse INET,
    user_agent TEXT,
    timestamp TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_audit_log_tenant_timestamp ON audit_log(tenant_id, timestamp DESC);
CREATE INDEX idx_audit_log_entitaet ON audit_log(entitaet_typ, entitaet_id);

-- =============================================================================
-- ARBEITSZEITKONTEN (Stunden-Saldo pro Mitarbeiter)
-- =============================================================================
CREATE TABLE arbeitszeitkonto (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES mitarbeiter(id) ON DELETE CASCADE,
    monat DATE NOT NULL, -- Erster Tag des Monats (z.B. 2025-01-01)
    soll_stunden NUMERIC(10,2) DEFAULT 160.00, -- Standard 40h/Woche * 4 Wochen
    ist_stunden NUMERIC(10,2) DEFAULT 0.00,
    überstunden NUMERIC(10,2) GENERATED ALWAYS AS (ist_stunden - soll_stunden) STORED,
    urlaub_stunden NUMERIC(10,2) DEFAULT 0.00,
    krank_stunden NUMERIC(10,2) DEFAULT 0.00,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(tenant_id, user_id, monat)
);

-- =============================================================================
-- FUNCTIONS & TRIGGERS (werden in separater Migration angelegt)
-- =============================================================================

-- Success Message
DO $$
BEGIN
    RAISE NOTICE 'TimeStamps Initial Schema erfolgreich erstellt!';
END $$;
