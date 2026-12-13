"""ist-abgleich: arbeitstag + arbeitszeitkonto (DDL aus ORM gerendert)

Revision ID: a9b8c7d6e5f4
Revises: f1a2b3c4d5e6
Create Date: 2026-11-19

D1 Ist-Abgleich: Tagesaggregat `arbeitstag` (Schicht-Paarung, Pausen-Union
geclippt, Rundungs-Snapshot, Soll je Tag, Saldierungs-Typ) als neue Tabelle.
`arbeitszeitkonto` existierte bisher nur im Basis-Initial-SQL, nicht in
der Alembic-Kette — wird hier mit IF NOT EXISTS nachgezogen (idempotent auf
der Live-DB, vollständig für frische Umgebungen). IF NOT EXISTS fuer
arbeitstag aus demselben Grund (schema-drift-sicher).
uuid_generate_v4() erfordert die uuid-ossp-Extension (PostgreSQL-Bootstrap).

Downgrade-Hinweis: arbeitszeitkonto kann aeltere Bestandsdaten enthalten,
die nicht von dieser Revision stammen — DROP nur mit bewusster Entscheidung.
"""
from alembic import op

revision = "a9b8c7d6e5f4"
down_revision = "f1a2b3c4d5e6"
branch_labels = None
depends_on = None

_CREATE_STATEMENTS = [
    """CREATE TABLE IF NOT EXISTS arbeitstag (
	id UUID DEFAULT uuid_generate_v4() NOT NULL,
	tenant_id UUID NOT NULL,
	user_id UUID NOT NULL,
	tag DATE NOT NULL,
	schicht_start TIMESTAMP WITH TIME ZONE,
	schicht_ende TIMESTAMP WITH TIME ZONE,
	weitere_schichten JSONB,
	pausen JSONB,
	brutto_sek INTEGER DEFAULT '0' NOT NULL,
	pausen_sek INTEGER DEFAULT '0' NOT NULL,
	netto_sek INTEGER DEFAULT '0' NOT NULL,
	netto_gerundet_sek INTEGER DEFAULT '0' NOT NULL,
	rundung_typ TEXT DEFAULT 'keine' NOT NULL,
	soll_stunden NUMERIC(5, 2) DEFAULT '0.00' NOT NULL,
	saldierung_typ TEXT DEFAULT 'frei' NOT NULL,
	quelle TEXT DEFAULT 'stempel' NOT NULL,
	anomalien JSONB,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW() NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW() NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT unique_arbeitstag_tenant_user_tag UNIQUE (tenant_id, user_id, tag),
	CONSTRAINT check_saldierung_typ_values CHECK (saldierung_typ IN ('arbeit', 'urlaub', 'krank', 'feiertag', 'frei')),
	CONSTRAINT check_quelle_values CHECK (quelle IN ('stempel', 'korrektur', 'manuell')),
	CONSTRAINT check_dauern_nicht_negativ CHECK (brutto_sek >= 0 AND pausen_sek >= 0 AND netto_sek >= 0 AND netto_gerundet_sek >= 0),
	FOREIGN KEY(tenant_id) REFERENCES tenants (id) ON DELETE CASCADE,
	FOREIGN KEY(user_id) REFERENCES mitarbeiter (id) ON DELETE CASCADE
);""",
    """CREATE INDEX IF NOT EXISTS ix_arbeitstag_tenant_user_tag ON arbeitstag (tenant_id, user_id, tag);""",
    """CREATE INDEX IF NOT EXISTS ix_arbeitstag_tenant_id ON arbeitstag (tenant_id);""",
    """CREATE INDEX IF NOT EXISTS ix_arbeitstag_user_id ON arbeitstag (user_id);""",
    """CREATE TABLE IF NOT EXISTS arbeitszeitkonto (
	id UUID DEFAULT uuid_generate_v4() NOT NULL,
	tenant_id UUID NOT NULL,
	user_id UUID NOT NULL,
	monat DATE NOT NULL,
	soll_stunden NUMERIC(10, 2) DEFAULT '160.00' NOT NULL,
	ist_stunden NUMERIC(10, 2) DEFAULT '0.00' NOT NULL,
	ueberstunden NUMERIC(10, 2) GENERATED ALWAYS AS (ist_stunden - soll_stunden) STORED NOT NULL,
	urlaub_stunden NUMERIC(10, 2) DEFAULT '0.00' NOT NULL,
	krank_stunden NUMERIC(10, 2) DEFAULT '0.00' NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW() NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW() NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT unique_tenant_user_monat UNIQUE (tenant_id, user_id, monat),
	FOREIGN KEY(tenant_id) REFERENCES tenants (id) ON DELETE CASCADE,
	FOREIGN KEY(user_id) REFERENCES mitarbeiter (id) ON DELETE CASCADE
);""",
    """CREATE INDEX IF NOT EXISTS ix_arbeitszeitkonto_tenant_id ON arbeitszeitkonto (tenant_id);""",
    """CREATE INDEX IF NOT EXISTS ix_arbeitszeitkonto_user_id ON arbeitszeitkonto (user_id);""",
]

_DROP_ORDER = [
    "arbeitstag",
    "arbeitszeitkonto",
]


def upgrade():
    for stmt in _CREATE_STATEMENTS:
        op.execute(stmt)


def downgrade():
    for table in _DROP_ORDER:
        op.execute(f"DROP TABLE IF EXISTS {table} CASCADE")
