"""seed_demo.py --branche (MS 13): only catalog ids are accepted, the preset
is applied to the new demo settings row through the router's function, and
without the option nothing changes. No database: the session is faked."""
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))

import seed_demo  # noqa: E402

from app.models.tenant import TenantSettings  # noqa: E402
from app.services.branchen_presets import (  # noqa: E402
    PRESET_IDS,
    STANDARD_PRESET,
    einstellungen_view,
)


class _Session:
    """Records what the seeder adds; every query finds no existing tenant."""

    def __init__(self):
        self.added = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return None

    def add(self, obj):
        self.added.append(obj)

    def add_all(self, objects):
        self.added.extend(objects)

    async def execute(self, *args, **kwargs):
        return SimpleNamespace(scalar_one_or_none=lambda: None)

    async def flush(self):
        return None

    async def commit(self):
        return None


def _settings_row(session):
    return next(obj for obj in session.added if isinstance(obj, TenantSettings))


@pytest.mark.parametrize("argv, expected", [
    (["seed_demo.py"], {"reset": False, "branche": None}),
    (["seed_demo.py", "--reset"], {"reset": True, "branche": None}),
    (["seed_demo.py", "--branche", "gastro_pflege"], {"reset": False, "branche": "gastro_pflege"}),
    (["seed_demo.py", "--reset", "--branche", "buero_agentur"], {"reset": True, "branche": "buero_agentur"}),
])
def test_main_gibt_branche_weiter(monkeypatch, argv, expected):
    calls = {}

    async def _seed_demo(**kwargs):
        calls.update(kwargs)

    monkeypatch.setattr(seed_demo, "seed_demo", _seed_demo)
    monkeypatch.setattr(sys, "argv", argv)

    seed_demo.main()

    assert calls == expected


@pytest.mark.parametrize("branche", PRESET_IDS)
async def test_gueltige_branche_wird_gesetzt(monkeypatch, branche):
    monkeypatch.setattr(seed_demo, "seed_schichtplan_demo", AsyncMock())
    sitzung = _Session()

    await seed_demo._seed_demo_session(lambda: sitzung, pw_hash="x", branche=branche)

    row = _settings_row(sitzung)
    assert row.branche_preset == branche
    assert row.preset_gewaehlt_am is not None and row.preset_gewaehlt_am.tzinfo is not None
    assert row.module_flags is None
    assert einstellungen_view(row).auswahl_offen is False


async def test_ohne_angabe_unveraendert(monkeypatch):
    monkeypatch.setattr(seed_demo, "seed_schichtplan_demo", AsyncMock())
    sitzung = _Session()

    await seed_demo._seed_demo_session(lambda: sitzung, pw_hash="x")

    row = _settings_row(sitzung)
    # the seeder leaves the preset to the column default ("bau_handwerk" on INSERT)
    assert row.branche_preset is None
    assert TenantSettings.__table__.c.branche_preset.default.arg == STANDARD_PRESET
    assert einstellungen_view(row).preset == STANDARD_PRESET
    assert row.preset_gewaehlt_am is None
    assert row.module_flags is None
    assert einstellungen_view(row).auswahl_offen is True


def test_ungueltige_branche_wird_vor_dem_seeding_abgelehnt(monkeypatch):
    called = AsyncMock()
    monkeypatch.setattr(seed_demo, "seed_demo", called)
    monkeypatch.setattr(sys, "argv", ["seed_demo.py", "--branche", "raumschiff"])

    with pytest.raises(SystemExit) as exc:
        seed_demo.main()

    assert exc.value.code == 2
    called.assert_not_awaited()


def test_gueltige_ids_sind_die_fuenz_presets():
    assert PRESET_IDS == (
        "bau_handwerk", "buero_agentur", "einzelbetrieb", "industrie_schicht", "gastro_pflege",
    )
