"""Pure logic of the industry presets (MS 13): the catalog equals the contract
matrix, effective flag = override else preset, choosing a preset deletes the
overrides, and reading without a settings row yields the default preset."""
from datetime import datetime, timezone
from uuid import uuid4

import pytest

from app.models.tenant import TenantSettings
from app.services import branchen_presets as bp

# The contract matrix: preset id -> enabled module flags.
MATRIX = {
    "bau_handwerk": {
        "kolonnen", "maschinen", "gaeb", "schichtplan", "stempeluhr",
        "zertifikate", "auftragsbuchung",
    },
    "buero_agentur": {"stundenzettel", "auftragsbuchung"},
    "einzelbetrieb": {"stempeluhr", "stundenzettel", "zertifikate", "auftragsbuchung"},
    "industrie_schicht": {
        "kolonnen", "maschinen", "schichtplan", "stempeluhr", "kiosk",
        "zertifikate", "auftragsbuchung",
    },
    "gastro_pflege": {"kolonnen", "schichtplan", "stempeluhr", "kiosk", "zertifikate"},
}


def _erwartet(preset):
    return {flag: flag in MATRIX[preset] for flag in bp.MODULE_FLAGS}


def _zeile(**werte):
    base = dict(tenant_id=uuid4(), branche_preset="bau_handwerk")
    base.update(werte)
    return TenantSettings(**base)


@pytest.mark.parametrize("preset", sorted(MATRIX))
def test_katalog_entpricht_der_vertragsmatrix(preset):
    eintrag = next(p for p in bp.katalog().presets if p.id == preset)

    assert eintrag.flags.model_dump() == _erwartet(preset)
    assert eintrag.name and eintrag.beschreibung


def test_katalog_listet_standard_zuerst_und_neun_module():
    katalog = bp.katalog()

    assert [p.id for p in katalog.presets] == list(MATRIX)
    assert bp.PRESET_IDS == tuple(MATRIX)
    assert [m.id for m in katalog.module] == list(bp.MODULE_FLAGS)
    assert len(katalog.module) == 9
    assert all(m.label and m.beschreibung for m in katalog.module)
    assert bp.STANDARD_PRESET == "bau_handwerk"


def test_wirksames_flag_override_gewinnt_sonst_preset():
    flags = bp.wirksame_flags("buero_agentur", {"kiosk": True, "auftragsbuchung": False})

    assert flags == {**_erwartet("buero_agentur"), "kiosk": True, "auftragsbuchung": False}


@pytest.mark.parametrize("module_flags", [
    None,
    {},
    {"raketensilo": True, "gaeb": "ja", "kolonnen": None},
])
def test_wirksame_flags_ignoriert_unbekannte_und_unboolsche_werte(module_flags):
    assert bp.wirksame_flags("bau_handwerk", module_flags) == _erwartet("bau_handwerk")


def test_wirksame_flags_mischt_override_und_preset():
    # only "kiosk" is a real override here; "gaeb" (not a bool) falls back to the preset
    flags = bp.wirksame_flags("bau_handwerk", {"kiosk": True, "gaeb": "ja"})

    assert flags == {**_erwartet("bau_handwerk"), "kiosk": True}


def test_ueberschreibungen_enthaelt_nur_bekannte_boolsche_flags():
    assert bp.ueberschreibungen({"kiosk": True, "raketensilo": False, "gaeb": 1}) == {"kiosk": True}
    assert bp.ueberschreibungen(None) == {}


def test_preset_waehlen_loescht_ueberschreibungen_und_datiert_die_wahl():
    row = _zeile(module_flags={"kiosk": True, "stempeluhr": False})

    bp.wende_preset_an(row, "buero_agentur")

    assert row.branche_preset == "buero_agentur"
    assert row.module_flags is None
    assert row.preset_gewaehlt_am is not None and row.preset_gewaehlt_am.tzinfo is not None
    view = bp.einstellungen_view(row)
    assert view.auswahl_offen is False
    assert view.ueberschrieben == {}
    assert view.flags.model_dump() == _erwartet("buero_agentur")
    assert view.preset_name == "Büro & Agentur"


def test_unbekanntes_preset_wird_abgelehnt_und_aendert_nichts():
    row = _zeile(module_flags={"kiosk": True})

    with pytest.raises(bp.BranchenUngueltig) as exc:
        bp.wende_preset_an(row, "raumschiff")

    assert "raumschiff" in exc.value.message
    assert row.branche_preset == "bau_handwerk"
    assert row.module_flags == {"kiosk": True}
    assert row.preset_gewaehlt_am is None


def test_ohne_settings_zeile_gilt_der_standard_und_die_auswahl_ist_offen():
    view = bp.einstellungen_view(None)

    assert view.preset == "bau_handwerk"
    assert view.preset_name == "Bau & Handwerk"
    assert view.flags.model_dump() == _erwartet("bau_handwerk")
    assert view.ueberschrieben == {}
    assert view.auswahl_offen is True
    assert view.preset_gewaehlt_am is None


@pytest.mark.parametrize("gewaehlt_am, offen", [
    (None, True),
    (datetime(2026, 12, 1, 8, 0, tzinfo=timezone.utc), False),
])
def test_auswahl_offen_bis_zur_aktiven_wahl(gewaehlt_am, offen):
    view = bp.einstellungen_view(
        _zeile(branche_preset="einzelbetrieb", preset_gewaehlt_am=gewaehlt_am)
    )

    assert view.auswahl_offen is offen
    assert view.preset == "einzelbetrieb"
    assert view.preset_gewaehlt_am == gewaehlt_am


def test_view_liefert_zeitstempel_mit_zone():
    # a naive timestamp (Python default of the model column) counts as UTC
    view = bp.einstellungen_view(_zeile(preset_gewaehlt_am=datetime(2026, 12, 1, 8, 0)))

    assert view.preset_gewaehlt_am.tzinfo is not None
    assert view.auswahl_offen is False


def test_ungeflushte_zeile_zaehlt_als_standardpreset():
    # the column default only applies on INSERT: before that the attribute is None
    row = TenantSettings(tenant_id=uuid4())
    assert row.branche_preset is None

    view = bp.einstellungen_view(row)

    assert view.preset == "bau_handwerk" and view.preset_name == "Bau & Handwerk"
    assert view.flags.model_dump() == _erwartet("bau_handwerk")


def test_view_mit_ueberschreibung_zeigt_wirksame_flags_und_abweichung():
    row = _zeile(module_flags={"kiosk": True, "stempeluhr": False})

    view = bp.einstellungen_view(row)

    assert view.ueberschrieben == {"kiosk": True, "stempeluhr": False}
    assert view.flags.model_dump() == {**_erwartet("bau_handwerk"), "kiosk": True, "stempeluhr": False}
