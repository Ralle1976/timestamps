"""MS3: Korrektur-Workflow, Klon-Provenienz und GoBD-Audit-Viewer

Revision ID: a1b2c3d4e5f6
Revises: e1f2a3b4c5d6
Create Date: 2026-12-08

Drei additive Bausteine:

1. zeiteintrag.herkunft + geklont_von_zeiteintrag_id + erstellt_von_user_id +
   korrektur_von_id + herkunft_grund. Damit ist jeder Eintrag, der nicht am
   Terminal entstanden ist, als Klon/Korrektur erkennbar (GoBD: Nachvollziehbarkeit
   der Entstehung). Bestandszeilen bekommen herkunft='stempel'.

2. Tabelle korrektur_antrag: Der Original-Stempel bleibt unveraenderlich, der
   Mitarbeiter beantragt die Aenderung, der Sachbearbeiter entscheidet.

3. Index auf korrektur_von_id (Objekt-Historie/Verweis-Suche).

4. Trigger-Fix `enforce_server_timestamp_and_round`: Der Trigger setzte
   bisher bei JEDEM UPDATE `timestamp = NOW()` — damit verschob schon ein
   Storno (nur Flags) oder eine Notiz-Aenderung den Original-Stempel.
   Fuer GoBD ist der gestempelte Zeitpunkt unveraenderlich:
     - UPDATE behaelt OLD.timestamp/OLD.timestamp_gerundet
     - INSERT setzt weiter NOW(), AUSSER die Transaktion hat
       `app.erlaube_historischen_stempel = 'on'` gesetzt (SET LOCAL).
       Nur der Server (Korrektur-Freigabe, Klonen) setzt dieses Flag; es
       ist kein HTTP-Feld und fuer Clients nicht erreichbar.

DDL wird aus den ORM-Modellen gerendert (Pattern wie d6e5f4a3b2c1), damit
Modell und Migration nicht auseinanderlaufen. ADD COLUMN IF NOT EXISTS haelt
das Upgrade idempotent gegen per-Hand-gebootstrappete Datenbanken.
"""
from typing import Sequence, Union

from alembic import op
from sqlalchemy import text

from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateColumn, CreateTable

from app.models.korrektur_antrag import KorrekturAntrag
from app.models.zeiteintrag import Zeiteintrag

# revision identifiers, used by Alembic.
revision: str = "a1b2c3d4e5f6"
down_revision: Union[str, None] = "f9a8b7c6d5e4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Neue Zeiteintrag-Spalten laut ORM (Reihenfolge = Definition im Modell)
_NEUE_SPALTEN = (
    "herkunft",
    "geklont_von_zeiteintrag_id",
    "erstellt_von_user_id",
    "korrektur_von_id",
    "herkunft_grund",
)

_NEUE_FKS = (
    "geklont_von_zeiteintrag_id",
    "erstellt_von_user_id",
    "korrektur_von_id",
)

_FK_PREFIX = "fk_zeiteintrag_ms3_"
_CHECK_HERKUNFT = "check_herkunft_values"


def _add_column_sql(spalte: str) -> str:
    """ALTER TABLE ... ADD COLUMN IF NOT EXISTS aus der ORM-Spalte rendern."""
    col = Zeiteintrag.__table__.c[spalte]
    ddl = str(CreateColumn(col).compile(dialect=postgresql.dialect()))
    return f"ALTER TABLE zeiteintrag ADD COLUMN IF NOT EXISTS {ddl};"


def _drop_default_sql(spalte: str) -> str:
    """NOT NULL braucht den Default nur fuer Bestandszeilen, nicht dauerhaft."""
    return f"ALTER TABLE zeiteintrag ALTER COLUMN {spalte} DROP DEFAULT;"


def _foreign_key_sql(spalte: str) -> str:
    """ADD CONSTRAINT ... FOREIGN KEY mit pg_constraint-Idempotenz."""
    fk = next(iter(Zeiteintrag.__table__.c[spalte].foreign_keys))
    name = f"{_FK_PREFIX}{spalte}"
    ziel = f"{fk.column.table.name}({fk.column.name})"
    aktion = fk.ondelete or "NO ACTION"
    return f"""
    DO $$
    BEGIN
        IF NOT EXISTS (
            SELECT 1 FROM pg_constraint WHERE conname = '{name}'
        ) THEN
            ALTER TABLE zeiteintrag ADD CONSTRAINT {name}
                FOREIGN KEY ({spalte}) REFERENCES {ziel}
                ON DELETE {aktion};
        END IF;
    END $$;
    """


def _check_herkunft_sql() -> str:
    return f"""
    DO $$
    BEGIN
        IF NOT EXISTS (
            SELECT 1 FROM pg_constraint WHERE conname = '{_CHECK_HERKUNFT}'
        ) THEN
            ALTER TABLE zeiteintrag ADD CONSTRAINT {_CHECK_HERKUNFT}
                CHECK (herkunft IN ('stempel', 'manuell', 'geklont', 'korrektur'));
        END IF;
    END $$;
    """


_SQL_TRIGGER_FIX = """
CREATE OR REPLACE FUNCTION enforce_server_timestamp_and_round()
RETURNS TRIGGER AS $$
BEGIN
    -- GoBD: Ein UPDATE (Storno, Notiz, Verknuepfung) darf den gestempelten
    -- Zeitpunkt nicht verschieben. Vorher setzte dieser Trigger auch bei
    -- UPDATE NEW.timestamp := NOW() und zerstoerte damit das Original.
    IF TG_OP = 'UPDATE' THEN
        NEW.timestamp := OLD.timestamp;
        NEW.timestamp_gerundet := OLD.timestamp_gerundet;
        RETURN NEW;
    END IF;

    -- INSERT: Standard ist der Server-Zeitpunkt (Client-Manipulation aus).
    -- Nur ein transaktionslokales Flag des Servers erlaubt einen bewusst
    -- gesetzten historischen Stempel (Korrektur-Freigabe / Klonen).
    IF current_setting('app.erlaube_historischen_stempel', true) = 'on' THEN
        NEW.timestamp_gerundet := calculate_rounded_timestamp(
            NEW.timestamp, NEW.tenant_id
        );
    ELSE
        NEW.timestamp := NOW();
        NEW.timestamp_gerundet := calculate_rounded_timestamp(
            NEW.timestamp, NEW.tenant_id
        );
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
"""

_ALTER_STATEMENTS = (
    *(_add_column_sql(spalte) for spalte in _NEUE_SPALTEN),
    _drop_default_sql("herkunft"),
    *(_foreign_key_sql(spalte) for spalte in _NEUE_FKS),
    _check_herkunft_sql(),
    "CREATE INDEX IF NOT EXISTS idx_zeiteintrag_korrektur_von "
    "ON zeiteintrag (korrektur_von_id);",
    _SQL_TRIGGER_FIX,
)

_CREATE_KORREKTUR_TABLE_SQL = str(
    CreateTable(KorrekturAntrag.__table__).compile(dialect=postgresql.dialect())
)


def _table_exists(name: str) -> bool:
    return (
        op.get_bind()
        .execute(text("SELECT to_regclass(:name)"), {"name": f"public.{name}"})
        .scalar()
        is not None
    )


def upgrade() -> None:
    for statement in _ALTER_STATEMENTS:
        op.get_bind().exec_driver_sql(statement)
    if not _table_exists("korrektur_antrag"):
        op.get_bind().exec_driver_sql(_CREATE_KORREKTUR_TABLE_SQL)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS korrektur_antrag CASCADE;")
    op.execute("DROP INDEX IF EXISTS idx_zeiteintrag_korrektur_von;")
    op.execute(
        f"ALTER TABLE zeiteintrag DROP CONSTRAINT IF EXISTS {_CHECK_HERKUNFT};"
    )
    for spalte in _NEUE_FKS:
        op.execute(
            f"ALTER TABLE zeiteintrag DROP CONSTRAINT IF EXISTS {_FK_PREFIX}{spalte};"
        )
    for spalte in reversed(_NEUE_SPALTEN):
        op.execute(f"ALTER TABLE zeiteintrag DROP COLUMN IF EXISTS {spalte};")
