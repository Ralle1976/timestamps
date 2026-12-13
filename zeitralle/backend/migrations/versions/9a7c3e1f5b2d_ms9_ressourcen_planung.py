"""MS 9 Kapazitaets- & Ressourcenplaner: Ressourcen, Plan und Maschinenzeiten

Revision ID: 9a7c3e1f5b2d
Revises: i1a2b3c4d5e6
Create Date: 2026-12-08

Employees, machines and external workers become resources of one planning
model: qualification catalogue (with expiry date), time-valid hourly
rates, blocked days, planned entries with series templates and the
per-tenant/crew visibility horizon. Machine hours on orders
(maschinen_zeiteintraege) are the input for the later costing (MS 4).

Additive only - ten new tables, no existing table is touched. DDL rendered
from app/models/{ressource,planung}_*.py (PostgreSQL). IF NOT EXISTS keeps
the upgrade idempotent; uuid_generate_v4() requires the uuid-ossp
extension (active in PostgreSQL bootstrap).
"""
from alembic import op

revision = "9a7c3e1f5b2d"
down_revision = "i1a2b3c4d5e6"
branch_labels = None
depends_on = None

# Order matters: every table follows the tables it references.
_STATEMENTS = [
    """CREATE TABLE IF NOT EXISTS plan_qualifikationen ( id UUID DEFAULT uuid_generate_v4() NOT NULL, tenant_id UUID NOT NULL, code TEXT NOT NULL, bezeichnung TEXT NOT NULL, beschreibung TEXT, ist_aktiv BOOLEAN DEFAULT 'true' NOT NULL, created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW() NOT NULL, updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW() NOT NULL, PRIMARY KEY (id), CONSTRAINT uq_plan_qualifikation_tenant_code UNIQUE (tenant_id, code), FOREIGN KEY(tenant_id) REFERENCES tenants (id) ON DELETE CASCADE );""",

    """CREATE INDEX IF NOT EXISTS ix_plan_qualifikationen_tenant_id ON plan_qualifikationen (tenant_id);""",

    """CREATE TABLE IF NOT EXISTS ressourcen ( id UUID DEFAULT uuid_generate_v4() NOT NULL, tenant_id UUID NOT NULL, typ TEXT NOT NULL, mitarbeiter_id UUID, name TEXT, kennzeichen TEXT, kolonne_id UUID, benoetigte_qualifikation_id UUID, arbeitstage TEXT, tages_soll_stunden NUMERIC(5, 2), ist_aktiv BOOLEAN DEFAULT 'true' NOT NULL, created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW() NOT NULL, updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW() NOT NULL, PRIMARY KEY (id), CONSTRAINT check_ressource_typ CHECK (typ IN ('mitarbeiter', 'maschine', 'extern')), CONSTRAINT check_ressource_identitaet CHECK ((typ = 'mitarbeiter' AND mitarbeiter_id IS NOT NULL) OR (typ <> 'mitarbeiter' AND mitarbeiter_id IS NULL AND name IS NOT NULL)), CONSTRAINT check_ressource_bedienerpflicht CHECK (benoetigte_qualifikation_id IS NULL OR typ = 'maschine'), CONSTRAINT check_ressource_arbeitstage CHECK (arbeitstage IS NULL OR arbeitstage ~ '^(mo|di|mi|do|fr|sa|so)(,(mo|di|mi|do|fr|sa|so))*$'), CONSTRAINT check_ressource_tages_soll CHECK (tages_soll_stunden IS NULL OR (tages_soll_stunden > 0 AND tages_soll_stunden <= 24)), CONSTRAINT uq_ressource_mitarbeiter UNIQUE (mitarbeiter_id), FOREIGN KEY(tenant_id) REFERENCES tenants (id) ON DELETE CASCADE, FOREIGN KEY(mitarbeiter_id) REFERENCES mitarbeiter (id) ON DELETE CASCADE, FOREIGN KEY(kolonne_id) REFERENCES kolonnen (id) ON DELETE SET NULL, FOREIGN KEY(benoetigte_qualifikation_id) REFERENCES plan_qualifikationen (id) ON DELETE SET NULL );""",

    """CREATE INDEX IF NOT EXISTS ix_ressourcen_kolonne_id ON ressourcen (kolonne_id);""",

    """CREATE INDEX IF NOT EXISTS ix_ressourcen_tenant_id ON ressourcen (tenant_id);""",

    """CREATE TABLE IF NOT EXISTS ressource_qualifikationen ( id UUID DEFAULT uuid_generate_v4() NOT NULL, tenant_id UUID NOT NULL, ressource_id UUID NOT NULL, qualifikation_id UUID NOT NULL, ausgestellt_am DATE, gueltig_bis DATE, created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW() NOT NULL, PRIMARY KEY (id), CONSTRAINT uq_ressource_qualifikation UNIQUE (ressource_id, qualifikation_id), CONSTRAINT check_ressource_qualifikation_zeitraum CHECK (ausgestellt_am IS NULL OR gueltig_bis IS NULL OR gueltig_bis >= ausgestellt_am), FOREIGN KEY(tenant_id) REFERENCES tenants (id) ON DELETE CASCADE, FOREIGN KEY(ressource_id) REFERENCES ressourcen (id) ON DELETE CASCADE, FOREIGN KEY(qualifikation_id) REFERENCES plan_qualifikationen (id) ON DELETE CASCADE );""",

    """CREATE INDEX IF NOT EXISTS ix_ressource_qualifikationen_qualifikation_id ON ressource_qualifikationen (qualifikation_id);""",

    """CREATE INDEX IF NOT EXISTS ix_ressource_qualifikationen_ressource_id ON ressource_qualifikationen (ressource_id);""",

    """CREATE INDEX IF NOT EXISTS ix_ressource_qualifikationen_tenant_id ON ressource_qualifikationen (tenant_id);""",

    """CREATE TABLE IF NOT EXISTS ressource_stundensaetze ( id UUID DEFAULT uuid_generate_v4() NOT NULL, tenant_id UUID NOT NULL, ressource_id UUID NOT NULL, satz_eur NUMERIC(10, 2) NOT NULL, gueltig_von DATE NOT NULL, gueltig_bis DATE, created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW() NOT NULL, PRIMARY KEY (id), CONSTRAINT check_stundensatz_satz CHECK (satz_eur >= 0), CONSTRAINT check_stundensatz_zeitraum CHECK (gueltig_bis IS NULL OR gueltig_bis >= gueltig_von), FOREIGN KEY(tenant_id) REFERENCES tenants (id) ON DELETE CASCADE, FOREIGN KEY(ressource_id) REFERENCES ressourcen (id) ON DELETE CASCADE );""",

    """CREATE INDEX IF NOT EXISTS ix_ressource_stundensaetze_ressource_id ON ressource_stundensaetze (ressource_id);""",

    """CREATE INDEX IF NOT EXISTS ix_ressource_stundensaetze_tenant_id ON ressource_stundensaetze (tenant_id);""",

    """CREATE INDEX IF NOT EXISTS ix_stundensatz_ressource_gueltig ON ressource_stundensaetze (ressource_id, gueltig_von);""",

    """CREATE TABLE IF NOT EXISTS ressource_sperrzeiten ( id UUID DEFAULT uuid_generate_v4() NOT NULL, tenant_id UUID NOT NULL, ressource_id UUID NOT NULL, typ TEXT NOT NULL, von DATE NOT NULL, bis DATE NOT NULL, bezeichnung TEXT, created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW() NOT NULL, updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW() NOT NULL, PRIMARY KEY (id), CONSTRAINT check_sperrzeit_typ CHECK (typ IN ('wartung', 'tuev_uvv', 'abwesenheit', 'sonstiges')), CONSTRAINT check_sperrzeit_zeitraum CHECK (bis >= von), CONSTRAINT check_sperrzeit_abwesenheit_grundlos CHECK (typ <> 'abwesenheit' OR bezeichnung IS NULL), FOREIGN KEY(tenant_id) REFERENCES tenants (id) ON DELETE CASCADE, FOREIGN KEY(ressource_id) REFERENCES ressourcen (id) ON DELETE CASCADE );""",

    """CREATE INDEX IF NOT EXISTS ix_ressource_sperrzeiten_ressource_id ON ressource_sperrzeiten (ressource_id);""",

    """CREATE INDEX IF NOT EXISTS ix_ressource_sperrzeiten_tenant_id ON ressource_sperrzeiten (tenant_id);""",

    """CREATE TABLE IF NOT EXISTS plan_serien ( id UUID DEFAULT uuid_generate_v4() NOT NULL, tenant_id UUID NOT NULL, titel TEXT NOT NULL, rrule TEXT NOT NULL, start TIMESTAMP WITH TIME ZONE NOT NULL, dauer_minuten INTEGER NOT NULL, feiertags_regel TEXT DEFAULT 'auslassen' NOT NULL, auftrag_id UUID, kolonne_id UUID, beschreibung TEXT, ressourcen_ids JSONB NOT NULL, ist_aktiv BOOLEAN DEFAULT 'true' NOT NULL, generiert_bis TIMESTAMP WITH TIME ZONE, created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW() NOT NULL, updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW() NOT NULL, PRIMARY KEY (id), CONSTRAINT check_plan_serie_dauer CHECK (dauer_minuten > 0), CONSTRAINT check_plan_serie_feiertags_regel CHECK (feiertags_regel IN ('auslassen', 'verschieben', 'ignorieren')), FOREIGN KEY(tenant_id) REFERENCES tenants (id) ON DELETE CASCADE, FOREIGN KEY(auftrag_id) REFERENCES auftraege (id) ON DELETE SET NULL, FOREIGN KEY(kolonne_id) REFERENCES kolonnen (id) ON DELETE SET NULL );""",

    """CREATE INDEX IF NOT EXISTS ix_plan_serien_auftrag_id ON plan_serien (auftrag_id);""",

    """CREATE INDEX IF NOT EXISTS ix_plan_serien_kolonne_id ON plan_serien (kolonne_id);""",

    """CREATE INDEX IF NOT EXISTS ix_plan_serien_tenant_id ON plan_serien (tenant_id);""",

    """CREATE TABLE IF NOT EXISTS plan_eintraege ( id UUID DEFAULT uuid_generate_v4() NOT NULL, tenant_id UUID NOT NULL, serie_id UUID, serie_start TIMESTAMP WITH TIME ZONE, titel TEXT NOT NULL, start TIMESTAMP WITH TIME ZONE NOT NULL, ende TIMESTAMP WITH TIME ZONE NOT NULL, status TEXT DEFAULT 'entwurf' NOT NULL, auftrag_id UUID, kolonne_id UUID, ausnahme_grund TEXT, notiz TEXT, created_by UUID, created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW() NOT NULL, updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW() NOT NULL, PRIMARY KEY (id), CONSTRAINT check_plan_eintrag_status CHECK (status IN ('entwurf', 'vorgemerkt', 'freigegeben', 'bestaetigt', 'abgeschlossen', 'entfallen')), CONSTRAINT check_plan_eintrag_zeitraum CHECK (ende > start), CONSTRAINT uq_plan_eintrag_serie_slot UNIQUE (serie_id, serie_start), FOREIGN KEY(tenant_id) REFERENCES tenants (id) ON DELETE CASCADE, FOREIGN KEY(serie_id) REFERENCES plan_serien (id) ON DELETE SET NULL, FOREIGN KEY(auftrag_id) REFERENCES auftraege (id) ON DELETE SET NULL, FOREIGN KEY(kolonne_id) REFERENCES kolonnen (id) ON DELETE SET NULL, FOREIGN KEY(created_by) REFERENCES mitarbeiter (id) ON DELETE SET NULL );""",

    """CREATE INDEX IF NOT EXISTS ix_plan_eintraege_auftrag_id ON plan_eintraege (auftrag_id);""",

    """CREATE INDEX IF NOT EXISTS ix_plan_eintraege_kolonne_id ON plan_eintraege (kolonne_id);""",

    """CREATE INDEX IF NOT EXISTS ix_plan_eintraege_serie_id ON plan_eintraege (serie_id);""",

    """CREATE INDEX IF NOT EXISTS ix_plan_eintraege_tenant_id ON plan_eintraege (tenant_id);""",

    """CREATE INDEX IF NOT EXISTS ix_plan_eintraege_tenant_zeitraum ON plan_eintraege (tenant_id, start, ende);""",

    """CREATE TABLE IF NOT EXISTS plan_eintrag_ressourcen ( eintrag_id UUID NOT NULL, ressource_id UUID NOT NULL, PRIMARY KEY (eintrag_id, ressource_id), FOREIGN KEY(eintrag_id) REFERENCES plan_eintraege (id) ON DELETE CASCADE, FOREIGN KEY(ressource_id) REFERENCES ressourcen (id) ON DELETE CASCADE );""",

    """CREATE INDEX IF NOT EXISTS ix_plan_eintrag_ressourcen_ressource_id ON plan_eintrag_ressourcen (ressource_id);""",

    """CREATE TABLE IF NOT EXISTS plan_einstellungen ( id UUID DEFAULT uuid_generate_v4() NOT NULL, tenant_id UUID NOT NULL, kolonne_id UUID, sichtbarkeits_horizont_tage INTEGER DEFAULT '28' NOT NULL, updated_by UUID, created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW() NOT NULL, updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW() NOT NULL, PRIMARY KEY (id), CONSTRAINT check_plan_einstellung_horizont CHECK (sichtbarkeits_horizont_tage BETWEEN 1 AND 365), FOREIGN KEY(tenant_id) REFERENCES tenants (id) ON DELETE CASCADE, FOREIGN KEY(kolonne_id) REFERENCES kolonnen (id) ON DELETE CASCADE, FOREIGN KEY(updated_by) REFERENCES mitarbeiter (id) ON DELETE SET NULL );""",

    """CREATE INDEX IF NOT EXISTS ix_plan_einstellungen_tenant_id ON plan_einstellungen (tenant_id);""",

    """CREATE UNIQUE INDEX IF NOT EXISTS uq_plan_einstellungen_kolonne ON plan_einstellungen (kolonne_id) WHERE kolonne_id IS NOT NULL;""",

    """CREATE UNIQUE INDEX IF NOT EXISTS uq_plan_einstellungen_tenant ON plan_einstellungen (tenant_id) WHERE kolonne_id IS NULL;""",

    """CREATE TABLE IF NOT EXISTS maschinen_zeiteintraege ( id UUID DEFAULT uuid_generate_v4() NOT NULL, tenant_id UUID NOT NULL, ressource_id UUID NOT NULL, auftrag_id UUID, plan_eintrag_id UUID, mitarbeiter_id UUID, start TIMESTAMP WITH TIME ZONE NOT NULL, ende TIMESTAMP WITH TIME ZONE, pause_minuten INTEGER DEFAULT '0' NOT NULL, notiz TEXT, storniert BOOLEAN DEFAULT 'false' NOT NULL, storno_grund TEXT, storno_am TIMESTAMP WITH TIME ZONE, created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW() NOT NULL, updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW() NOT NULL, PRIMARY KEY (id), CONSTRAINT check_maschinenzeit_zeitraum CHECK (ende IS NULL OR ende > start), CONSTRAINT check_maschinenzeit_pause CHECK (pause_minuten >= 0), CONSTRAINT check_maschinenzeit_storno CHECK ((NOT storniert AND storno_grund IS NULL) OR (storniert AND storno_grund IS NOT NULL)), FOREIGN KEY(tenant_id) REFERENCES tenants (id) ON DELETE CASCADE, FOREIGN KEY(ressource_id) REFERENCES ressourcen (id) ON DELETE RESTRICT, FOREIGN KEY(auftrag_id) REFERENCES auftraege (id) ON DELETE SET NULL, FOREIGN KEY(plan_eintrag_id) REFERENCES plan_eintraege (id) ON DELETE SET NULL, FOREIGN KEY(mitarbeiter_id) REFERENCES mitarbeiter (id) ON DELETE SET NULL );""",

    """CREATE INDEX IF NOT EXISTS ix_maschinen_zeiteintraege_auftrag_id ON maschinen_zeiteintraege (auftrag_id);""",

    """CREATE INDEX IF NOT EXISTS ix_maschinen_zeiteintraege_plan_eintrag_id ON maschinen_zeiteintraege (plan_eintrag_id);""",

    """CREATE INDEX IF NOT EXISTS ix_maschinen_zeiteintraege_ressource_id ON maschinen_zeiteintraege (ressource_id);""",

    """CREATE INDEX IF NOT EXISTS ix_maschinen_zeiteintraege_tenant_id ON maschinen_zeiteintraege (tenant_id);""",

    """CREATE INDEX IF NOT EXISTS ix_maschinenzeit_ressource_start ON maschinen_zeiteintraege (ressource_id, start);""",

    """CREATE UNIQUE INDEX IF NOT EXISTS uq_maschinenzeit_laufend ON maschinen_zeiteintraege (ressource_id) WHERE ende IS NULL AND NOT storniert;""",

    # Nachschärfung (SOLL-Planer): Ausnahme-Flags je Termin und Serie.
    # ALTER statt Spalte im CREATE, damit auch eine bereits angelegte
    # Tabelle dieser Revision die Felder bekommt (idempotent).
    """ALTER TABLE plan_eintraege ADD COLUMN IF NOT EXISTS include_saturdays BOOLEAN DEFAULT 'false' NOT NULL;""",

    """ALTER TABLE plan_eintraege ADD COLUMN IF NOT EXISTS include_sundays BOOLEAN DEFAULT 'false' NOT NULL;""",

    """ALTER TABLE plan_eintraege ADD COLUMN IF NOT EXISTS include_holidays BOOLEAN DEFAULT 'false' NOT NULL;""",

    """ALTER TABLE plan_serien ADD COLUMN IF NOT EXISTS include_saturdays BOOLEAN DEFAULT 'false' NOT NULL;""",

    """ALTER TABLE plan_serien ADD COLUMN IF NOT EXISTS include_sundays BOOLEAN DEFAULT 'false' NOT NULL;""",

    """ALTER TABLE plan_serien ADD COLUMN IF NOT EXISTS include_holidays BOOLEAN DEFAULT 'false' NOT NULL;""",
]

_DROP_ORDER = [
    "maschinen_zeiteintraege",
    "plan_einstellungen",
    "plan_eintrag_ressourcen",
    "plan_eintraege",
    "plan_serien",
    "ressource_sperrzeiten",
    "ressource_stundensaetze",
    "ressource_qualifikationen",
    "ressourcen",
    "plan_qualifikationen"
]


def upgrade():
    for stmt in _STATEMENTS:
        op.execute(stmt)


def downgrade():
    for table in _DROP_ORDER:
        op.execute(f"DROP TABLE IF EXISTS {table} CASCADE")
