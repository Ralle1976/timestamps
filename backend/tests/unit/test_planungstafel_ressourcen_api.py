"""
Unit-Tests Planungstafel: Planer-Schnellanlage POST /planungstafel/ressourcen
(TestClient mit Dependency-Overrides) sowie kennzeichen/kategorie im
Stammdaten-Service inkl. Audit-in-Transaktion.
"""
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

import app.routers.planungstafel as pf_mod
from app.core.auth import get_current_tenant_id, require_planer
from app.core.limiter import limiter
from app.db.database import get_db
from app.main import app
from app.models.audit_log import AuditLog
from app.models.ressource import Ressource
from app.models.planungstafel_schemas import PlanerRessourceRequest
from app.schemas.planung_ressource import RessourceIn, RessourceOut, RessourcePatch
from app.services.planung_mapping import ressource_out
from app.services.planung_stammdaten_service import PlanungStammdatenService
from app.services.planungstafel_ressourcen import create_ressource

TENANT = uuid4()
USER = uuid4()


def make_session():
    session = MagicMock()
    session.flush = AsyncMock()
    session.refresh = AsyncMock()
    session.commit = AsyncMock()
    session.rollback = AsyncMock()
    return session


# === Schnellanlage: Service + Audit =========================================


@pytest.mark.asyncio
async def test_create_ressource_schreibt_ressource_und_audit_in_transaktion():
    session = make_session()
    result = await create_ressource(
        session,
        tenant_id=TENANT,
        user_id=USER,
        data=PlanerRessourceRequest(
            typ="fahrzeug", name="Transporter 9",
            kennzeichen="B-XY 001", kategorie="Transporter",
        ),
    )
    assert result.typ == "fahrzeug"
    assert result.kennzeichen == "B-XY 001"
    assert result.kategorie == "Transporter"
    hinzugefuegt = [c.args[0] for c in session.add.call_args_list]
    audit = [o for o in hinzugefuegt if isinstance(o, AuditLog)]
    ressourcen = [o for o in hinzugefuegt if isinstance(o, Ressource)]
    assert len(audit) == 1 and audit[0].aktion == "planung_ressource_anlegen"
    assert len(ressourcen) == 1


# === Router: POST /planungstafel/ressourcen =================================


class PlanerClient:
    """TestClient mit Planer-Override und gemocktem PlanungstafelService."""

    def __init__(self, monkeypatch, valid_token, service):
        self.service = service
        payload = SimpleNamespace(user_id=USER, tenant_id=TENANT)
        monkeypatch.setattr(pf_mod, "PlanungstafelService", lambda session: service)
        app.dependency_overrides[require_planer] = lambda: payload
        app.dependency_overrides[get_current_tenant_id] = lambda: TENANT

        async def _db():
            yield make_session()

        app.dependency_overrides[get_db] = _db
        limiter.reset()
        self.client = TestClient(app)
        self.client.headers.update({"Authorization": f"Bearer {valid_token}"})

    def post(self, body):
        return self.client.post("/api/v1/planungstafel/ressourcen", json=body)


@pytest.fixture
def planer_factory(monkeypatch, valid_token):
    def _bauen():
        service = MagicMock()
        service.create_ressource = AsyncMock(return_value=SimpleNamespace(
            id=uuid4(), typ="fahrzeug", name="Transporter 1",
            anzeigename="Transporter 1", kennzeichen="B-AB 123",
            kategorie="Transporter",
        ))
        return PlanerClient(monkeypatch, valid_token, service)

    yield _bauen
    app.dependency_overrides.clear()
    limiter.reset()


def test_router_create_ressource_happy_path(planer_factory):
    h = planer_factory()
    resp = h.post({
        "typ": "fahrzeug", "name": "Transporter 1",
        "kennzeichen": "B-AB 123", "kategorie": "Transporter",
    })
    assert resp.status_code == 201
    body = resp.json()
    assert body["typ"] == "fahrzeug"
    assert body["name"] == "Transporter 1"
    assert body["kennzeichen"] == "B-AB 123"
    assert body["kategorie"] == "Transporter"
    assert set(body) == {"id", "typ", "name", "kennzeichen", "kategorie"}
    h.service.create_ressource.assert_awaited_once()
    kwargs = h.service.create_ressource.call_args.kwargs
    assert kwargs["tenant_id"] == TENANT
    assert kwargs["user_id"] == USER


@pytest.mark.parametrize("typ", ["mitarbeiter", "extern"])
def test_router_create_ressource_lehnt_falsche_typen_ab(planer_factory, typ):
    h = planer_factory()
    resp = h.post({"typ": typ, "name": "X"})
    assert resp.status_code == 422
    h.service.create_ressource.assert_not_awaited()


def test_router_create_ressource_lehnt_leeren_namen_ab(planer_factory):
    h = planer_factory()
    resp = h.post({"typ": "fahrzeug", "name": "   "})
    assert resp.status_code == 422


# === Stammdaten: kennzeichen/kategorie ======================================


@pytest.mark.asyncio
async def test_stammdaten_fahrzeug_speichert_kennzeichen_und_kategorie():
    session = make_session()
    service = PlanungStammdatenService(session)
    result = await service.ressource_anlegen(
        tenant_id=TENANT, user_id=USER,
        data=RessourceIn(
            typ="fahrzeug", name="Transporter",
            kennzeichen="B-AB 123", kategorie="Transporter",
        ),
    )
    assert result.kennzeichen == "B-AB 123"
    assert result.kategorie == "Transporter"


@pytest.mark.asyncio
async def test_stammdaten_kategorie_bei_maschine_wird_verworfen():
    session = make_session()
    service = PlanungStammdatenService(session)
    result = await service.ressource_anlegen(
        tenant_id=TENANT, user_id=USER,
        data=RessourceIn(typ="maschine", name="Bagger", kategorie="soll weg"),
    )
    assert result.kategorie is None
    assert result.kennzeichen is None  # nicht gesendet


@pytest.mark.asyncio
async def test_stammdaten_patch_kennzeichen_fahrzeug(monkeypatch):
    session = make_session()
    service = PlanungStammdatenService(session)
    bestand = Ressource(tenant_id=TENANT, typ="fahrzeug", name="Transporter")
    monkeypatch.setattr(
        service, "ressourcen",
        SimpleNamespace(get=AsyncMock(return_value=bestand)),
    )
    service.audit = SimpleNamespace(log=AsyncMock())

    await service.ressource_aendern(
        tenant_id=TENANT, ressource_id=bestand.id, user_id=USER,
        data=RessourcePatch(kennzeichen="B-NEU 1"),
    )
    assert bestand.kennzeichen == "B-NEU 1"


def test_ressource_out_enthaelt_kategorie():
    r = Ressource(id=uuid4(), tenant_id=TENANT, typ="fahrzeug", name="Transporter",
                  kennzeichen="B-AB 123", kategorie="Transporter", ist_aktiv=True)
    out = RessourceOut.model_validate(ressource_out(r))
    assert out.kategorie == "Transporter"
    assert out.kennzeichen == "B-AB 123"


# === Schemas ================================================================


def test_planer_ressource_request_validiert_typ():
    with pytest.raises(ValidationError):
        PlanerRessourceRequest(typ="mitarbeiter", name="X")
    with pytest.raises(ValidationError):
        PlanerRessourceRequest(typ="fahrzeug", name="")
    assert PlanerRessourceRequest(typ="maschine", name=" Bagger ").name == "Bagger"
