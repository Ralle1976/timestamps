"""BranchenService with faked repositories: reading never creates a settings
row, writing logs to the audit trail in the same transaction (old/new =
{preset, flags}), unknown flags and presets are rejected before anything is
written."""
import uuid
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.models.tenant import TenantSettings
from app.services import branchen_presets as bp
from app.services.branchen_presets import BranchenService, BranchenUngueltig

TENANT = uuid.uuid4()
USER = uuid.uuid4()
KONTEXT = {"ip_adresse": "203.0.113.9", "user_agent": "pytest"}


def _erwartet(preset):
    return {flag: bp.preset_matrix(preset)[flag] for flag in bp.MODULE_FLAGS}


@pytest.fixture
def umgebung(monkeypatch):
    row = TenantSettings(
        id=uuid.uuid4(), tenant_id=TENANT, branche_preset="bau_handwerk",
        module_flags=None, preset_gewaehlt_am=None,
    )
    repo = SimpleNamespace(get=AsyncMock(return_value=row), get_or_create=AsyncMock(return_value=row))
    audit = SimpleNamespace(log=AsyncMock())
    monkeypatch.setattr(bp, "TenantSettingsRepo", lambda session: repo)
    monkeypatch.setattr(bp, "AuditRepo", lambda session: audit)
    return SimpleNamespace(row=row, repo=repo, audit=audit, service=BranchenService(AsyncMock()))


async def test_lesen_nimmt_get_und_legt_keine_zeile_an(umgebung):
    view = await umgebung.service.lesen(tenant_id=TENANT)

    umgebung.repo.get.assert_awaited_once_with(tenant_id=TENANT)
    umgebung.repo.get_or_create.assert_not_awaited()
    umgebung.audit.log.assert_not_awaited()
    assert view.preset == "bau_handwerk"
    assert view.auswahl_offen is True


async def test_lesen_ohne_zeile_liefert_standard(umgebung):
    umgebung.repo.get.return_value = None

    view = await umgebung.service.lesen(tenant_id=TENANT)

    assert view.flags.model_dump() == _erwartet("bau_handwerk")
    assert view.ueberschrieben == {} and view.auswahl_offen is True
    umgebung.repo.get_or_create.assert_not_awaited()


async def test_setze_preset_loescht_ueberschreibungen_und_loggt(umgebung):
    umgebung.row.module_flags = {"kiosk": True}

    view = await umgebung.service.setze_preset(
        tenant_id=TENANT, user_id=USER, preset="buero_agentur", **KONTEXT
    )

    assert umgebung.row.branche_preset == "buero_agentur"
    assert umgebung.row.module_flags is None
    assert umgebung.row.preset_gewaehlt_am is not None
    assert view.flags.model_dump() == _erwartet("buero_agentur")
    assert view.auswahl_offen is False
    umgebung.repo.get_or_create.assert_awaited_once_with(tenant_id=TENANT)
    umgebung.audit.log.assert_awaited_once()
    kwargs = umgebung.audit.log.await_args.kwargs
    assert kwargs["aktion"] == "branchen_preset_gesetzt"
    assert kwargs["entitaet_typ"] == "tenant_settings"
    assert kwargs["entitaet_id"] == umgebung.row.id
    assert kwargs["tenant_id"] == TENANT and kwargs["user_id"] == USER
    assert kwargs["alt_wert"] == {
        "preset": "bau_handwerk",
        "flags": {**_erwartet("bau_handwerk"), "kiosk": True},
    }
    assert kwargs["neuer_wert"] == {"preset": "buero_agentur", "flags": _erwartet("buero_agentur")}
    assert kwargs["ip_adresse"] == KONTEXT["ip_adresse"]
    assert kwargs["user_agent"] == KONTEXT["user_agent"]


async def test_setze_preset_mit_unbekannter_id_schreibt_nichts(umgebung):
    with pytest.raises(BranchenUngueltig):
        await umgebung.service.setze_preset(tenant_id=TENANT, user_id=USER, preset="raumschiff")

    umgebung.repo.get_or_create.assert_not_awaited()
    umgebung.audit.log.assert_not_awaited()
    assert umgebung.row.branche_preset == "bau_handwerk"


async def test_setze_flags_ergaenzt_ueberschreibungen_und_datiert_die_wahl(umgebung):
    umgebung.row.module_flags = {"stempeluhr": False}

    view = await umgebung.service.setze_flags(
        tenant_id=TENANT, user_id=USER, flags={"kiosk": True}, **KONTEXT
    )

    assert umgebung.row.module_flags == {"stempeluhr": False, "kiosk": True}
    assert umgebung.row.preset_gewaehlt_am is not None
    assert view.ueberschrieben == {"stempeluhr": False, "kiosk": True}
    assert view.flags.model_dump() == {**_erwartet("bau_handwerk"), "stempeluhr": False, "kiosk": True}
    umgebung.audit.log.assert_awaited_once()
    kwargs = umgebung.audit.log.await_args.kwargs
    assert kwargs["aktion"] == "branchen_flags_gesetzt"
    assert kwargs["entitaet_id"] == umgebung.row.id
    assert kwargs["alt_wert"]["flags"] == {**_erwartet("bau_handwerk"), "stempeluhr": False}
    assert kwargs["neuer_wert"]["flags"] == {
        **_erwartet("bau_handwerk"), "stempeluhr": False, "kiosk": True,
    }
    assert kwargs["alt_wert"]["preset"] == kwargs["neuer_wert"]["preset"] == "bau_handwerk"


async def test_setze_flags_behaelt_eine_bereits_getaetigte_wahl(umgebung):
    gewaehlt = datetime(2026, 12, 1, 9, 30, tzinfo=timezone.utc)
    umgebung.row.preset_gewaehlt_am = gewaehlt

    await umgebung.service.setze_flags(tenant_id=TENANT, user_id=USER, flags={"kiosk": True})

    assert umgebung.row.preset_gewaehlt_am == gewaehlt
    umgebung.audit.log.assert_awaited_once()


@pytest.mark.parametrize("flags, gemeldet", [
    ({"kiosk": True, "ufo": True}, "ufo"),
    ({"bau": False}, "bau"),
])
async def test_setze_flags_mit_unbekanntem_schluessel_wird_abgelehnt(umgebung, flags, gemeldet):
    with pytest.raises(BranchenUngueltig) as exc:
        await umgebung.service.setze_flags(tenant_id=TENANT, user_id=USER, flags=flags)

    assert gemeldet in exc.value.message
    assert "Unbekannt" in exc.value.message
    umgebung.repo.get_or_create.assert_not_awaited()
    umgebung.audit.log.assert_not_awaited()


async def test_setze_flags_mit_leerer_auswahl_aendert_die_flags_nicht(umgebung):
    # without overrides the empty result stays NULL (= preset matrix unchanged)
    view = await umgebung.service.setze_flags(tenant_id=TENANT, user_id=USER, flags={})

    assert umgebung.row.module_flags is None
    assert view.ueberschrieben == {}
    assert view.auswahl_offen is False
    umgebung.audit.log.assert_awaited_once()
