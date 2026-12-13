"""add export, data_breach and jugendschutz tables (schema-drift fix)

Revision ID: f1a2b3c4d5e6
Revises: e7f2b8c4d9a1
Create Date: 2026-11-18

Aktive Router (export, data_breach, jarbschg) nutzten Tabellen, die keine
Migration erzeugt hat. DDL aus den ORM-Modellen gerendert (PostgreSQL).
IF NOT EXISTS: bestehende Produktiv-DBs koennen einzelne Tabellen bereits manuell
enthalten; Upgrade bleibt idempotent. uuid_generate_v4() erfordert die
uuid-ossp-Extension (im PostgreSQL-Bootstrap aktiv).
"""
from alembic import op

revision = "f1a2b3c4d5e6"
down_revision = "e7f2b8c4d9a1"
branch_labels = None
depends_on = None

_CREATE_STATEMENTS = [
    """CREATE TABLE IF NOT EXISTS export_jobs (
	id UUID DEFAULT uuid_generate_v4() NOT NULL, 
	tenant_id UUID NOT NULL, 
	erstellt_von UUID, 
	export_typ VARCHAR(50) NOT NULL, 
	zeitraum_von TIMESTAMP WITH TIME ZONE NOT NULL, 
	zeitraum_bis TIMESTAMP WITH TIME ZONE NOT NULL, 
	format VARCHAR(10) NOT NULL, 
	status VARCHAR(20) DEFAULT 'PENDING' NOT NULL, 
	datei_pfad TEXT, 
	pruefsumme_sha256 VARCHAR(64), 
	erstellt_am TIMESTAMP WITH TIME ZONE DEFAULT NOW() NOT NULL, 
	abgeschlossen_am TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	CONSTRAINT check_export_typ_values CHECK (export_typ IN ('SV_PRUEFUNG', 'LOHNSTEUER', 'FKS_ZOLL')), 
	CONSTRAINT check_format_values CHECK (format IN ('CSV', 'XML')), 
	CONSTRAINT check_status_values CHECK (status IN ('PENDING', 'PROCESSING', 'COMPLETED', 'FAILED')), 
	CONSTRAINT check_zeitraum_valid CHECK (zeitraum_bis >= zeitraum_von), 
	FOREIGN KEY(tenant_id) REFERENCES tenants (id) ON DELETE CASCADE, 
	FOREIGN KEY(erstellt_von) REFERENCES mitarbeiter (id) ON DELETE SET NULL
);""",
    """CREATE INDEX IF NOT EXISTS idx_export_jobs_erstellt ON export_jobs (erstellt_am DESC);""",
    """CREATE INDEX IF NOT EXISTS idx_export_jobs_tenant_status ON export_jobs (tenant_id, status);""",
    """CREATE INDEX IF NOT EXISTS idx_export_jobs_typ_zeitraum ON export_jobs (export_typ, zeitraum_von, zeitraum_bis);""",
    """CREATE INDEX IF NOT EXISTS ix_export_jobs_tenant_id ON export_jobs (tenant_id);""",
    """CREATE TABLE IF NOT EXISTS export_templates (
	id UUID DEFAULT uuid_generate_v4() NOT NULL, 
	tenant_id UUID NOT NULL, 
	name VARCHAR(255) NOT NULL, 
	export_typ VARCHAR(50) NOT NULL, 
	feldschema JSONB NOT NULL, 
	encoding VARCHAR(50) DEFAULT 'UTF-8' NOT NULL, 
	trennzeichen VARCHAR(10) DEFAULT ';' NOT NULL, 
	aktiv BOOLEAN DEFAULT 'true' NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT check_template_export_typ_values CHECK (export_typ IN ('SV_PRUEFUNG', 'LOHNSTEUER', 'FKS_ZOLL')), 
	CONSTRAINT check_encoding_values CHECK (encoding IN ('UTF-8', 'ISO-8859-1', 'UTF-16')), 
	FOREIGN KEY(tenant_id) REFERENCES tenants (id) ON DELETE CASCADE
);""",
    """CREATE INDEX IF NOT EXISTS idx_export_templates_aktiv ON export_templates (aktiv);""",
    """CREATE INDEX IF NOT EXISTS idx_export_templates_tenant_typ ON export_templates (tenant_id, export_typ);""",
    """CREATE INDEX IF NOT EXISTS ix_export_templates_tenant_id ON export_templates (tenant_id);""",
    """CREATE TABLE IF NOT EXISTS export_protokoll (
	id UUID DEFAULT uuid_generate_v4() NOT NULL, 
	export_job_id UUID NOT NULL, 
	aktion VARCHAR(100) NOT NULL, 
	details JSONB, 
	zeitstempel TIMESTAMP WITH TIME ZONE DEFAULT NOW() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(export_job_id) REFERENCES export_jobs (id) ON DELETE CASCADE
);""",
    """CREATE INDEX IF NOT EXISTS idx_export_protokoll_aktion ON export_protokoll (aktion);""",
    """CREATE INDEX IF NOT EXISTS idx_export_protokoll_job_zeit ON export_protokoll (export_job_id, zeitstempel DESC);""",
    """CREATE INDEX IF NOT EXISTS ix_export_protokoll_export_job_id ON export_protokoll (export_job_id);""",
    """CREATE TABLE IF NOT EXISTS archivierte_exports (
	id UUID DEFAULT uuid_generate_v4() NOT NULL, 
	export_job_id UUID NOT NULL, 
	archiv_pfad TEXT NOT NULL, 
	signatur TEXT, 
	signiert_am TIMESTAMP WITH TIME ZONE, 
	aufbewahrungsfrist_bis TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(export_job_id) REFERENCES export_jobs (id) ON DELETE CASCADE
);""",
    """CREATE INDEX IF NOT EXISTS idx_archivierte_exports_aufbewahrung ON archivierte_exports (aufbewahrungsfrist_bis);""",
    """CREATE UNIQUE INDEX IF NOT EXISTS ix_archivierte_exports_export_job_id ON archivierte_exports (export_job_id);""",
    """CREATE TABLE IF NOT EXISTS data_breaches (
	id UUID DEFAULT uuid_generate_v4() NOT NULL, 
	tenant_id UUID NOT NULL, 
	reported_by UUID, 
	reported_at TIMESTAMP WITH TIME ZONE DEFAULT NOW() NOT NULL, 
	description TEXT NOT NULL, 
	affected_data_categories JSONB, 
	approximate_data_subjects_count INTEGER, 
	risk_level TEXT NOT NULL, 
	risk_classification_rationale TEXT, 
	status TEXT NOT NULL, 
	notification_deadline TIMESTAMP WITH TIME ZONE, 
	authority_notified_at TIMESTAMP WITH TIME ZONE, 
	notifications JSONB, 
	remediation_logs JSONB, 
	timeline JSONB, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(tenant_id) REFERENCES tenants (id) ON DELETE CASCADE, 
	FOREIGN KEY(reported_by) REFERENCES mitarbeiter (id) ON DELETE SET NULL
);""",
    """CREATE INDEX IF NOT EXISTS idx_data_breach_status ON data_breaches (status);""",
    """CREATE INDEX IF NOT EXISTS idx_data_breach_tenant_reported ON data_breaches (tenant_id, reported_at);""",
    """CREATE INDEX IF NOT EXISTS ix_data_breaches_tenant_id ON data_breaches (tenant_id);""",
    """CREATE TABLE IF NOT EXISTS jugendschutz_profil (
	id UUID DEFAULT uuid_generate_v4() NOT NULL, 
	tenant_id UUID NOT NULL, 
	employee_id UUID NOT NULL, 
	geburtsdatum DATE NOT NULL, 
	altersgruppe VARCHAR(20) NOT NULL, 
	vollzeitschulpflicht BOOLEAN DEFAULT 'false' NOT NULL, 
	berufsschultage INTEGER, 
	ausbildungsverhaeltnis BOOLEAN DEFAULT 'false' NOT NULL, 
	eltern_email TEXT, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW() NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT check_altersgruppe_values CHECK (altersgruppe IN ('KIND', 'JUGENDLICH', 'VOLLJAEHRIG')), 
	CONSTRAINT check_berufsschultage_range CHECK (berufsschultage >= 0 AND berufsschultage <= 7), 
	CONSTRAINT unique_tenant_employee_jugendschutz UNIQUE (tenant_id, employee_id), 
	FOREIGN KEY(tenant_id) REFERENCES tenants (id) ON DELETE CASCADE, 
	FOREIGN KEY(employee_id) REFERENCES mitarbeiter (id) ON DELETE CASCADE
);""",
    """CREATE UNIQUE INDEX IF NOT EXISTS ix_jugendschutz_profil_employee_id ON jugendschutz_profil (employee_id);""",
    """CREATE INDEX IF NOT EXISTS ix_jugendschutz_profil_tenant_id ON jugendschutz_profil (tenant_id);""",
    """CREATE TABLE IF NOT EXISTS jugendschutz_restriktion (
	id UUID DEFAULT uuid_generate_v4() NOT NULL, 
	tenant_id UUID NOT NULL, 
	employee_id UUID NOT NULL, 
	profil_id UUID NOT NULL, 
	max_tagesarbeitszeit INTEGER DEFAULT '8' NOT NULL, 
	max_wochenarbeitszeit INTEGER DEFAULT '40' NOT NULL, 
	arbeitszeitfenster_start VARCHAR(5) DEFAULT '06:00' NOT NULL, 
	arbeitszeitfenster_ende VARCHAR(5) DEFAULT '20:00' NOT NULL, 
	nachtarbeitsverbot BOOLEAN DEFAULT 'true' NOT NULL, 
	sonntagsarbeitsverbot BOOLEAN DEFAULT 'true' NOT NULL, 
	feiertagsarbeitsverbot BOOLEAN DEFAULT 'true' NOT NULL, 
	min_destruhezeit_nach_nachtarbeit INTEGER DEFAULT '14' NOT NULL, 
	ersatzruhetag_nach_sonntagsarbeit BOOLEAN DEFAULT 'true' NOT NULL, 
	ausnahme_genehmigt BOOLEAN DEFAULT 'false' NOT NULL, 
	ausnahme_begruendung TEXT, 
	ausnahme_gueltig_bis DATE, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW() NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT check_max_tagesarbeitszeit_range CHECK (max_tagesarbeitszeit >= 0 AND max_tagesarbeitszeit <= 24), 
	CONSTRAINT check_max_wochenarbeitszeit_range CHECK (max_wochenarbeitszeit >= 0 AND max_wochenarbeitszeit <= 168), 
	CONSTRAINT check_arbeitszeitfenster_start_format CHECK (char_length(arbeitszeitfenster_start) = 5 AND arbeitszeitfenster_start LIKE '__:__'), 
	CONSTRAINT check_arbeitszeitfenster_ende_format CHECK (char_length(arbeitszeitfenster_ende) = 5 AND arbeitszeitfenster_ende LIKE '__:__'), 
	CONSTRAINT check_min_destruhezeit_range CHECK (min_destruhezeit_nach_nachtarbeit >= 0 AND min_destruhezeit_nach_nachtarbeit <= 48), 
	CONSTRAINT unique_tenant_employee_restriktion UNIQUE (tenant_id, employee_id), 
	FOREIGN KEY(tenant_id) REFERENCES tenants (id) ON DELETE CASCADE, 
	FOREIGN KEY(employee_id) REFERENCES mitarbeiter (id) ON DELETE CASCADE, 
	FOREIGN KEY(profil_id) REFERENCES jugendschutz_profil (id) ON DELETE CASCADE
);""",
    """CREATE UNIQUE INDEX IF NOT EXISTS ix_jugendschutz_restriktion_employee_id ON jugendschutz_restriktion (employee_id);""",
    """CREATE INDEX IF NOT EXISTS ix_jugendschutz_restriktion_profil_id ON jugendschutz_restriktion (profil_id);""",
    """CREATE INDEX IF NOT EXISTS ix_jugendschutz_restriktion_tenant_id ON jugendschutz_restriktion (tenant_id);""",
    """CREATE TABLE IF NOT EXISTS jugendschutz_verstoss (
	id UUID DEFAULT uuid_generate_v4() NOT NULL, 
	tenant_id UUID NOT NULL, 
	employee_id UUID NOT NULL, 
	profil_id UUID NOT NULL, 
	datum DATE NOT NULL, 
	verstoss_typ VARCHAR(50) NOT NULL, 
	schweregrad VARCHAR(20) NOT NULL, 
	beschreibung TEXT NOT NULL, 
	gemeldet_an TEXT, 
	gemeldet_am TIMESTAMP WITH TIME ZONE, 
	meldung_gesendet BOOLEAN DEFAULT 'false' NOT NULL, 
	massnahme TEXT, 
	abhilfe_bis DATE, 
	abgeschlossen BOOLEAN DEFAULT 'false' NOT NULL, 
	abgeschlossen_am TIMESTAMP WITH TIME ZONE, 
	system_benachrichtigung BOOLEAN DEFAULT 'true' NOT NULL, 
	blockierung_erfolgt BOOLEAN DEFAULT 'false' NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW() NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT check_verstoss_typ_values CHECK (verstoss_typ IN ('MAX_TAGESARBEITSZEIT', 'MAX_WOCHENARBEITSZEIT', 'ARBEITSZEITFENSTER', 'NACHTARBEIT', 'SONNTAGSARBEIT', 'FEIERTAGSARBEIT', 'PAUSE_NICHT_EINGEHALTEN', 'KEINE_ERSATZRUHETAG', 'MIN_DESTFREIZEIT')), 
	CONSTRAINT check_schweregrad_values CHECK (schweregrad IN ('INFO', 'WARNUNG', 'KRITISCH', 'BLOCKIERUNG')), 
	FOREIGN KEY(tenant_id) REFERENCES tenants (id) ON DELETE CASCADE, 
	FOREIGN KEY(employee_id) REFERENCES mitarbeiter (id) ON DELETE CASCADE, 
	FOREIGN KEY(profil_id) REFERENCES jugendschutz_profil (id) ON DELETE CASCADE
);""",
    """CREATE INDEX IF NOT EXISTS idx_jugendschutz_verstoss_employee_date ON jugendschutz_verstoss (employee_id, datum);""",
    """CREATE INDEX IF NOT EXISTS idx_jugendschutz_verstoss_schweregrad ON jugendschutz_verstoss (schweregrad);""",
    """CREATE INDEX IF NOT EXISTS idx_jugendschutz_verstoss_tenant_date ON jugendschutz_verstoss (tenant_id, datum);""",
    """CREATE INDEX IF NOT EXISTS idx_jugendschutz_verstoss_typ ON jugendschutz_verstoss (verstoss_typ);""",
    """CREATE INDEX IF NOT EXISTS ix_jugendschutz_verstoss_datum ON jugendschutz_verstoss (datum);""",
    """CREATE INDEX IF NOT EXISTS ix_jugendschutz_verstoss_employee_id ON jugendschutz_verstoss (employee_id);""",
    """CREATE INDEX IF NOT EXISTS ix_jugendschutz_verstoss_profil_id ON jugendschutz_verstoss (profil_id);""",
    """CREATE INDEX IF NOT EXISTS ix_jugendschutz_verstoss_tenant_id ON jugendschutz_verstoss (tenant_id);""",
]

_DROP_ORDER = [
    "jugendschutz_verstoss",
    "jugendschutz_restriktion",
    "jugendschutz_profil",
    "data_breaches",
    "archivierte_exports",
    "export_protokoll",
    "export_templates",
    "export_jobs",
]


def upgrade():
    for stmt in _CREATE_STATEMENTS:
        op.execute(stmt)


def downgrade():
    for table in _DROP_ORDER:
        op.execute(f"DROP TABLE IF EXISTS {table} CASCADE")
