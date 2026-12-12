"""kolonne_mitglied (ORG-014) + auftraege.kolonne_id (AUF-023)

Revision ID: b8c7d6e5f4a3
Revises: a9b8c7d6e5f4
Create Date: 2026-11-19

D3: normalized crew memberships. ORG-014 allows employees in multiple
crews; `kolonne_mitglied` is the m:n table (rolle mitglied|fuehrer,
ist_haupt as primary-crew flag, validity window). mitarbeiter.kolonne_id
stays as legacy shortcut and is synced by KolonneRepo when ist_haupt is
set (no data migration: legacy column keeps working unchanged).

AUF-023: auftraege.kolonne_id chains Mitarbeiter -> Kolonne -> Auftrag.

Additive only: kolonnen/auftraege exist in the Supabase initial SQL
(20250116_001) — no CREATE TABLE for them, just ADD COLUMN IF NOT EXISTS.
CREATE TABLE IF NOT EXISTS keeps the upgrade idempotent on environments
where the table was already created manually. uuid_generate_v4()
requires the uuid-ossp extension (active in Supabase by default).
"""
from alembic import op

revision = "b8c7d6e5f4a3"
down_revision = "a9b8c7d6e5f4"
branch_labels = None
depends_on = None

_STATEMENTS = [
    # DDL rendered from app/models/kolonne_mitglied.py
    """CREATE TABLE IF NOT EXISTS kolonne_mitglied (
	id UUID DEFAULT uuid_generate_v4() NOT NULL,
	tenant_id UUID NOT NULL,
	kolonne_id UUID NOT NULL,
	user_id UUID NOT NULL,
	rolle TEXT DEFAULT 'mitglied' NOT NULL,
	ist_haupt BOOLEAN DEFAULT 'false' NOT NULL,
	gueltig_von DATE,
	gueltig_bis DATE,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW() NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW() NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT check_kolonne_mitglied_rolle CHECK (rolle IN ('mitglied', 'fuehrer')),
	CONSTRAINT check_kolonne_mitglied_zeitraum CHECK (gueltig_von IS NULL OR gueltig_bis IS NULL OR gueltig_von <= gueltig_bis),
	CONSTRAINT uq_kolonne_mitglied UNIQUE (kolonne_id, user_id),
	FOREIGN KEY(tenant_id) REFERENCES tenants (id) ON DELETE CASCADE,
	FOREIGN KEY(kolonne_id) REFERENCES kolonnen (id) ON DELETE CASCADE,
	FOREIGN KEY(user_id) REFERENCES mitarbeiter (id) ON DELETE CASCADE
);""",
    """CREATE INDEX IF NOT EXISTS ix_kolonne_mitglied_tenant_id ON kolonne_mitglied (tenant_id);""",
    """CREATE INDEX IF NOT EXISTS ix_kolonne_mitglied_kolonne_id ON kolonne_mitglied (kolonne_id);""",
    """CREATE INDEX IF NOT EXISTS ix_kolonne_mitglied_user_id ON kolonne_mitglied (user_id);""",
    # At most one primary crew per employee (ORG-014)
    """CREATE UNIQUE INDEX IF NOT EXISTS uq_kolonne_mitglied_haupt ON kolonne_mitglied (user_id) WHERE ist_haupt;""",
    # AUF-023: additive column on the existing auftraege table
    """ALTER TABLE auftraege ADD COLUMN IF NOT EXISTS kolonne_id UUID;""",
    """CREATE INDEX IF NOT EXISTS ix_auftraege_kolonne_id ON auftraege (kolonne_id);""",
    # Postgres has no ADD CONSTRAINT IF NOT EXISTS — DO block keeps it idempotent
    """DO $$
BEGIN
	IF NOT EXISTS (
		SELECT 1 FROM pg_constraint WHERE conname = 'auftraege_kolonne_id_fkey'
	) THEN
		ALTER TABLE auftraege
			ADD CONSTRAINT auftraege_kolonne_id_fkey
			FOREIGN KEY (kolonne_id) REFERENCES kolonnen (id) ON DELETE SET NULL;
	END IF;
END $$;""",
]


def upgrade():
    for stmt in _STATEMENTS:
        op.execute(stmt)


def downgrade():
    op.execute("ALTER TABLE auftraege DROP CONSTRAINT IF EXISTS auftraege_kolonne_id_fkey")
    op.execute("DROP INDEX IF EXISTS ix_auftraege_kolonne_id")
    op.execute("ALTER TABLE auftraege DROP COLUMN IF EXISTS kolonne_id")
    op.execute("DROP TABLE IF EXISTS kolonne_mitglied CASCADE")
