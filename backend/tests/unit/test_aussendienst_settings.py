"""Settings-Endpoints fuer Aussendienst Pro (MS 14): Flag speichern
(Commit), Preset-404, Rollback bei Fehlern. Die Preset-Map selbst wird
in den Service-Tests geprueft."""
import asyncio
import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
from starlette.requests import Request

from app.routers import settings as settings_mod
from app.schemas.aussendienst import AussendienstSettingsPutRequest
from app.services.aussendienst_service import AussendienstError


def make_request() -> Request:
    scope = {
        "type": "http", "method": "GET", "path": "/api/v1/settings/aussendienst",
        "headers": [(b"user-agent", b"pytest")], "query_string": b"",
        "client": ("127.0.0.1", 12345),
    }
    return Request(scope)


USER = SimpleNamespace(user_id=uuid.uuid4())
TENANT = uuid.uuid4()
ANTWORT = SimpleNamespace(aussendienst_pro_aktiv=True, presets=[])


@pytest.fixture
def db():
    return AsyncMock()


async def test_get_uebergibt_mandant(monkeypatch, db):
    lese = AsyncMock(return_value=ANTWORT)
    monkeypatch.setattr(settings_mod, "lese_aussendienst_settings", lese)
    ergebnis = await settings_mod.aussendienst_settings_lesen(
        make_request(), current_user=USER, tenant_id=TENANT, db=db
    )
    assert ergebnis is ANTWORT
    lese.assert_awaited_once_with(db, TENANT)
    db.commit.assert_not_awaited()


async def test_put_setzt_flag_und_commitet(monkeypatch, db):
    setze = AsyncMock(return_value=ANTWORT)
    monkeypatch.setattr(settings_mod, "setze_aussendienst_flag", setze)
    data = AussendienstSettingsPutRequest(aussendienst_pro_aktiv=True)
    ergebnis = await settings_mod.aussendienst_settings_speichern(
        make_request(), data, current_user=USER, tenant_id=TENANT, db=db
    )
    assert ergebnis is ANTWORT
    assert setze.await_args.kwargs["aktiv"] is True
    assert setze.await_args.kwargs["tenant_id"] == TENANT
    db.commit.assert_awaited_once()
    db.rollback.assert_not_awaited()


async def test_put_rollbackt_bei_fehler(monkeypatch, db):
    setze = AsyncMock(side_effect=RuntimeError("db down"))
    monkeypatch.setattr(settings_mod, "setze_aussendienst_flag", setze)
    data = AussendienstSettingsPutRequest(aussendienst_pro_aktiv=False)
    with pytest.raises(RuntimeError):
        await settings_mod.aussendienst_settings_speichern(
            make_request(), data, current_user=USER, tenant_id=TENANT, db=db
        )
    db.rollback.assert_awaited_once()
    db.commit.assert_not_awaited()


async def test_preset_unbekannt_404(monkeypatch, db):
    wende = AsyncMock(side_effect=AussendienstError("Unbekanntes Branchen-Preset: x", status_code=404))
    monkeypatch.setattr(settings_mod, "wende_preset_an", wende)
    with pytest.raises(HTTPException) as excinfo:
        await settings_mod.aussendienst_preset_anwenden(
            make_request(), "xyz", current_user=USER, tenant_id=TENANT, db=db
        )
    assert excinfo.value.status_code == 404
    db.rollback.assert_awaited_once()
    db.commit.assert_not_awaited()


async def test_preset_commitet(monkeypatch, db):
    wende = AsyncMock(return_value=ANTWORT)
    monkeypatch.setattr(settings_mod, "wende_preset_an", wende)
    ergebnis = await settings_mod.aussendienst_preset_anwenden(
        make_request(), "handwerk", current_user=USER, tenant_id=TENANT, db=db
    )
    assert ergebnis is ANTWORT
    assert wende.await_args.kwargs["key"] == "handwerk"
    db.commit.assert_awaited_once()
