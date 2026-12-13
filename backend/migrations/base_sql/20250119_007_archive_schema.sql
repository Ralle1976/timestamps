-- =============================================================================
-- TIMESTAMPS - 10-JAHRES-ARCHIVIERUNG (HGB §257)
-- Migration: 20250119_007_archive_schema.sql
-- Autor: Ralle
-- Datum: 2025-01-19
-- =============================================================================
--
-- RECHTLICHE GRUNDLAGE:
-- - HGB §257: Aufbewahrung von Unterlagen für 10 Jahre
-- - §283b HGB: Freiheitsstrafe bis 2 Jahre bei fehlender Archivierung
-- - DSGVO Art. 17: Recht auf Löschung nach Aufbewahrungsfrist
--
-- ARCHIVIERUNGSSTRATEGIE:
-- 1. Production-Tabellen: Nur aktuelle Daten (<1 Jahr)
-- 2. Archive-Tabellen: Read-Only Daten (1-10 Jahre alt)
-- 3. Nach 10 Jahren: DSGVO-konforme Löschung
-- =============================================================================

-- =============================================================================
-- ARCHIVE-TABELLEN (Read-Only)
-- =============================================================================

-- Archivierte Zeiteinträge (älter als 1 Jahr)
CREATE TABLE zeiteintrag_archive (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    user_id UUID NOT NULL,
    typ TEXT NOT NULL CHECK (typ IN ('kommen', 'gehen', 'pause_start', 'pause_ende', 'dienstgang')),
    timestamp TIMESTAMPTZ NOT NULL,
    auftrag_id UUID,
    kolonne_id UUID,
    notiz TEXT,
    koordinaten POINT,
    foto_url TEXT,
    device_info JSONB,
    erstellt_von UUID,
    geaendert_von UUID,
    geaendert_am TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL,
    -- Archivierungs-Metadaten
    archived_at TIMESTAMPTZ DEFAULT NOW(),
    archived_by UUID,
    archive_reason TEXT DEFAULT 'retention_policy'
);

-- Index für schnelle Abfragen
CREATE INDEX idx_zeiteintrag_archive_tenant ON zeiteintrag_archive(tenant_id);
CREATE INDEX idx_zeiteintrag_archive_user ON zeiteintrag_archive(user_id);
CREATE INDEX idx_zeiteintrag_archive_timestamp ON zeiteintrag_archive(timestamp);
CREATE INDEX idx_zeiteintrag_archive_archived_at ON zeiteintrag_archive(archived_at);

-- Archivierte Anträge (älter als 1 Jahr)
CREATE TABLE antrag_archive (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    user_id UUID NOT NULL,
    typ TEXT NOT NULL CHECK (typ IN ('urlaub', 'krank', 'gleitzeit', 'sonderurlaub', 'unbezahlt')),
    von_datum DATE NOT NULL,
    bis_datum DATE NOT NULL,
    anzahl_tage NUMERIC(5,2),
    dauer_stunden NUMERIC(10,2),
    grund TEXT,
    status TEXT NOT NULL CHECK (status IN ('offen', 'genehmigt', 'abgelehnt', 'zurückgezogen', 'angezeigt')),
    genehmigt_von UUID,
    genehmigt_am TIMESTAMPTZ,
    ablehnungsgrund TEXT,
    kommentar TEXT,
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL,
    -- Archivierungs-Metadaten
    archived_at TIMESTAMPTZ DEFAULT NOW(),
    archived_by UUID,
    archive_reason TEXT DEFAULT 'retention_policy'
);

CREATE INDEX idx_antrag_archive_tenant ON antrag_archive(tenant_id);
CREATE INDEX idx_antrag_archive_user ON antrag_archive(user_id);
CREATE INDEX idx_antrag_archive_von_datum ON antrag_archive(von_datum);

-- Archivierte Arbeitszeitkonten (älter als 1 Jahr)
CREATE TABLE arbeitszeitkonto_archive (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    user_id UUID NOT NULL,
    monat DATE NOT NULL,
    soll_stunden NUMERIC(10,2) DEFAULT 160.00,
    ist_stunden NUMERIC(10,2) DEFAULT 0.00,
    überstunden NUMERIC(10,2),
    urlaub_stunden NUMERIC(10,2) DEFAULT 0.00,
    krank_stunden NUMERIC(10,2) DEFAULT 0.00,
    sonderurlaub_stunden NUMERIC(10,2) DEFAULT 0.00,
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL,
    -- Archivierungs-Metadaten
    archived_at TIMESTAMPTZ DEFAULT NOW(),
    archived_by UUID,
    archive_reason TEXT DEFAULT 'retention_policy'
);

CREATE INDEX idx_arbeitszeitkonto_archive_tenant ON arbeitszeitkonto_archive(tenant_id);
CREATE INDEX idx_arbeitszeitkonto_archive_user ON arbeitszeitkonto_archive(user_id);
CREATE INDEX idx_arbeitszeitkonto_archive_monat ON arbeitszeitkonto_archive(monat);

-- =============================================================================
-- ARCHIVE-METADATEN
-- =============================================================================
CREATE TABLE archive_metadata (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    archive_date DATE NOT NULL DEFAULT CURRENT_DATE,
    table_name TEXT NOT NULL,
    record_count INTEGER NOT NULL DEFAULT 0,
    from_date DATE,
    to_date DATE,
    checksum TEXT, -- SHA256 Checksumme für Integritätsprüfung
    archive_size_bytes BIGINT,
    status TEXT DEFAULT 'completed' CHECK (status IN ('in_progress', 'completed', 'failed')),
    error_message TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    created_by UUID,
    CONSTRAINT unique_archive_per_tenant_table_date
        UNIQUE(tenant_id, table_name, archive_date)
);

CREATE INDEX idx_archive_metadata_tenant ON archive_metadata(tenant_id);
CREATE INDEX idx_archive_metadata_table ON archive_metadata(table_name);
CREATE INDEX idx_archive_metadata_date ON archive_metadata(archive_date);

-- =============================================================================
-- RLS POLICIES FÜR ARCHIVE (Read-Only!)
-- =============================================================================

-- Enable RLS auf allen Archive-Tabellen
ALTER TABLE zeiteintrag_archive ENABLE ROW LEVEL SECURITY;
ALTER TABLE antrag_archive ENABLE ROW LEVEL SECURITY;
ALTER TABLE arbeitszeitkonto_archive ENABLE ROW LEVEL SECURITY;
ALTER TABLE archive_metadata ENABLE ROW LEVEL SECURITY;

-- Zeiteintrag Archive: Nur Admins können lesen
CREATE POLICY "Admins can view archived zeiteinträge"
    ON zeiteintrag_archive FOR SELECT
    USING (
        tenant_id IN (
            SELECT tenant_id FROM mitarbeiter
            WHERE auth_user_id = auth.uid()
            AND rolle = 'admin'
        )
    );

-- WICHTIG: INSERT/UPDATE/DELETE komplett blockieren (Read-Only!)
CREATE POLICY "Archive zeiteinträge cannot be modified"
    ON zeiteintrag_archive FOR ALL
    USING (false);

-- Antrag Archive: Nur Admins können lesen
CREATE POLICY "Admins can view archived anträge"
    ON antrag_archive FOR SELECT
    USING (
        tenant_id IN (
            SELECT tenant_id FROM mitarbeiter
            WHERE auth_user_id = auth.uid()
            AND rolle = 'admin'
        )
    );

CREATE POLICY "Archive anträge cannot be modified"
    ON antrag_archive FOR ALL
    USING (false);

-- Arbeitszeitkonto Archive: Nur Admins können lesen
CREATE POLICY "Admins can view archived arbeitszeitkonten"
    ON arbeitszeitkonto_archive FOR SELECT
    USING (
        tenant_id IN (
            SELECT tenant_id FROM mitarbeiter
            WHERE auth_user_id = auth.uid()
            AND rolle = 'admin'
        )
    );

CREATE POLICY "Archive arbeitszeitkonten cannot be modified"
    ON arbeitszeitkonto_archive FOR ALL
    USING (false);

-- Archive Metadata: Admins können lesen
CREATE POLICY "Admins can view archive metadata"
    ON archive_metadata FOR SELECT
    USING (
        tenant_id IN (
            SELECT tenant_id FROM mitarbeiter
            WHERE auth_user_id = auth.uid()
            AND rolle = 'admin'
        )
    );

CREATE POLICY "Archive metadata cannot be modified by users"
    ON archive_metadata FOR ALL
    USING (false);

-- =============================================================================
-- ARCHIVIERUNGS-FUNKTIONEN
-- =============================================================================

-- Funktion: Archiviere alte Daten (älter als cutoff_date)
CREATE OR REPLACE FUNCTION archive_old_data(
    p_tenant_id UUID,
    p_cutoff_date DATE DEFAULT (CURRENT_DATE - INTERVAL '1 year')
)
RETURNS TABLE(
    table_name TEXT,
    archived_count INTEGER,
    status TEXT,
    error_message TEXT
) AS $$
DECLARE
    v_count INTEGER;
    v_checksum TEXT;
    v_metadata_id UUID;
BEGIN
    -- =================================================================
    -- 1. ZEITEINTRÄGE ARCHIVIEREN
    -- =================================================================
    BEGIN
        -- Erstelle Metadata-Eintrag
        INSERT INTO archive_metadata (
            tenant_id, table_name, status, from_date, to_date
        ) VALUES (
            p_tenant_id, 'zeiteintrag', 'in_progress',
            (SELECT MIN(DATE(timestamp)) FROM zeiteintrag
             WHERE tenant_id = p_tenant_id AND timestamp < p_cutoff_date),
            p_cutoff_date
        ) RETURNING id INTO v_metadata_id;

        -- Archiviere Daten
        --
        -- Die Spalten der Archivtabelle bleiben unveraendert (in der
        -- Produktion liegen schon Archive darin). Die Quelltabelle hat
        -- sich aber weiterentwickelt: GPS steht jetzt in gps_lat/gps_lng
        -- statt in koordinaten, Foto und Bearbeitungsspalten gibt es
        -- nicht mehr. Die fehlenden Werte werden als NULL archiviert.
        INSERT INTO zeiteintrag_archive (
            id, tenant_id, user_id, typ, timestamp, auftrag_id, kolonne_id,
            notiz, koordinaten, foto_url, device_info, erstellt_von,
            geaendert_von, geaendert_am, created_at, updated_at,
            archived_by, archived_at
        )
        SELECT
            id, tenant_id, user_id, typ, timestamp, auftrag_id, kolonne_id,
            notiz, point(gps_lng, gps_lat), NULL::TEXT, to_jsonb(device_info),
            NULL::UUID, NULL::UUID, NULL::TIMESTAMPTZ, created_at, updated_at,
            auth.uid(), NOW()
        FROM zeiteintrag
        WHERE tenant_id = p_tenant_id
          AND timestamp < p_cutoff_date
          AND id NOT IN (SELECT id FROM zeiteintrag_archive); -- Duplikate vermeiden

        GET DIAGNOSTICS v_count = ROW_COUNT;

        -- Berechne Checksumme (vereinfacht)
        SELECT MD5(string_agg(id::TEXT, ',' ORDER BY timestamp))
        INTO v_checksum
        FROM zeiteintrag_archive
        WHERE tenant_id = p_tenant_id;

        -- Update Metadata
        UPDATE archive_metadata
        SET record_count = v_count,
            checksum = v_checksum,
            status = 'completed'
        WHERE id = v_metadata_id;

        table_name := 'zeiteintrag';
        archived_count := v_count;
        status := 'completed';
        error_message := NULL;
        RETURN NEXT;

    EXCEPTION WHEN OTHERS THEN
        UPDATE archive_metadata
        SET status = 'failed',
            error_message = SQLERRM
        WHERE id = v_metadata_id;

        table_name := 'zeiteintrag';
        archived_count := 0;
        status := 'failed';
        error_message := SQLERRM;
        RETURN NEXT;
    END;

    -- =================================================================
    -- 2. ANTRÄGE ARCHIVIEREN
    -- =================================================================
    BEGIN
        INSERT INTO archive_metadata (
            tenant_id, table_name, status, from_date, to_date
        ) VALUES (
            p_tenant_id, 'antrag', 'in_progress',
            (SELECT MIN(von_datum) FROM antrag
             WHERE tenant_id = p_tenant_id AND created_at < p_cutoff_date),
            p_cutoff_date
        ) RETURNING id INTO v_metadata_id;

        -- anzahl_tage gibt es in der Quelle nicht mehr (dort steht
        -- dauer_stunden), die Tage werden aus dem Zeitraum berechnet.
        -- dauer_stunden und ablehnungsgrund kommen mit ins Archiv, sonst
        -- ginge bei der 10-jaehrigen Aufbewahrung Information verloren.
        INSERT INTO antrag_archive (
            id, tenant_id, user_id, typ, von_datum, bis_datum, anzahl_tage,
            dauer_stunden, grund, status, genehmigt_von, genehmigt_am,
            ablehnungsgrund, created_at, updated_at, archived_by, archived_at
        )
        SELECT
            id, tenant_id, user_id, typ, von_datum, bis_datum,
            (bis_datum - von_datum + 1),
            dauer_stunden, grund, antrag.status, genehmigt_von, genehmigt_am,
            ablehnungsgrund, created_at, updated_at, auth.uid(), NOW()
        FROM antrag
        WHERE tenant_id = p_tenant_id
          AND created_at < p_cutoff_date
          AND id NOT IN (SELECT id FROM antrag_archive);

        GET DIAGNOSTICS v_count = ROW_COUNT;

        UPDATE archive_metadata
        SET record_count = v_count, status = 'completed'
        WHERE id = v_metadata_id;

        table_name := 'antrag';
        archived_count := v_count;
        status := 'completed';
        error_message := NULL;
        RETURN NEXT;

    EXCEPTION WHEN OTHERS THEN
        UPDATE archive_metadata
        SET status = 'failed', error_message = SQLERRM
        WHERE id = v_metadata_id;

        table_name := 'antrag';
        archived_count := 0;
        status := 'failed';
        error_message := SQLERRM;
        RETURN NEXT;
    END;

    -- =================================================================
    -- 3. ARBEITSZEITKONTEN ARCHIVIEREN
    -- =================================================================
    BEGIN
        INSERT INTO archive_metadata (
            tenant_id, table_name, status, from_date, to_date
        ) VALUES (
            p_tenant_id, 'arbeitszeitkonto', 'in_progress',
            (SELECT MIN(monat) FROM arbeitszeitkonto
             WHERE tenant_id = p_tenant_id AND monat < p_cutoff_date),
            p_cutoff_date
        ) RETURNING id INTO v_metadata_id;

        -- sonderurlaub_stunden gibt es in der Quelle nicht mehr - die
        -- Archivspalte bleibt erhalten (in der Produktion liegen schon
        -- Archive darin) und wird mit 0 befuellt.
        INSERT INTO arbeitszeitkonto_archive (
            id, tenant_id, user_id, monat, soll_stunden, ist_stunden,
            überstunden, urlaub_stunden, krank_stunden, sonderurlaub_stunden,
            created_at, updated_at, archived_by, archived_at
        )
        SELECT
            id, tenant_id, user_id, monat, soll_stunden, ist_stunden,
            überstunden, urlaub_stunden, krank_stunden, 0,
            created_at, updated_at, auth.uid(), NOW()
        FROM arbeitszeitkonto
        WHERE tenant_id = p_tenant_id
          AND monat < p_cutoff_date
          AND id NOT IN (SELECT id FROM arbeitszeitkonto_archive);

        GET DIAGNOSTICS v_count = ROW_COUNT;

        UPDATE archive_metadata
        SET record_count = v_count, status = 'completed'
        WHERE id = v_metadata_id;

        table_name := 'arbeitszeitkonto';
        archived_count := v_count;
        status := 'completed';
        error_message := NULL;
        RETURN NEXT;

    EXCEPTION WHEN OTHERS THEN
        UPDATE archive_metadata
        SET status = 'failed', error_message = SQLERRM
        WHERE id = v_metadata_id;

        table_name := 'arbeitszeitkonto';
        archived_count := 0;
        status := 'failed';
        error_message := SQLERRM;
        RETURN NEXT;
    END;

END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- =============================================================================
-- 10-JAHRES-LÖSCHUNG (DSGVO-konform nach HGB-Frist)
-- =============================================================================

CREATE OR REPLACE FUNCTION delete_old_archived_data(
    p_tenant_id UUID,
    p_retention_years INTEGER DEFAULT 10
)
RETURNS TABLE(
    table_name TEXT,
    deleted_count INTEGER,
    cutoff_date DATE
) AS $$
DECLARE
    v_cutoff_date DATE;
    v_count INTEGER;
BEGIN
    -- Berechne Cutoff-Datum (10 Jahre)
    v_cutoff_date := CURRENT_DATE - (p_retention_years || ' years')::INTERVAL;

    -- =================================================================
    -- 1. LÖSCHE ALTE ZEITEINTRÄGE (>10 Jahre)
    -- =================================================================
    DELETE FROM zeiteintrag_archive
    WHERE tenant_id = p_tenant_id
      AND timestamp < v_cutoff_date;

    GET DIAGNOSTICS v_count = ROW_COUNT;

    -- Audit-Log
    --
    -- entitaet_id ist NOT NULL, die Loeschung betrifft aber viele Zeilen.
    -- Die Kennung wird darum aus Mandant, Tabelle und Stichtag abgeleitet -
    -- derselbe Loeschvorgang hat damit dieselbe Kennung.
    INSERT INTO audit_log (
        tenant_id, aktion, entitaet_typ, entitaet_id, neuer_wert
    ) VALUES (
        p_tenant_id, 'archive_deletion_10y', 'zeiteintrag_archive',
        md5(
            p_tenant_id::text || ':zeiteintrag_archive:' || v_cutoff_date::text
        )::uuid,
        jsonb_build_object(
            'deleted_count', v_count,
            'cutoff_date', v_cutoff_date,
            'retention_years', p_retention_years
        )
    );

    table_name := 'zeiteintrag_archive';
    deleted_count := v_count;
    cutoff_date := v_cutoff_date;
    RETURN NEXT;

    -- =================================================================
    -- 2. LÖSCHE ALTE ANTRÄGE (>10 Jahre)
    -- =================================================================
    DELETE FROM antrag_archive
    WHERE tenant_id = p_tenant_id
      AND von_datum < v_cutoff_date;

    GET DIAGNOSTICS v_count = ROW_COUNT;

    table_name := 'antrag_archive';
    deleted_count := v_count;
    cutoff_date := v_cutoff_date;
    RETURN NEXT;

    -- =================================================================
    -- 3. LÖSCHE ALTE ARBEITSZEITKONTEN (>10 Jahre)
    -- =================================================================
    DELETE FROM arbeitszeitkonto_archive
    WHERE tenant_id = p_tenant_id
      AND monat < v_cutoff_date;

    GET DIAGNOSTICS v_count = ROW_COUNT;

    table_name := 'arbeitszeitkonto_archive';
    deleted_count := v_count;
    cutoff_date := v_cutoff_date;
    RETURN NEXT;

    -- =================================================================
    -- 4. LÖSCHE ALTE METADATEN (>10 Jahre)
    -- =================================================================
    DELETE FROM archive_metadata
    WHERE tenant_id = p_tenant_id
      AND archive_date < v_cutoff_date;

    GET DIAGNOSTICS v_count = ROW_COUNT;

    table_name := 'archive_metadata';
    deleted_count := v_count;
    cutoff_date := v_cutoff_date;
    RETURN NEXT;

END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- =============================================================================
-- HILFSFUNKTIONEN
-- =============================================================================

-- Funktion: Prüfe Archiv-Integrität
CREATE OR REPLACE FUNCTION verify_archive_integrity(
    p_tenant_id UUID,
    p_table_name TEXT DEFAULT 'zeiteintrag'
)
RETURNS TABLE(
    is_valid BOOLEAN,
    expected_checksum TEXT,
    actual_checksum TEXT,
    message TEXT
) AS $$
DECLARE
    v_expected TEXT;
    v_actual TEXT;
BEGIN
    -- Hole gespeicherte Checksumme
    SELECT checksum INTO v_expected
    FROM archive_metadata
    WHERE tenant_id = p_tenant_id
      AND table_name = p_table_name
    ORDER BY archive_date DESC
    LIMIT 1;

    -- Berechne aktuelle Checksumme
    IF p_table_name = 'zeiteintrag' THEN
        SELECT MD5(string_agg(id::TEXT, ',' ORDER BY timestamp))
        INTO v_actual
        FROM zeiteintrag_archive
        WHERE tenant_id = p_tenant_id;
    END IF;

    -- Vergleiche
    is_valid := (v_expected = v_actual);
    expected_checksum := v_expected;
    actual_checksum := v_actual;

    IF is_valid THEN
        message := 'Archive integrity verified successfully';
    ELSE
        message := 'Archive integrity check FAILED! Data may be corrupted.';
    END IF;

    RETURN NEXT;
END;
$$ LANGUAGE plpgsql;

-- =============================================================================
-- KOMMENTARE FÜR DOKUMENTATION
-- =============================================================================

COMMENT ON TABLE zeiteintrag_archive IS
'Archivierte Zeiteinträge (älter als 1 Jahr). Read-Only gemäß HGB §257 (10 Jahre Aufbewahrung).';

COMMENT ON TABLE antrag_archive IS
'Archivierte Anträge (älter als 1 Jahr). Read-Only gemäß HGB §257 (10 Jahre Aufbewahrung).';

COMMENT ON TABLE arbeitszeitkonto_archive IS
'Archivierte Arbeitszeitkonten (älter als 1 Jahr). Read-Only gemäß HGB §257 (10 Jahre Aufbewahrung).';

COMMENT ON TABLE archive_metadata IS
'Metadaten über Archivierungsvorgänge. Enthält Checksummen für Integritätsprüfung.';

COMMENT ON FUNCTION archive_old_data IS
'Archiviert Daten älter als cutoff_date (Standard: 1 Jahr). WICHTIG: Löscht NICHT aus Production-Tabellen!';

COMMENT ON FUNCTION delete_old_archived_data IS
'Löscht archivierte Daten älter als 10 Jahre (HGB §257 + DSGVO Art. 17).';

COMMENT ON FUNCTION verify_archive_integrity IS
'Prüft Integrität der archivierten Daten via Checksumme.';

-- =============================================================================
-- MIGRATION ABGESCHLOSSEN
-- =============================================================================
