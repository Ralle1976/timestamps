"""MS 4: temporale Saetze, Vier-Augen-Freigaben

Revision ID: b9a4f2c8d1e7
Revises: e1f2a3b4c5d6
Create Date: 2026-12-08

Fuenf neue Tabellen mit zeitlich versionierten Saetzen
(gueltig_von/gueltig_bis/erstellt_von/grund):

  - qualifikationen            Katalog Qualifikationen/Tarifgruppen
  - qualifikation_saetze       Lohn-/Kostensatz je Tarifgruppe
  - mitarbeiter_stundensaetze  Lohn-/Kostensatz je Mitarbeiter
  - verrechnungssaetze         Leistungs-Verrechnungssatz (optional je Auftrag)
  - zuschlagssaetze            Zuschlaege (ueberstunden/nacht/sonntag/
                               feiertag/zulage), Prozent oder Fixbetrag

dazu vier_augen_freigaben: das technische Vier-Augen-Prinzip fuer kritische
Aktionen - die Datenbank erzwingt freigegeben_von != angefordert_von.

Ueberlappende Gueltigkeitszeitraeume verhindert der Trigger
zeitfenster_ueberschneidung_verhindern (Fehlercode 23P01) auf den vier
Satztabellen. Umlaut-Fehler der Produktion (kolonnenfuehrer_id) sind der
Grund, warum alle Spalten- und Statuswerte hier ASCII sind.

Idempotent: IF NOT EXISTS / DROP IF EXISTS. plpgsql laeuft per
exec_driver_sql (':='-Zuweisungen wuerden text()-Binding brechen).
"""
from typing import List, Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b9a4f2c8d1e7"
down_revision: Union[str, None] = "a1b2c3d4e5f6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


_DDL: List[str] = [
    # ---------------------------------------------------------------- Katalog
    """
    CREATE TABLE IF NOT EXISTS qualifikationen (
        id UUID DEFAULT uuid_generate_v4() NOT NULL,
        tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
        name TEXT NOT NULL,
        beschreibung TEXT,
        is_active BOOLEAN DEFAULT true NOT NULL,
        created_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,
        updated_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,
        CONSTRAINT qualifikationen_pkey PRIMARY KEY (id),
        CONSTRAINT unique_qualifikation_name_je_tenant UNIQUE (tenant_id, name)
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_qualifikationen_tenant_id ON qualifikationen (tenant_id)",
    # ------------------------------------------- Tarifgruppen-Saetze (temporal)
    """
    CREATE TABLE IF NOT EXISTS qualifikation_saetze (
        id UUID DEFAULT uuid_generate_v4() NOT NULL,
        tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
        qualifikation_id UUID NOT NULL REFERENCES qualifikationen(id) ON DELETE CASCADE,
        lohnsatz_eur NUMERIC(8, 2),
        kostensatz_eur NUMERIC(8, 2),
        gueltig_von DATE NOT NULL,
        gueltig_bis DATE,
        erstellt_von UUID REFERENCES mitarbeiter(id) ON DELETE SET NULL,
        grund TEXT NOT NULL,
        created_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,
        CONSTRAINT qualifikation_saetze_pkey PRIMARY KEY (id),
        CONSTRAINT check_qualifikation_satz_zeitraum
            CHECK (gueltig_bis IS NULL OR gueltig_bis >= gueltig_von),
        CONSTRAINT check_qualifikation_satz_wert
            CHECK (lohnsatz_eur IS NOT NULL OR kostensatz_eur IS NOT NULL),
        CONSTRAINT check_qualifikation_satz_grund
            CHECK (char_length(btrim(grund)) > 0)
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_qualifikation_saetze_tenant_id ON qualifikation_saetze (tenant_id)",
    "CREATE INDEX IF NOT EXISTS ix_qualifikation_saetze_qualifikation_id ON qualifikation_saetze (qualifikation_id)",
    # --------------------------------------- Mitarbeiter-Stundensaetze (temporal)
    """
    CREATE TABLE IF NOT EXISTS mitarbeiter_stundensaetze (
        id UUID DEFAULT uuid_generate_v4() NOT NULL,
        tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
        mitarbeiter_id UUID NOT NULL REFERENCES mitarbeiter(id) ON DELETE CASCADE,
        lohnsatz_eur NUMERIC(8, 2),
        kostensatz_eur NUMERIC(8, 2),
        gueltig_von DATE NOT NULL,
        gueltig_bis DATE,
        erstellt_von UUID REFERENCES mitarbeiter(id) ON DELETE SET NULL,
        grund TEXT NOT NULL,
        created_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,
        CONSTRAINT mitarbeiter_stundensaetze_pkey PRIMARY KEY (id),
        CONSTRAINT check_mitarbeiter_stundensatz_zeitraum
            CHECK (gueltig_bis IS NULL OR gueltig_bis >= gueltig_von),
        CONSTRAINT check_mitarbeiter_stundensatz_wert
            CHECK (lohnsatz_eur IS NOT NULL OR kostensatz_eur IS NOT NULL),
        CONSTRAINT check_mitarbeiter_stundensatz_grund
            CHECK (char_length(btrim(grund)) > 0)
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_mitarbeiter_stundensaetze_tenant_id ON mitarbeiter_stundensaetze (tenant_id)",
    "CREATE INDEX IF NOT EXISTS ix_mitarbeiter_stundensaetze_mitarbeiter_id ON mitarbeiter_stundensaetze (mitarbeiter_id)",
    # --------------------------------------------- Verrechnungssaetze (temporal)
    """
    CREATE TABLE IF NOT EXISTS verrechnungssaetze (
        id UUID DEFAULT uuid_generate_v4() NOT NULL,
        tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
        auftrag_id UUID REFERENCES auftraege(id) ON DELETE SET NULL,
        leistung TEXT NOT NULL,
        satz_eur NUMERIC(10, 2) NOT NULL,
        gueltig_von DATE NOT NULL,
        gueltig_bis DATE,
        erstellt_von UUID REFERENCES mitarbeiter(id) ON DELETE SET NULL,
        grund TEXT NOT NULL,
        created_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,
        CONSTRAINT verrechnungssaetze_pkey PRIMARY KEY (id),
        CONSTRAINT check_verrechnungssatz_zeitraum
            CHECK (gueltig_bis IS NULL OR gueltig_bis >= gueltig_von),
        CONSTRAINT check_verrechnungssatz_grund
            CHECK (char_length(btrim(grund)) > 0)
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_verrechnungssaetze_tenant_id ON verrechnungssaetze (tenant_id)",
    "CREATE INDEX IF NOT EXISTS ix_verrechnungssaetze_auftrag_id ON verrechnungssaetze (auftrag_id)",
    # ------------------------------------------------- Zuschlagssaetze (temporal)
    """
    CREATE TABLE IF NOT EXISTS zuschlagssaetze (
        id UUID DEFAULT uuid_generate_v4() NOT NULL,
        tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
        typ TEXT NOT NULL,
        qualifikation_id UUID REFERENCES qualifikationen(id) ON DELETE SET NULL,
        prozent NUMERIC(5, 2),
        fix_eur NUMERIC(8, 2),
        gueltig_von DATE NOT NULL,
        gueltig_bis DATE,
        erstellt_von UUID REFERENCES mitarbeiter(id) ON DELETE SET NULL,
        grund TEXT NOT NULL,
        created_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,
        CONSTRAINT zuschlagssaetze_pkey PRIMARY KEY (id),
        CONSTRAINT check_zuschlagssatz_typ
            CHECK (typ IN ('ueberstunden', 'nacht', 'sonntag', 'feiertag', 'zulage')),
        CONSTRAINT check_zuschlagssatz_wert
            CHECK (
                (prozent IS NOT NULL AND fix_eur IS NULL)
                OR (prozent IS NULL AND fix_eur IS NOT NULL)
            ),
        CONSTRAINT check_zuschlagssatz_zeitraum
            CHECK (gueltig_bis IS NULL OR gueltig_bis >= gueltig_von),
        CONSTRAINT check_zuschlagssatz_grund
            CHECK (char_length(btrim(grund)) > 0)
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_zuschlagssaetze_tenant_id ON zuschlagssaetze (tenant_id)",
    "CREATE INDEX IF NOT EXISTS ix_zuschlagssaetze_typ ON zuschlagssaetze (typ)",
    # ---------------------------------------------------- Vier-Augen-Freigaben
    """
    CREATE TABLE IF NOT EXISTS vier_augen_freigaben (
        id UUID DEFAULT uuid_generate_v4() NOT NULL,
        tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
        aktion TEXT NOT NULL,
        ziel_referenz JSONB NOT NULL,
        payload JSONB,
        grund TEXT NOT NULL,
        angefordert_von UUID REFERENCES mitarbeiter(id) ON DELETE SET NULL,
        freigegeben_von UUID REFERENCES mitarbeiter(id) ON DELETE SET NULL,
        status TEXT DEFAULT 'offen' NOT NULL,
        ablehnungsgrund TEXT,
        ausfuehrung_ergbnis TEXT,
        angefordert_am TIMESTAMPTZ DEFAULT NOW() NOT NULL,
        entschieden_am TIMESTAMPTZ,
        ablauf_am TIMESTAMPTZ NOT NULL,
        CONSTRAINT vier_augen_freigaben_pkey PRIMARY KEY (id),
        CONSTRAINT check_vier_augen_aktion
            CHECK (aktion IN ('sammel_storno', 'export_wiedereroeffnung',
                              'satz_aenderung', 'dsgvo_anonymisierung')),
        CONSTRAINT check_vier_augen_status
            CHECK (status IN ('offen', 'freigegeben', 'abgelehnt', 'abgelaufen')),
        CONSTRAINT check_vier_augen_grund
            CHECK (char_length(btrim(grund)) > 0),
        CONSTRAINT check_vier_augen_fremd
            CHECK (freigegeben_von IS NULL OR freigegeben_von != angefordert_von),
        CONSTRAINT check_vier_augen_status_freigabe
            CHECK (
                (status = 'freigegeben'
                 AND freigegeben_von IS NOT NULL
                 AND freigegeben_von != angefordert_von)
                OR (status IN ('offen', 'abgelehnt', 'abgelaufen')
                 AND freigegeben_von IS NULL)
            )
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_vier_augen_freigaben_tenant_id ON vier_augen_freigaben (tenant_id)",
    "CREATE INDEX IF NOT EXISTS ix_vier_augen_tenant_status ON vier_augen_freigaben (tenant_id, status)",
    # Mitarbeiter haengt an seiner Tarifgruppe (Nachkalkulation: Satz-Quelle)
    "ALTER TABLE mitarbeiter ADD COLUMN IF NOT EXISTS qualifikation_id UUID "
    "REFERENCES qualifikationen(id) ON DELETE SET NULL",
    "CREATE INDEX IF NOT EXISTS ix_mitarbeiter_qualifikation_id ON mitarbeiter (qualifikation_id)",
]


_TRIGGER_FUNKTION = """
CREATE OR REPLACE FUNCTION zeitfenster_ueberschneidung_verhindern()
RETURNS trigger AS $trigger$
DECLARE
    schluessel jsonb;
    fenster daterange;
    kollision int;
    i int;
BEGIN
    IF NEW.gueltig_von IS NULL THEN
        RETURN NEW;
    END IF;
    schluessel := '{}'::jsonb;
    FOR i IN 0 .. array_length(TG_ARGV, 1) - 1 LOOP
        schluessel := schluessel || jsonb_build_object(
            TG_ARGV[i], to_jsonb(NEW) -> TG_ARGV[i]);
    END LOOP;
    fenster := daterange(NEW.gueltig_von,
                         coalesce(NEW.gueltig_bis, 'infinity'::date), '[]');
    EXECUTE format(
        'SELECT count(*) FROM %I z '
        'WHERE z.id <> $3 '
        'AND to_jsonb(z.*) @> $2 '
        'AND daterange(z.gueltig_von, coalesce(z.gueltig_bis, ''infinity''::date), ''[]'') && $1',
        TG_TABLE_NAME
    ) INTO kollision USING fenster, schluessel, NEW.id;
    IF kollision > 0 THEN
        RAISE EXCEPTION 'Gueltigkeitszeitraeume ueberschneiden sich fuer %', schluessel
            USING ERRCODE = '23P01';
    END IF;
    RETURN NEW;
END;
$trigger$ LANGUAGE plpgsql;
"""

_TRIGGER_TABELLEN = {
    "qualifikation_saetze": "tenant_id, qualifikation_id",
    "mitarbeiter_stundensaetze": "tenant_id, mitarbeiter_id",
    "verrechnungssaetze": "tenant_id, leistung, auftrag_id",
    "zuschlagssaetze": "tenant_id, typ, qualifikation_id",
}


def _trigger_ansielerung(tabelle: str, spalten: str) -> List[str]:
    return [
        f"DROP TRIGGER IF EXISTS {tabelle}_zeitfenster_guard ON {tabelle}",
        (
            f"CREATE TRIGGER {tabelle}_zeitfenster_guard "
            f"BEFORE INSERT OR UPDATE ON {tabelle} "
            f"FOR EACH ROW EXECUTE FUNCTION "
            f"zeitfenster_ueberschneidung_verhindern('{spalten.replace(', ', "','")}')"
        ),
    ]


_UPGRADE_STATEMENTS: List[str] = _DDL[:]


def upgrade() -> None:
    bind = op.get_bind()
    for statement in _UPGRADE_STATEMENTS:
        bind.exec_driver_sql(statement)
    # plpgsql per exec_driver_sql - text() wuerde ':=' als Bind-Param lesen
    bind.exec_driver_sql(_TRIGGER_FUNKTION)
    for tabelle, spalten in _TRIGGER_TABELLEN.items():
        for statement in _trigger_ansielerung(tabelle, spalten):
            bind.exec_driver_sql(statement)


def downgrade() -> None:
    bind = op.get_bind()
    for tabelle in _TRIGGER_TABELLEN:
        bind.exec_driver_sql(
            f"DROP TRIGGER IF EXISTS {tabelle}_zeitfenster_guard ON {tabelle}"
        )
    bind.exec_driver_sql("DROP FUNCTION IF EXISTS zeitfenster_ueberschneidung_verhindern()")
    for tabelle in (
        "vier_augen_freigaben",
        "zuschlagssaetze",
        "verrechnungssaetze",
        "mitarbeiter_stundensaetze",
        "qualifikation_saetze",
        "qualifikationen",
    ):
        bind.exec_driver_sql(f"DROP TABLE IF EXISTS {tabelle} CASCADE")
    bind.exec_driver_sql("DROP INDEX IF EXISTS ix_mitarbeiter_qualifikation_id")
    bind.exec_driver_sql(
        "ALTER TABLE mitarbeiter DROP COLUMN IF EXISTS qualifikation_id"
    )
