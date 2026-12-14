"""TimeStamps v2 (D-R1 / D-R3): Einheitliches Selbst-Stempeln im Workspace.

Loest die alte MS-11-Zwei-Konten-Sperre gezielt ab:
- Eine Person = ein Konto. Jede aktive schreibberechtigte Rolle (admin,
  projektleiter, sachbearbeiter_lohn, kolonnenfuehrer, mitarbeiter) darf
  ihre eigene Arbeitszeit stempeln, sobald erfasst_eigene_zeit=True ist.
- Ausschliesslich pruefer_readonly bleibt auf App- und DB-Ebene gesperrt
  (CHECK check_readonly_kein_stempel, Migration p1a2b3c4d5e6).
- ist_backoffice_rolle() steuert weiter Startroute (/cockpit) & Navigation,
  blockiert aber nicht mehr das Stempeln.
"""
from pathlib import Path

from app.models.mitarbeiter import Mitarbeiter
from app.models.rollen import (
    BACKOFFICE_ROLES,
    NICHT_STEMPEL_ROLLEN_SQL,
    STANDARD_STEMPEL_ROLES,
    darf_stempeln,
    ist_backoffice_rolle,
)

_TIMESTAMPS_ROOT = Path(__file__).resolve().parents[3]
_MIGRATION = (
    _TIMESTAMPS_ROOT / "backend" / "migrations" / "versions"
    / "p1a2b3c4d5e6_unified_self_stamping.py"
)
_SEED = _TIMESTAMPS_ROOT / "scripts" / "seed_demo.py"

BACKOFFICE = ("admin", "disponent", "projektleiter", "sachbearbeiter_lohn", "pruefer_readonly")
SCHREIB_BACKOFFICE = ("disponent", "projektleiter", "sachbearbeiter_lohn")
GESPERRTE_ROLLEN = ("admin", "pruefer_readonly")
FELD = ("mitarbeiter", "kolonnenführer")


def test_backoffice_menge_unveraendert():
    assert {r.value for r in BACKOFFICE_ROLES} == set(BACKOFFICE)
    assert {r.value for r in STANDARD_STEMPEL_ROLES} == set(FELD)
    assert "pruefer_readonly" in NICHT_STEMPEL_ROLLEN_SQL


def test_ist_backoffice_rolle():
    for rolle in BACKOFFICE:
        assert ist_backoffice_rolle(rolle) is True
    for rolle in FELD:
        assert ist_backoffice_rolle(rolle) is False
    assert ist_backoffice_rolle(None) is False


def test_darf_stempeln_einheitlich_fuer_alle_schreibrollen():
    """Projektleiter, Sachbearbeiter Lohn und Feldrollen duerfen mit Flag stempeln;
    admin und pruefer_readonly bleiben trotz Flag strikt gesperrt."""
    for rolle in (*SCHREIB_BACKOFFICE, *FELD):
        assert darf_stempeln(rolle, True) is True
        assert darf_stempeln(rolle, False) is False

    for rolle in GESPERRTE_ROLLEN:
        assert darf_stempeln(rolle, True) is False
        assert darf_stempeln(rolle, False) is False


def test_darf_stempeln_ohne_rolle():
    """Altkonten ohne Rolle behalten ihren Stempel-Zugang bei gesetztem Flag."""
    assert darf_stempeln(None, True) is True
    assert darf_stempeln(None, False) is False


def test_model_hat_readonly_check_constraint():
    constraints = {
        c.name: c for c in Mitarbeiter.__table__.constraints if getattr(c, "name", None)
    }
    assert "check_backoffice_kein_stempel" not in constraints
    check = constraints["check_admin_readonly_kein_stempel"]
    sql = str(check.sqltext).lower()
    assert "erfasst_eigene_zeit" in sql
    assert "pruefer_readonly" in sql
    assert "'admin'" in sql


def test_migration_p1_kette_und_reihenfolge():
    text = _MIGRATION.read_text(encoding="utf-8")
    assert 'revision: str = "p1a2b3c4d5e6"' in text
    assert 'down_revision: Union[str, None] = "o1a2b3c4d5e6"' in text
    drop_old = text.index("DROP CONSTRAINT IF EXISTS check_backoffice_kein_stempel")
    update_ro = text.index("WHERE rolle IN ('admin', 'pruefer_readonly')")
    add_new = text.index("ADD CONSTRAINT check_admin_readonly_kein_stempel")
    assert drop_old < update_ro < add_new


def test_demo_seed_admin_stempelt_und_pruefer_gesperrt():
    """Demo-Admin und Pruefer bleiben False (strikte Trennung)."""
    seed = _SEED.read_text(encoding="utf-8")
    admin_zeile = [z for z in seed.splitlines() if '"admin"' in z and "admin@demo" in z]
    pruefer_zeile = [z for z in seed.splitlines() if '"pruefer_readonly"' in z and "pruefer@demo" in z]
    assert admin_zeile, "Demo-Seed muss einen Admin anlegen"
    assert pruefer_zeile, "Demo-Seed muss einen Pruefer anlegen"
    assert admin_zeile[0].rstrip().endswith("False),")
    assert pruefer_zeile[0].rstrip().endswith("False),")
