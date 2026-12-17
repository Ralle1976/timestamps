"""Modul-Gate der Stempeluhr (GitHub #43).

Ein Mandant, der das Modul „stempeluhr" abgeschaltet hat (Branchen-Preset
„Büro & Agentur" oder eigener Schalter), bekommt ueber
POST /zeiterfassung/clockin keinen Live-Stempel mehr - auch nicht per
Direktaufruf. Die anderen Stempel-Wege (Stundenzettel, Kiosk,
Kolonnen-Sammelstempeln) bleiben vom Modul-Flag unberuehrt.

DB-los wie test_stempel_gate.py: TenantSettingsRepo wird im Gate-Modul
ersetzt, die Settings-Zeile ist das echte Modell; der HTTP-Teil geht ueber
die echte App mit denselben Overrides wie test_gps_consent.py.
"""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import pytest
import jwt
from fastapi import HTTPException
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

import app.core.stempel_gate as stempel_gate
import app.routers.zeiterfassung_secure as router_mod
from app.api.v1.api import api_router
from app.core.auth import TokenPayload, get_current_tenant_id, get_current_user
from app.core.config import settings
from app.core.limiter import limiter
from app.core.stempel_gate import require_stempeluhr_modul
from app.db.database import get_db
from app.main import app
from app.models.schemas import ClockInResponse
from app.models.tenant import TenantSettings
from app.services.stundenzettel_service import StundenzettelService

TENANT = uuid4()
USER = uuid4()
CLOCKIN = "/api/v1/zeiterfassung/clockin"


def settings_zeile(preset="bau_handwerk", module_flags=None):
    return TenantSettings(
        id=uuid4(), tenant_id=TENANT, branche_preset=preset, module_flags=module_flags
    )


def stempel_konto():
    mitarbeiter = SimpleNamespace(
        id=USER,
        tenant_id=TENANT,
        rolle="mitarbeiter",
        is_active=True,
        erfasst_eigene_zeit=True,
    )
    return SimpleNamespace(user_id=USER, tenant_id=TENANT, mitarbeiter=mitarbeiter)


@pytest.fixture
def repo(monkeypatch):
    """Ersetzt das Repo im Gate-Modul; row ist die Settings-Zeile (None = keine angelegt)."""
    state = SimpleNamespace(row=settings_zeile(), gelesen=[])

    async def _get(*, tenant_id):
        state.gelesen.append(tenant_id)
        return state.row

    monkeypatch.setattr(stempel_gate, "TenantSettingsRepo", lambda db: SimpleNamespace(get=_get))
    return state


# =============================================================================
# ABHAENGIGKEIT
# =============================================================================


async def test_preset_ohne_stempeluhr_blockiert(repo):
    repo.row = settings_zeile("buero_agentur")

    with pytest.raises(HTTPException) as exc:
        await require_stempeluhr_modul(current_user=stempel_konto(), tenant_id=TENANT, db=AsyncMock())

    assert exc.value.status_code == 403
    assert exc.value.detail == {
        "fehler_code": "MODUL_STEMPELUHR_AUS",
        "message": "Die Stempeluhr ist für Ihren Betrieb abgeschaltet. Stempelungen werden nicht angenommen.",
        "hinweis": "Ihre Verwaltung kann das Modul „Stempeluhr“ unter „Branche & Module“ wieder einschalten.",
    }


async def test_schalter_aus_blockiert_trotz_preset(repo):
    repo.row = settings_zeile("bau_handwerk", {"stempeluhr": False, "kiosk": True})

    with pytest.raises(HTTPException) as exc:
        await require_stempeluhr_modul(current_user=stempel_konto(), tenant_id=TENANT, db=AsyncMock())

    assert exc.value.status_code == 403
    assert exc.value.detail["fehler_code"] == "MODUL_STEMPELUHR_AUS"


async def test_schalter_an_oeffnet_buero_preset(repo):
    repo.row = settings_zeile("buero_agentur", {"stempeluhr": True})

    assert (
        await require_stempeluhr_modul(current_user=stempel_konto(), tenant_id=TENANT, db=AsyncMock())
        is None
    )


async def test_ohne_settings_zeile_gilt_das_standard_preset(repo):
    """Nie ein Preset gewaehlt: Standard-Preset Bau & Handwerk, Stempeluhr an."""
    repo.row = None

    assert (
        await require_stempeluhr_modul(current_user=stempel_konto(), tenant_id=TENANT, db=AsyncMock())
        is None
    )


async def test_liest_die_flags_des_mandanten_der_anfrage(repo):
    await require_stempeluhr_modul(current_user=stempel_konto(), tenant_id=TENANT, db=AsyncMock())

    assert repo.gelesen == [TENANT]


async def test_protokolliert_den_blockierten_versuch(repo, monkeypatch):
    repo.row = settings_zeile("buero_agentur")
    logger = SimpleNamespace(warning=Mock())
    monkeypatch.setattr(stempel_gate, "logger", logger)

    with pytest.raises(HTTPException):
        await require_stempeluhr_modul(current_user=stempel_konto(), tenant_id=TENANT, db=AsyncMock())

    args, kwargs = logger.warning.call_args
    assert args == ("clockin_blocked_modul",)
    assert kwargs["user_id"] == str(USER) and kwargs["tenant_id"] == str(TENANT)


# =============================================================================
# ROUTER: POST /zeiterfassung/clockin
# =============================================================================


@pytest.fixture
def schreibpfad(monkeypatch):
    """Der atomare Schreibpfad hinter dem Router - hier nur gezaehlt."""
    jetzt = datetime.now(timezone.utc)
    antwort = ClockInResponse(
        id=uuid4(),
        typ="kommen",
        timestamp=jetzt,
        timestamp_gerundet=jetzt,
        notiz=None,
        differenz_sekunden=0.0,
        auftrag_id=None,
        kolonne_id=None,
    )
    mock = AsyncMock(return_value=antwort)
    monkeypatch.setattr(router_mod, "fuehre_clockin_aus", mock)
    return mock


@pytest.fixture
def http(repo):
    limiter.reset()
    payload = TokenPayload({
        "sub": str(USER),
        "aud": "authenticated",
        "tenant_id": str(TENANT),
        "email": "test@example.com",
        "exp": int((datetime.now(timezone.utc) + timedelta(hours=1)).timestamp()),
        "iat": int(datetime.now(timezone.utc).timestamp()),
    })
    payload.user_id = USER
    payload.tenant_id = TENANT
    payload.mitarbeiter = stempel_konto().mitarbeiter
    token = jwt.encode(
        {
            "sub": str(USER),
            "aud": "authenticated",
            "tenant_id": str(TENANT),
            "email": "test@example.com",
            "exp": int((datetime.now(timezone.utc) + timedelta(hours=1)).timestamp()),
            "iat": int(datetime.now(timezone.utc).timestamp()),
        },
        settings.JWT_SECRET,
        algorithm=settings.JWT_ALGORITHM,
    )

    async def _fake_db():
        yield AsyncMock()

    app.dependency_overrides[get_current_user] = lambda: payload
    app.dependency_overrides[get_current_tenant_id] = lambda: TENANT
    app.dependency_overrides[get_db] = _fake_db
    yield SimpleNamespace(client=TestClient(app), headers={"Authorization": f"Bearer {token}"})
    app.dependency_overrides.clear()
    limiter.reset()


def test_clockin_bei_abgeschalteter_stempeluhr_403_ohne_schreibzugriff(http, repo, schreibpfad):
    repo.row = settings_zeile("buero_agentur")

    antwort = http.client.post(CLOCKIN, headers=http.headers, json={"typ": "kommen"})

    assert antwort.status_code == 403
    assert antwort.json()["detail"]["fehler_code"] == "MODUL_STEMPELUHR_AUS"
    schreibpfad.assert_not_awaited()


def test_clockin_bei_aktiver_stempeluhr_schreibt(http, repo, schreibpfad):
    repo.row = settings_zeile("bau_handwerk", {"stempeluhr": True})

    antwort = http.client.post(CLOCKIN, headers=http.headers, json={"typ": "kommen"})

    assert antwort.status_code == 200
    schreibpfad.assert_awaited_once()


def test_ohne_token_401_ohne_modul_lookup(http, repo, schreibpfad):
    """Die Token-Pruefung der Middleware kommt vor allem anderen."""
    repo.row = settings_zeile("buero_agentur")

    antwort = http.client.post(CLOCKIN, json={"typ": "kommen"})

    assert antwort.status_code == 401
    assert repo.gelesen == []
    schreibpfad.assert_not_awaited()


def test_stundenzettel_oeffnet_ohne_stempeluhr(http, repo, monkeypatch):
    """Der Stundenzettel haengt am gemeinsamen Stempel-Gate, nicht am Modul-Flag."""
    repo.row = settings_zeile("buero_agentur")
    liste = AsyncMock(return_value=[])
    monkeypatch.setattr(StundenzettelService, "liste", liste)

    antwort = http.client.get("/api/v1/stundenzettel/", params={"jahr": 2026}, headers=http.headers)

    assert antwort.status_code == 200
    assert repo.gelesen == []
    liste.assert_awaited_once()


def _abhaengigkeiten(knoten):
    for dependency in knoten.dependencies:
        yield dependency.call
        yield from _abhaengigkeiten(dependency)


def _routes(routes):
    """FastAPI bindet Router trae ein: app.routes faehrt auch nach Requests nur
    Marker, der Baum liegt erst unter api_router.routes (verschachtelt)."""
    for route in routes:
        nested = getattr(route, "original_router", None)
        if nested is not None:
            yield from _routes(nested.routes)
        elif isinstance(route, APIRoute):
            yield route


def test_gate_nur_am_live_stempel_endpunkt():
    """Stundenzettel, Kiosk und Kolonnen-Sammelstempeln sehen das Modul-Flag nicht."""
    routen = [
        route.path
        for route in _routes(api_router.routes)
        if require_stempeluhr_modul in [call for call in _abhaengigkeiten(route.dependant)]
    ]

    assert routen == ["/zeiterfassung/clockin"]


def test_modul_gate_authentifiziert_selbst():
    """Das Gate meldet den Nutzer als eigene Abhaengigkeit: FastAPI loest ihn
    vor dem Gate auf, egal an welcher Stelle der Endpoint das Gate nennt."""
    gates = [
        dependency
        for route in _routes(api_router.routes)
        for dependency in route.dependant.dependencies
        if dependency.call is require_stempeluhr_modul
    ]

    assert len(gates) == 1
    assert get_current_user in [unter.call for unter in gates[0].dependencies]
