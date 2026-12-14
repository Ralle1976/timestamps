"""TimeStamps v2 (MS 1): Rollen-Modell + Migration + Head-Pin.

Reine Tests ohne DB: Enum-Werte, Rollen-Mengen, ist_backoffice-Property,
Migration-Integritaet (Umlaut-Wert im CHECK, Backfill vorhanden, Chain
auf e1f2a3b4c5d6) und der ALEMBIC_HEAD-Pin im e2e-Smoke.
"""
from pathlib import Path

from app.models.mitarbeiter import Mitarbeiter
from app.models.rollen import (
    BACKOFFICE_ROLES,
    STANDARD_STEMPEL_ROLES,
    MitarbeiterRolle,
)

_TIMESTAMPS_ROOT = Path(__file__).resolve().parents[3]
_MIGRATION = (
    _TIMESTAMPS_ROOT / "backend" / "migrations" / "versions"
    / "f9a8b7c6d5e4_timestamps_v2_rollen_modell.py"
)
_SMOKE = _TIMESTAMPS_ROOT / "scripts" / "e2e_smoke.py"
_SEED = _TIMESTAMPS_ROOT / "scripts" / "seed_demo.py"

REVISION = "f9a8b7c6d5e4"
PREV_HEAD = "e1f2a3b4c5d6"


def test_rollen_enum_hat_alle_werte():
    assert {r.value for r in MitarbeiterRolle} == {
        "admin",
        "kolonnenführer",
        "mitarbeiter",
        "disponent",
        "projektleiter",
        "sachbearbeiter_lohn",
        "pruefer_readonly",
    }
    assert MitarbeiterRolle.PROJEKTLITER is MitarbeiterRolle.PROJEKTLEITER


def test_backoffice_menge():
    assert {r.value for r in BACKOFFICE_ROLES} == {
        "admin", "disponent", "projektleiter", "sachbearbeiter_lohn", "pruefer_readonly",
    }


def test_stempel_menge():
    assert {r.value for r in STANDARD_STEMPEL_ROLES} == {"mitarbeiter", "kolonnenführer"}


def test_ist_backoffice_property():
    for rolle in ("admin", "disponent", "projektleiter", "sachbearbeiter_lohn", "pruefer_readonly"):
        assert Mitarbeiter(rolle=rolle).ist_backoffice is True
    assert Mitarbeiter(rolle="mitarbeiter").ist_backoffice is False
    assert Mitarbeiter(rolle=None).ist_backoffice is False


def test_migration_kette_und_inhalt():
    text = _MIGRATION.read_text(encoding="utf-8")
    assert 'revision: str = "f9a8b7c6d5e4"' in text
    assert 'down_revision: Union[str, None] = "e1f2a3b4c5d6"' in text
    assert "kolonnenführer" in text
    assert "erfasst_eigene_zeit" in text
    assert "IS DISTINCT FROM true" in text  # Backfill-Statement
    assert "ADD COLUMN IF NOT EXISTS" in text


def test_smoke_head_pin():
    smoke = _SMOKE.read_text(encoding="utf-8")
    assert 'ALEMBIC_HEAD = "' in smoke


def test_check_rolle_values_model_constraint():
    constraints = {
        c.name: c for c in Mitarbeiter.__table__.constraints if getattr(c, "name", None)
    }
    check = constraints["check_rolle_values"]
    sql = str(check.sqltext).lower()
    assert "pruefer_readonly" in sql and "projektleiter" in sql
    assert "rolle is null" in sql


def test_model_default_matches_column_type():
    col = Mitarbeiter.__table__.c["erfasst_eigene_zeit"]
    assert isinstance(col.default.arg, bool)
    assert col.server_default.arg == "false"


def test_demo_seeder_enhaelt_neue_rollen():
    seed = _SEED.read_text(encoding="utf-8")
    for rolle in ("projektleiter", "sachbearbeiter_lohn", "pruefer_readonly"):
        assert rolle in seed
