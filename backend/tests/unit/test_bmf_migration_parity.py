"""The BMF registry migration and the ORM models must describe the same tables.

The registry only ever reaches the database through Alembic; a column or rule
that exists on one side only would stay unnoticed until a report or an import
hits it in production.
"""
import importlib.util
import re
from pathlib import Path

import pytest
from sqlalchemy import CheckConstraint, UniqueConstraint

from app.models.bmf import BmfAktualitaetBestaetigung, BmfPauschalenVersion

MIGRATION = (
    Path(__file__).resolve().parents[2]
    / "migrations"
    / "versions"
    / "d9e0f1a2b3c4_wave10b_bmf_pauschalen_registry.py"
)
TABELLEN = [
    (BmfPauschalenVersion, "bmf_pauschalen_version"),
    (BmfAktualitaetBestaetigung, "bmf_aktualitaet_bestaetigung"),
]


@pytest.fixture(scope="module")
def ddl():
    spec = importlib.util.spec_from_file_location("wave10b_bmf_migration", MIGRATION)
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return "\n".join(modul._UPGRADE_STATEMENTS)


def _create_table(ddl: str, tabelle: str) -> str:
    match = re.search(rf"CREATE TABLE IF NOT EXISTS {tabelle} \((.*?)\n\s*\);", ddl, re.S)
    assert match, f"{tabelle} wird nicht angelegt"
    return match.group(1)


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


@pytest.mark.parametrize("modell,tabelle", TABELLEN)
def test_spalten_und_defaults(modell, tabelle, ddl):
    body = _create_table(ddl, tabelle)
    zeilen = [zeile.strip() for zeile in body.splitlines() if zeile.strip() and not zeile.strip().startswith("CONSTRAINT")]
    ddl_spalten = {zeile.split()[0]: zeile for zeile in zeilen}

    assert set(ddl_spalten) == set(modell.__table__.columns.keys())
    for name, spalte in modell.__table__.columns.items():
        zeile = ddl_spalten[name]
        if spalte.primary_key:
            assert "PRIMARY KEY" in zeile
        else:
            assert ("NOT NULL" in zeile) == (not spalte.nullable), name
        if spalte.server_default is not None:
            assert str(spalte.server_default.arg) in zeile, name


@pytest.mark.parametrize("modell,tabelle", TABELLEN)
def test_fremdschluessel_gleiche_loeschregel(modell, tabelle, ddl):
    body = _create_table(ddl, tabelle)
    for fremd in modell.__table__.foreign_keys:
        muster = rf"{fremd.parent.name} UUID (?:NOT NULL )?REFERENCES {fremd.column.table.name}\({fremd.column.name}\)(?: ON DELETE (\w+ \w+|\w+))?"
        fund = re.search(muster, body)
        assert fund, f"{tabelle}.{fremd.parent.name} fehlt in der Migration"
        assert (fund.group(1) or "").replace("ON DELETE ", "") == (fremd.ondelete or "")


@pytest.mark.parametrize("modell,tabelle", TABELLEN)
def test_constraints_gleicher_inhalt(modell, tabelle, ddl):
    body = _create_table(ddl, tabelle)
    checks = {
        name: _norm(ausdruck)
        for name, ausdruck in re.findall(r"CONSTRAINT (\w+) CHECK \((.*)\)(?:,|$)", body)
    }
    uniques = {
        name: tuple(spalte.strip() for spalte in spalten.split(","))
        for name, spalten in re.findall(r"CONSTRAINT (\w+) UNIQUE \(([^)]*)\)", body)
    }
    orm = modell.__table__.constraints

    assert checks == {
        c.name: _norm(str(c.sqltext)) for c in orm if isinstance(c, CheckConstraint)
    }
    assert uniques == {
        c.name: tuple(spalte.name for spalte in c.columns) for c in orm if isinstance(c, UniqueConstraint)
    }


def test_index(ddl):
    index = BmfPauschalenVersion.__table__.indexes
    assert {i.name for i in index} == set(re.findall(r"CREATE INDEX IF NOT EXISTS (\w+)", ddl))
    for i in index:
        spalten = re.search(rf"CREATE INDEX IF NOT EXISTS {i.name} ON \w+ \(([^)]*)\)", ddl).group(1)
        assert [s.strip() for s in spalten.split(",")] == [s.name for s in i.columns]
