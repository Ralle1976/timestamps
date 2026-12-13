"""The Branchen endpoints over HTTP on their own test app (the router is not
mounted in api.py yet - the integration does that): 401 without token, roles
through the real dependencies, German detail.message, commit/rollback. The
service is real, only its repositories are faked."""
import ast
import uuid
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from slowapi.errors import RateLimitExceeded

from app.core.auth import get_current_tenant_id, get_current_user, require_tenant_admin
from app.core.limiter import limiter, rate_limit_exceeded_handler
from app.core.middleware import tenant_context_middleware
from app.db.database import get_db
from app.models.tenant import TenantSettings
from app.routers import branchen as router_mod
from app.services import branchen_presets
from app.services.auth_service import build_token_pair

TENANT = uuid.uuid4()
BASE = "/api/v1/branchen"
PUT_ROUTES = ("/preset", "/flags")


def _konto(rolle):
    return SimpleNamespace(
        user_id=uuid.uuid4(),
        tenant_id=TENANT,
        email=f"{rolle}@demo.local",
        mitarbeiter=SimpleNamespace(
            rolle=rolle, is_active=True, tenant_id=TENANT, email=f"{rolle}@demo.local",
        ),
    )


ADMIN = _konto("admin")
LEITER = _konto("kolonnenführer")
MITARBEITER = _konto("mitarbeiter")


def _test_app(router):
    """The router under test on its own app; the real auth middleware answers
    401 without a token before any dependency runs."""
    app = FastAPI()
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)
    app.middleware("http")(tenant_context_middleware)
    app.include_router(router, prefix="/api/v1")
    return app


@pytest.fixture
def harness(monkeypatch):
    limiter.reset()
    row = TenantSettings(id=uuid.uuid4(), tenant_id=TENANT, branche_preset="bau_handwerk")
    session = AsyncMock()
    repo = SimpleNamespace(get=AsyncMock(return_value=row), get_or_create=AsyncMock(return_value=row))
    audit = SimpleNamespace(log=AsyncMock())
    monkeypatch.setattr(branchen_presets, "TenantSettingsRepo", lambda db: repo)
    monkeypatch.setattr(branchen_presets, "AuditRepo", lambda db: audit)
    app = _test_app(router_mod.router)

    def _db():  # a generator function, as the real get_db is
        yield session

    app.dependency_overrides[get_current_user] = lambda: ADMIN
    app.dependency_overrides[get_current_tenant_id] = lambda: TENANT
    app.dependency_overrides[get_db] = _db
    token = build_token_pair(SimpleNamespace(
        id=ADMIN.user_id, tenant_id=TENANT, email=ADMIN.email, rolle="admin", token_version=0,
    ))["access_token"]
    client = TestClient(app, headers={"Authorization": f"Bearer {token}"})
    yield SimpleNamespace(
        app=app, row=row, session=session, repo=repo, audit=audit, client=client,
        anonym=TestClient(app),
        fehler=TestClient(app, headers={"Authorization": f"Bearer {token}"}, raise_server_exceptions=False),
    )
    app.dependency_overrides.clear()


def test_ohne_token_401_auf_jeder_route(harness):
    for methode, pfad in [("get", "/presets"), ("get", "/einstellungen"), ("put", "/preset"), ("put", "/flags")]:
        kwargs = {"json": {}} if methode == "put" else {}
        antwort = getattr(harness.anonym, methode)(f"{BASE}{pfad}", **kwargs)

        assert antwort.status_code == 401, pfad
    harness.repo.get.assert_not_awaited()
    harness.repo.get_or_create.assert_not_awaited()


def test_katalog(harness):
    antwort = harness.client.get(f"{BASE}/presets")

    assert antwort.status_code == 200
    daten = antwort.json()
    assert [p["id"] for p in daten["presets"]] == [
        "bau_handwerk", "buero_agentur", "einzelbetrieb", "industrie_schicht", "gastro_pflege",
    ]
    assert daten["presets"][0]["flags"] == {
        "kolonnen": True, "maschinen": True, "gaeb": True, "schichtplan": True, "stempeluhr": True,
        "stundenzettel": False, "kiosk": False, "zertifikate": True, "auftragsbuchung": True,
    }
    assert [m["id"] for m in daten["module"]] == list(branchen_presets.MODULE_FLAGS)
    harness.session.commit.assert_not_awaited()


def test_einstellungen_ohne_settings_zeile_legt_keine_an(harness):
    harness.repo.get.return_value = None

    antwort = harness.client.get(f"{BASE}/einstellungen")

    assert antwort.status_code == 200
    body = antwort.json()
    pflichtregeln = body.pop("pflichtregeln")
    assert body == {
        "preset": "bau_handwerk",
        "preset_name": "Bau & Handwerk",
        "flags": {
            "kolonnen": True, "maschinen": True, "gaeb": True, "schichtplan": True, "stempeluhr": True,
            "stundenzettel": False, "kiosk": False, "zertifikate": True, "auftragsbuchung": True,
        },
        "ueberschrieben": {},
        "auswahl_offen": True,
        "preset_gewaehlt_am": None,
    }
    assert any(r["klasse"] == "L" and r["id"] == "R-02" for r in pflichtregeln)
    assert any(r["klasse"] == "B" for r in pflichtregeln)
    harness.repo.get.assert_awaited_once_with(tenant_id=TENANT)
    harness.repo.get_or_create.assert_not_awaited()
    harness.session.commit.assert_not_awaited()


def test_einstellungen_mit_ueberschreibung(harness):
    harness.row.module_flags = {"kiosk": True}

    daten = harness.client.get(f"{BASE}/einstellungen").json()

    assert daten["ueberschrieben"] == {"kiosk": True}
    assert daten["flags"]["kiosk"] is True and daten["flags"]["gaeb"] is True
    assert daten["auswahl_offen"] is True


@pytest.mark.parametrize("rolle", [LEITER, MITARBEITER])
@pytest.mark.parametrize("pfad, body", [("/preset", {"preset": "buero_agentur"}), ("/flags", {"flags": {"kiosk": True}})])
def test_put_nur_fuer_tenant_admin(harness, rolle, pfad, body):
    harness.app.dependency_overrides[get_current_user] = lambda: rolle

    antwort = harness.client.put(f"{BASE}{pfad}", json=body)

    assert antwort.status_code == 403
    harness.repo.get_or_create.assert_not_awaited()
    harness.audit.log.assert_not_awaited()
    harness.session.commit.assert_not_awaited()


def test_put_preset(harness):
    harness.row.module_flags = {"kiosk": True}

    antwort = harness.client.put(f"{BASE}/preset", json={"preset": "buero_agentur"})

    assert antwort.status_code == 200
    daten = antwort.json()
    assert daten["preset"] == "buero_agentur" and daten["preset_name"] == "Büro & Agentur"
    assert daten["ueberschrieben"] == {}
    assert daten["flags"]["stundenzettel"] is True and daten["flags"]["kiosk"] is False
    assert daten["auswahl_offen"] is False and daten["preset_gewaehlt_am"]
    harness.session.commit.assert_awaited_once()
    harness.session.rollback.assert_not_awaited()
    kwargs = harness.audit.log.await_args.kwargs
    assert kwargs["aktion"] == "branchen_preset_gesetzt"
    assert kwargs["user_id"] == ADMIN.user_id and kwargs["tenant_id"] == TENANT
    assert kwargs["ip_adresse"] == "testclient" and kwargs["user_agent"]


def test_put_preset_unbekannt_422(harness):
    antwort = harness.client.put(f"{BASE}/preset", json={"preset": "raumschiff"})

    assert antwort.status_code == 422
    assert antwort.json()["detail"]["message"].startswith("Unbekanntes Branchen-Preset")
    harness.repo.get_or_create.assert_not_awaited()
    harness.audit.log.assert_not_awaited()
    harness.session.rollback.assert_awaited_once()
    harness.session.commit.assert_not_awaited()


def test_put_flags(harness):
    antwort = harness.client.put(f"{BASE}/flags", json={"flags": {"kiosk": True}})

    assert antwort.status_code == 200
    daten = antwort.json()
    assert daten["ueberschrieben"] == {"kiosk": True}
    assert daten["flags"]["kiosk"] is True and daten["flags"]["stempeluhr"] is True
    assert daten["auswahl_offen"] is False
    harness.session.commit.assert_awaited_once()
    assert harness.audit.log.await_args.kwargs["aktion"] == "branchen_flags_gesetzt"


def test_put_flags_unbekannter_schluessel_422(harness):
    antwort = harness.client.put(f"{BASE}/flags", json={"flags": {"kiosk": True, "ufo": True}})

    assert antwort.status_code == 422
    assert antwort.json()["detail"] == {"message": "Unbekanntes Modul in flags: ufo."}
    harness.repo.get_or_create.assert_not_awaited()
    harness.audit.log.assert_not_awaited()
    harness.session.rollback.assert_awaited_once()
    harness.session.commit.assert_not_awaited()


@pytest.mark.parametrize("body", [{}, {"flags": {"kiosk": "vielleicht"}}, {"flags": ["kiosk"]}])
def test_put_flags_malformed_422(harness, body):
    antwort = harness.client.put(f"{BASE}/flags", json=body)

    assert antwort.status_code == 422
    harness.repo.get_or_create.assert_not_awaited()


def test_put_bei_speicherfehler_500_und_rollback(harness):
    harness.repo.get_or_create.side_effect = RuntimeError("db down")

    for pfad, body in [("/preset", {"preset": "buero_agentur"}), ("/flags", {"flags": {"kiosk": True}})]:
        harness.session.rollback.reset_mock()
        antwort = harness.fehler.put(f"{BASE}{pfad}", json=body)

        assert antwort.status_code == 500
        harness.session.rollback.assert_awaited_once()
    harness.session.commit.assert_not_awaited()


def test_rollen_haengen_an_den_routes():
    for route in router_mod.router.routes:
        dependencies = [dependency.call for dependency in route.dependant.dependencies]
        if route.path in {f"/branchen{pfad}" for pfad in PUT_ROUTES}:
            assert require_tenant_admin in dependencies, route.path
        else:
            assert get_current_user in dependencies, route.path


def test_jede_route_hat_ihr_rate_limit_und_request_parameter():
    baum = ast.parse(Path(router_mod.__file__).read_text(encoding="utf-8"))
    erwartet = {
        "presets_lesen": "limiter.limit(RATE_LIMITS['history'])",
        "einstellungen_lesen": "limiter.limit(RATE_LIMITS['history'])",
        "preset_waehlen": "limiter.limit(RATE_LIMITS['update'])",
        "flags_setzen": "limiter.limit(RATE_LIMITS['update'])",
    }
    routes = [
        knoten for knoten in baum.body
        if isinstance(knoten, ast.AsyncFunctionDef)
        and any(ast.unparse(d).startswith("router.") for d in knoten.decorator_list)
    ]
    assert {route.name for route in routes} == set(erwartet)
    for route in routes:
        limits = [ast.unparse(d) for d in route.decorator_list if ast.unparse(d.func).startswith("limiter.limit")]
        assert limits == [erwartet[route.name]], route.name
        erstes_argument = route.args.args[0]
        assert erstes_argument.arg == "request"
        assert ast.unparse(erstes_argument.annotation) == "Request", route.name


def test_vertrag_router_service_repo_stimmen():
    from tests.contract_check import ContractIndex

    index = ContractIndex()
    index.build()

    assert index.missing_attributes("app.routers.branchen") == []
    assert index.missing_attributes("app.services.branchen_presets") == []
