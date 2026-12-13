-- JArbSchG (Jugendarbeitsschutz) Tabellen
-- Migration für Youth Protection Models
-- Erstellt: 2025-11-23

-- ==============================================
-- JUGENDSCHUTZ_PROFIL TABELLE
-- ==============================================
CREATE TABLE IF NOT EXISTS jugendschutz_profil (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    employee_id UUID NOT NULL REFERENCES mitarbeiter(id) ON DELETE CASCADE,
    
    -- Persönliche Informationen
    geburtsdatum DATE NOT NULL,
    altersgruppe VARCHAR(20) NOT NULL CHECK (altersgruppe IN ('KIND', 'JUGENDLICH', 'VOLLJAEHRIG')),
    
    -- Schulpflicht
    vollzeitschulpflicht BOOLEAN DEFAULT false,
    berufsschultage INTEGER CHECK (berufsschultage >= 0 AND berufsschultage <= 7),
    
    -- Zusätzliche Informationen
    ausbildungsverhaeltnis BOOLEAN DEFAULT false,
    eltern_email TEXT,
    
    -- Timestamps
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    
    -- Constraints
    CONSTRAINT unique_tenant_employee_jugendschutz UNIQUE (tenant_id, employee_id)
);

-- Indexe für Performance
CREATE INDEX IF NOT EXISTS idx_jugendschutz_profil_tenant ON jugendschutz_profil(tenant_id);
CREATE INDEX IF NOT EXISTS idx_jugendschutz_profil_employee ON jugendschutz_profil(employee_id);
CREATE INDEX IF NOT EXISTS idx_jugendschutz_profil_altersgruppe ON jugendschutz_profil(altersgruppe);
CREATE INDEX IF NOT EXISTS idx_jugendschutz_profil_geburtsdatum ON jugendschutz_profil(geburtsdatum);

-- Trigger für updated_at
CREATE OR REPLACE FUNCTION update_jugendschutz_profil_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trigger_jugendschutz_profil_updated_at
    BEFORE UPDATE ON jugendschutz_profil
    FOR EACH ROW
    EXECUTE FUNCTION update_jugendschutz_profil_updated_at();

-- ==============================================
-- JUGENDSCHUTZ_RESTRIKTION TABELLE
-- ==============================================
CREATE TABLE IF NOT EXISTS jugendschutz_restriktion (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    employee_id UUID NOT NULL REFERENCES mitarbeiter(id) ON DELETE CASCADE,
    profil_id UUID NOT NULL REFERENCES jugendschutz_profil(id) ON DELETE CASCADE,
    
    -- Arbeitszeitbeschränkungen
    max_tagesarbeitszeit INTEGER NOT NULL DEFAULT 8 CHECK (max_tagesarbeitszeit >= 0 AND max_tagesarbeitszeit <= 24),
    max_wochenarbeitszeit INTEGER NOT NULL DEFAULT 40 CHECK (max_wochenarbeitszeit >= 0 AND max_wochenarbeitszeit <= 168),
    
    -- Arbeitszeitfenster
    arbeitszeitfenster_start VARCHAR(5) NOT NULL DEFAULT '06:00' CHECK (char_length(arbeitszeitfenster_start) = 5 AND arbeitszeitfenster_start LIKE '__:__'),
    arbeitszeitfenster_ende VARCHAR(5) NOT NULL DEFAULT '20:00' CHECK (char_length(arbeitszeitfenster_ende) = 5 AND arbeitszeitfenster_ende LIKE '__:__'),
    
    -- Arbeitsverbote
    nachtarbeitsverbot BOOLEAN DEFAULT true,
    sonntagsarbeitsverbot BOOLEAN DEFAULT true,
    feiertagsarbeitsverbot BOOLEAN DEFAULT true,
    
    -- Spezialregeln
    min_destruhezeit_nach_nachtarbeit INTEGER NOT NULL DEFAULT 14 CHECK (min_destruhezeit_nach_nachtarbeit >= 0 AND min_destruhezeit_nach_nachtarbeit <= 48),
    ersatzruhetag_nach_sonntagsarbeit BOOLEAN DEFAULT true,
    
    -- Ausnahmen (falls genehmigt)
    ausnahme_genehmigt BOOLEAN DEFAULT false,
    ausnahme_begruendung TEXT,
    ausnahme_gueltig_bis DATE,
    
    -- Timestamps
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    
    -- Constraints
    CONSTRAINT unique_tenant_employee_restriktion UNIQUE (tenant_id, employee_id)
);

-- Indexe für Performance
CREATE INDEX IF NOT EXISTS idx_jugendschutz_restriktion_tenant ON jugendschutz_restriktion(tenant_id);
CREATE INDEX IF NOT EXISTS idx_jugendschutz_restriktion_employee ON jugendschutz_restriktion(employee_id);
CREATE INDEX IF NOT EXISTS idx_jugendschutz_restriktion_profil ON jugendschutz_restriktion(profil_id);

-- Trigger für updated_at
CREATE TRIGGER trigger_jugendschutz_restriktion_updated_at
    BEFORE UPDATE ON jugendschutz_restriktion
    FOR EACH ROW
    EXECUTE FUNCTION update_jugendschutz_profil_updated_at();

-- ==============================================
-- JUGENDSCHUTZ_VERSTOSS TABELLE
-- ==============================================
CREATE TABLE IF NOT EXISTS jugendschutz_verstoss (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    employee_id UUID NOT NULL REFERENCES mitarbeiter(id) ON DELETE CASCADE,
    profil_id UUID NOT NULL REFERENCES jugendschutz_profil(id) ON DELETE CASCADE,
    
    -- Verstoß-Details
    datum DATE NOT NULL,
    verstoss_typ VARCHAR(50) NOT NULL CHECK (verstoss_typ IN ('MAX_TAGESARBEITSZEIT', 'MAX_WOCHENARBEITSZEIT', 'ARBEITSZEITFENSTER', 'NACHTARBEIT', 'SONNTAGSARBEIT', 'FEIERTAGSARBEIT', 'PAUSE_NICHT_EINGEHALTEN', 'KEINE_ERSATZRUHETAG', 'MIN_DESTFREIZEIT')),
    schweregrad VARCHAR(20) NOT NULL CHECK (schweregrad IN ('INFO', 'WARNUNG', 'KRITISCH', 'BLOCKIERUNG')),
    beschreibung TEXT NOT NULL,
    
    -- Meldeinformationen
    gemeldet_an TEXT,
    gemeldet_am TIMESTAMPTZ,
    meldung_gesendet BOOLEAN DEFAULT false,
    
    -- Abhilfemaßnahmen
    massnahme TEXT,
    abhilfe_bis DATE,
    abgeschlossen BOOLEAN DEFAULT false,
    abgeschlossen_am TIMESTAMPTZ,
    
    -- System-Informationen
    system_benachrichtigung BOOLEAN DEFAULT true,
    blockierung_erfolgt BOOLEAN DEFAULT false,
    
    -- Timestamps
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    
    -- Indexe werden separat erstellt
    CONSTRAINT jugendschutz_verstoss_employee_date_fkey FOREIGN KEY (employee_id) REFERENCES mitarbeiter(id) ON DELETE CASCADE
);

-- Performance-Indexe
CREATE INDEX IF NOT EXISTS idx_jugendschutz_verstoss_tenant ON jugendschutz_verstoss(tenant_id);
CREATE INDEX IF NOT EXISTS idx_jugendschutz_verstoss_employee ON jugendschutz_verstoss(employee_id);
CREATE INDEX IF NOT EXISTS idx_jugendschutz_verstoss_profil ON jugendschutz_verstoss(profil_id);
CREATE INDEX IF NOT EXISTS idx_jugendschutz_verstoss_employee_date ON jugendschutz_verstoss(employee_id, datum);
CREATE INDEX IF NOT EXISTS idx_jugendschutz_verstoss_tenant_date ON jugendschutz_verstoss(tenant_id, datum);
CREATE INDEX IF NOT EXISTS idx_jugendschutz_verstoss_datum ON jugendschutz_verstoss(datum);
CREATE INDEX IF NOT EXISTS idx_jugendschutz_verstoss_typ ON jugendschutz_verstoss(verstoss_typ);
CREATE INDEX IF NOT EXISTS idx_jugendschutz_verstoss_schweregrad ON jugendschutz_verstoss(schweregrad);
CREATE INDEX IF NOT EXISTS idx_jugendschutz_verstoss_abgeschlossen ON jugendschutz_verstoss(abgeschlossen);

-- Trigger für updated_at
CREATE TRIGGER trigger_jugendschutz_verstoss_updated_at
    BEFORE UPDATE ON jugendschutz_verstoss
    FOR EACH ROW
    EXECUTE FUNCTION update_jugendschutz_profil_updated_at();

-- ==============================================
-- RLS (Row Level Security) POLICIES
-- ==============================================

-- RLS für jugendschutz_profil
ALTER TABLE jugendschutz_profil ENABLE ROW LEVEL SECURITY;

CREATE POLICY jugendschutz_profil_tenant_isolation ON jugendschutz_profil
    FOR ALL TO authenticated
    USING (tenant_id = current_setting('app.current_tenant')::UUID);

-- RLS für jugendschutz_restriktion
ALTER TABLE jugendschutz_restriktion ENABLE ROW LEVEL SECURITY;

CREATE POLICY jugendschutz_restriktion_tenant_isolation ON jugendschutz_restriktion
    FOR ALL TO authenticated
    USING (tenant_id = current_setting('app.current_tenant')::UUID);

-- RLS für jugendschutz_verstoss
ALTER TABLE jugendschutz_verstoss ENABLE ROW LEVEL SECURITY;

CREATE POLICY jugendschutz_verstoss_tenant_isolation ON jugendschutz_verstoss
    FOR ALL TO authenticated
    USING (tenant_id = current_setting('app.current_tenant')::UUID);

-- ==============================================
-- HELFER-FUNKTIONEN
-- ==============================================

-- Funktion zur automatischen Altersgruppen-Berechnung
CREATE OR REPLACE FUNCTION berechne_altersgruppe(geburtsdatum DATE)
RETURNS TEXT AS $$
DECLARE
    alter_in_jahren INTEGER;
BEGIN
    alter_in_jahren := DATE_PART('year', AGE(CURRENT_DATE, geburtsdatum));
    
    IF alter_in_jahren < 15 THEN
        RETURN 'KIND';
    ELSIF alter_in_jahren < 18 THEN
        RETURN 'JUGENDLICH';
    ELSE
        RETURN 'VOLLJAEHRIG';
    END IF;
END;
$$ LANGUAGE plpgsql IMMUTABLE;

-- Funktion zur automatischen Altersgruppen-Aktualisierung
CREATE OR REPLACE FUNCTION aktualisiere_altersgruppe()
RETURNS TRIGGER AS $$
BEGIN
    NEW.altersgruppe := berechne_altersgruppe(NEW.geburtsdatum);
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Trigger für automatische Altersgruppen-Berechnung
CREATE TRIGGER trigger_auto_altersgruppe
    BEFORE INSERT OR UPDATE OF geburtsdatum ON jugendschutz_profil
    FOR EACH ROW
    EXECUTE FUNCTION aktualisiere_altersgruppe();

-- ==============================================
-- VIEWS FÜR BEQUEMEN ZUGRIFF
-- ==============================================

-- View für vollständige Jugendschutz-Informationen
CREATE OR REPLACE VIEW jugendschutz_uebersicht AS
SELECT 
    p.id as profil_id,
    p.employee_id,
    p.geburtsdatum,
    p.altersgruppe,
    -- alter_in_jahren und ist_jarbchg_relevant sind berechnete Werte, keine
    -- Spalten: so rechnet es auch berechne_altersgruppe() bzw. das Modell.
    DATE_PART('year', AGE(CURRENT_DATE, p.geburtsdatum))::INTEGER AS alter_in_jahren,
    p.vollzeitschulpflicht,
    p.berufsschultage,
    p.ausbildungsverhaeltnis,
    p.eltern_email,
    (p.altersgruppe IN ('KIND', 'JUGENDLICH')) AS ist_jarbchg_relevant,
    r.max_tagesarbeitszeit,
    r.max_wochenarbeitszeit,
    r.arbeitszeitfenster_start,
    r.arbeitszeitfenster_ende,
    r.nachtarbeitsverbot,
    r.sonntagsarbeitsverbot,
    r.feiertagsarbeitsverbot,
    r.ausnahme_genehmigt,
    COUNT(v.id) FILTER (WHERE NOT v.abgeschlossen) as offene_verstoesse,
    COUNT(v.id) as gesamt_verstoesse
FROM jugendschutz_profil p
LEFT JOIN jugendschutz_restriktion r ON p.employee_id = r.employee_id
LEFT JOIN jugendschutz_verstoss v ON p.employee_id = v.employee_id
GROUP BY p.id, r.id;

-- View für kritische Verstöße
CREATE OR REPLACE VIEW kritische_jugendschutz_verstoesse AS
SELECT 
    v.*,
    p.altersgruppe,
    DATE_PART('year', AGE(CURRENT_DATE, p.geburtsdatum))::INTEGER AS alter_in_jahren,
    m.name as mitarbeiter_name,
    m.email as mitarbeiter_email
FROM jugendschutz_verstoss v
JOIN jugendschutz_profil p ON v.profil_id = p.id
JOIN mitarbeiter m ON v.employee_id = m.id
WHERE v.schweregrad IN ('KRITISCH', 'BLOCKIERUNG')
  AND NOT v.abgeschlossen;

-- ==============================================
-- KOMMENTARE UND DOKUMENTATION
-- ==============================================

COMMENT ON TABLE jugendschutz_profil IS 'Jugendschutz-Profile für Mitarbeiter mit Altersklassifizierung und Schulpflicht-Informationen';
COMMENT ON TABLE jugendschutz_restriktion IS 'Arbeitszeit-Restriktionen für jugendliche Mitarbeiter nach JArbSchG';
COMMENT ON TABLE jugendschutz_verstoss IS 'Dokumentation von JArbSchG-Verstößen für Audit-Zwecke';

COMMENT ON COLUMN jugendschutz_profil.altersgruppe IS 'Altersgruppe: KIND (unter 15), JUGENDLICH (15-17), VOLLJAEHRIG (18+)';
COMMENT ON COLUMN jugendschutz_profil.vollzeitschulpflicht IS 'Vollzeitschulpflicht gemäß JArbSchG §2 Abs. 3';
COMMENT ON COLUMN jugendschutz_profil.berufsschultage IS 'Anzahl der Berufsschultage pro Woche';

COMMENT ON COLUMN jugendschutz_restriktion.max_tagesarbeitszeit IS 'Maximale tägliche Arbeitszeit in Stunden (Standard: 8 für Jugendliche)';
COMMENT ON COLUMN jugendschutz_restriktion.max_wochenarbeitszeit IS 'Maximale wöchentliche Arbeitszeit in Stunden (Standard: 40 für Jugendliche)';
COMMENT ON COLUMN jugendschutz_restriktion.nachtarbeitsverbot IS 'Verbot von Nachtarbeit zwischen 20:00 und 06:00 Uhr';
COMMENT ON COLUMN jugendschutz_restriktion.sonntagsarbeitsverbot IS 'Verbot von Sonntagsarbeit';

COMMENT ON COLUMN jugendschutz_verstoss.verstoss_typ IS 'Typ des Verstoßes gegen JArbSchG-Bestimmungen';
COMMENT ON COLUMN jugendschutz_verstoss.schweregrad IS 'Schweregrad: INFO, WARNUNG, KRITISCH, BLOCKIERUNG';
COMMENT ON COLUMN jugendschutz_verstoss.blockierung_erfolgt IS 'Gab es eine harte Blockierung der Zeiterfassung?';

-- Fertig! 🎉
-- Diese Migration erstellt alle notwendigen Tabellen für JArbSchG-Konformität