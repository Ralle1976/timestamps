"""The Fahrzeug migration and the ORM models must describe the same columns and rules.

a8b9c0d1e2f3 changes two existing tables instead of creating them, so the
parity is checked statement by statement. MS10 creates einsaetze from whatever
the model looks like at run time: on a fresh replay the new constraint exists
before this migration adds it, which is why every ADD CONSTRAINT needs a
preceding DROP CONSTRAINT IF EXISTS.
"""
import importlib.util
import re
from pathlib import Path

import pytest
from sqlalchemy import CheckConstraint

from app.models.einsatz import Einsatz
from app.models.ressource import Ressource

MIGRATION = (
    Path(__file__).resolve().parents[2]
    / "migrations"
    / "versions"
    / "a8b9c0d1e2f3_ressourcen_fahrzeug_einsatz_haupt_ressource.py"
)
TABELLEN = [(Einsatz, "einsaetze"), (Ressource, "ressourcen")]


@pytest.fixture(scope="module")
def migration():
    spec = importlib.util.spec_from_file_location("fahrzeug_haupt_ressource_migration", MIGRATION)
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _checks(statements, tabelle: str) -> dict:
    funde = {}
    for statement in statements:
        fund = re.fullmatch(rf"\s*ALTER TABLE {tabelle} ADD CONSTRAINT (\w+)\s*CHECK \((.*)\)\s*", statement, re.S)
        if fund:
            funde[fund.group(1)] = _norm(fund.group(2))
    return funde


@pytest.mark.parametrize("modell,tabelle", TABELLEN)
def test_check_constraints_gleicher_inhalt(modell, tabelle, migration):
    im_modell = {c.name: _norm(str(c.sqltext)) for c in modell.__table__.constraints if isinstance(c, CheckConstraint)}
    in_der_migration = _checks(migration._UPGRADE_STATEMENTS, tabelle)

    assert in_der_migration, f"{tabelle}: die Migration aendert keinen Check-Constraint"
    for name, ausdruck in in_der_migration.items():
        assert ausdruck == im_modell[name]


def test_add_constraint_nach_drop(migration):
    entfernt = set()
    for statement in migration._UPGRADE_STATEMENTS:
        drop = re.match(r"\s*ALTER TABLE (\w+) DROP CONSTRAINT IF EXISTS (\w+)", statement)
        add = re.match(r"\s*ALTER TABLE (\w+) ADD CONSTRAINT (\w+)", statement)
        if drop:
            entfernt.add((drop.group(1), drop.group(2)))
        if add:
            assert (add.group(1), add.group(2)) in entfernt, (
                f"{add.group(1)}.{add.group(2)} wird ohne DROP CONSTRAINT IF EXISTS angelegt"
            )


def test_spalten_wie_im_modell(migration):
    ddl = _norm("\n".join(migration._UPGRADE_STATEMENTS))

    kategorie = Ressource.__table__.columns.kategorie
    assert kategorie.nullable
    assert f"ALTER TABLE ressourcen ADD COLUMN IF NOT EXISTS kategorie VARCHAR({kategorie.type.length}) NULL" in ddl

    ressource_id = Einsatz.__table__.columns.ressource_id
    fremd = next(iter(ressource_id.foreign_keys))
    assert ressource_id.nullable
    assert (
        "ALTER TABLE einsaetze ADD COLUMN IF NOT EXISTS ressource_id UUID NULL "
        f"REFERENCES {fremd.column.table.name}({fremd.column.name}) ON DELETE {fremd.ondelete}"
    ) in ddl

    assert Einsatz.__table__.columns.mitarbeiter_id.nullable
    assert "ALTER TABLE einsaetze ALTER COLUMN mitarbeiter_id DROP NOT NULL" in ddl


def test_downgrade_loescht_vor_dem_zeilenwert(migration):
    """Ressourcen-gefuehrte Einsaetze haben keinen Mitarbeiter: sie muessen weg sein, bevor mitarbeiter_id wieder pflichtig wird."""
    downgrade = [_norm(statement) for statement in migration._DOWNGRADE_STATEMENTS]

    assert downgrade.index("DELETE FROM einsaetze WHERE mitarbeiter_id IS NULL") < downgrade.index(
        "ALTER TABLE einsaetze ALTER COLUMN mitarbeiter_id SET NOT NULL"
    )
    assert downgrade.index("DELETE FROM ressourcen WHERE typ = 'fahrzeug'") < downgrade.index(
        _norm("ALTER TABLE ressourcen ADD CONSTRAINT check_ressource_typ CHECK (typ IN ('mitarbeiter', 'maschine', 'extern'))")
    )
    assert "ALTER TABLE einsaetze DROP COLUMN IF EXISTS ressource_id" in downgrade
    assert "ALTER TABLE ressourcen DROP COLUMN IF EXISTS kategorie" in downgrade
