"""The settings endpoints over HTTP: admin only, validation, the error codes
of the test mail, commit/rollback. The service is faked - its logic is tested
in test_mail_settings."""
import uuid
from datetime import datetime, timezone
from cryptography.fernet import Fernet
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from app.core.auth import get_current_tenant_id, get_current_user, require_tenant_admin
from app.core.limiter import limiter
from app.core import settings_crypto
from app.core.settings_crypto import SecretEncryptionUnavailable, encrypt_secret
from app.db.database import get_db
from app.main import app
from app.models.tenant import TenantSettings
from app.routers import settings as settings_router
from app.schemas.settings import MindestlohnResponse
from app.services.auth_service import build_token_pair
from app.services.tenant_settings_service import MailSettingsInvalid, MailTestFailed, mail_response

TENANT = uuid.uuid4()
ADMIN = SimpleNamespace(
    user_id=uuid.uuid4(),
    email="admin@demo.local",
    mitarbeiter=SimpleNamespace(email="admin@demo.local"),
)
BODY = {
    "smtp_host": "mail.example.com",
    "smtp_port": 587,
    "smtp_user": "nr@example.com",
    "smtp_password": "App-Passwort",
    "smtp_from": "timestamps@example.com",
    "smtp_security": "starttls",
}
GESPEICHERT = {
    "quelle": "mandant",
    "smtp_host": "mail.example.com",
    "smtp_port": 587,
    "smtp_user": "nr@example.com",
    "smtp_from": "timestamps@example.com",
    "smtp_security": "starttls",
    "passwort_gesetzt": True,
    "updated_at": "2026-11-24T12:00:00+00:00",
    "unverschluesselt_erlaubt": False,
}
ROUTEN = ["/api/v1/settings/mail", "/api/v1/settings/mindestlohn"]


@pytest.fixture
def harness(monkeypatch):
    limiter.reset()
    monkeypatch.setattr(settings_crypto.settings, "SETTINGS_ENCRYPTION_KEY", Fernet.generate_key().decode())
    session = AsyncMock()
    row = TenantSettings(
        id=uuid.uuid4(), tenant_id=TENANT, smtp_host=BODY["smtp_host"], smtp_port=587,
        smtp_user=BODY["smtp_user"], smtp_password_enc=encrypt_secret("App-Passwort"), smtp_from=BODY["smtp_from"],
        smtp_security="starttls", updated_at=datetime(2026, 11, 24, 12, 0, tzinfo=timezone.utc),
    )
    service = SimpleNamespace(
        view=AsyncMock(return_value=mail_response(row)),
        save=AsyncMock(return_value=row),
        delete=AsyncMock(),
        send_test=AsyncMock(return_value="Test-E-Mail gesendet."),
    )
    monkeypatch.setattr(settings_router, "MailSettingsService", lambda db: service)
    monkeypatch.setattr(
        settings_router, "lese_mindestlohn",
        AsyncMock(return_value=MindestlohnResponse(wirksam_eur="13.90", quelle="server")),
    )
    monkeypatch.setattr(
        settings_router, "setze_mindestlohn",
        AsyncMock(return_value=MindestlohnResponse(mindestlohn_eur="13.90", wirksam_eur="13.90", quelle="mandant")),
    )
    app.dependency_overrides[require_tenant_admin] = lambda: ADMIN
    app.dependency_overrides[get_current_tenant_id] = lambda: TENANT

    def _db():  # a generator function, as the real get_db is
        yield session

    app.dependency_overrides[get_db] = _db
    # the middleware wants a real token before any dependency runs
    token = build_token_pair(SimpleNamespace(
        id=ADMIN.user_id, tenant_id=TENANT, email=ADMIN.email, rolle="admin", token_version=0,
    ))["access_token"]
    client = TestClient(app, headers={"Authorization": f"Bearer {token}"})
    yield SimpleNamespace(session=session, service=service, client=client, anonym=TestClient(app))
    app.dependency_overrides.clear()


def test_read(harness):
    antwort = harness.client.get("/api/v1/settings/mail")

    assert antwort.status_code == 200
    assert antwort.json() == GESPEICHERT


@pytest.mark.parametrize("feld, wert", [
    ("smtp_host", "hat leerzeichen"),
    ("smtp_port", 0),
    ("smtp_user", "nr\nBcc: x"),
    ("smtp_from", "keine-adresse"),
    ("smtp_security", "auto"),
    ("smtp_security", "none"),
])
def test_put_rejects_invalid(harness, feld, wert):
    antwort = harness.client.put("/api/v1/settings/mail", json={**BODY, feld: wert})

    assert antwort.status_code == 422
    harness.service.save.assert_not_awaited()


def test_put(harness):
    antwort = harness.client.put("/api/v1/settings/mail", json=BODY)

    assert antwort.status_code == 200
    assert antwort.json() == GESPEICHERT
    aufruf = harness.service.save.await_args.kwargs
    assert aufruf["tenant_id"] == TENANT and aufruf["user_id"] == ADMIN.user_id
    assert aufruf["data"].smtp_password.get_secret_value() == "App-Passwort"
    harness.session.commit.assert_awaited_once()
    assert "App-Passwort" not in antwort.text and "token" not in antwort.text


def test_put_without_key(harness):
    harness.service.save.side_effect = SecretEncryptionUnavailable("no key")

    antwort = harness.client.put("/api/v1/settings/mail", json=BODY)

    assert antwort.status_code == 503
    assert antwort.json()["detail"]["grund"] == "verschluesselung"
    harness.session.rollback.assert_awaited_once()
    harness.session.commit.assert_not_awaited()


def test_mail_test(harness):
    antwort = harness.client.post("/api/v1/settings/mail/test", json=BODY)

    assert antwort.status_code == 200
    assert antwort.json() == {"message": "Test-E-Mail gesendet."}
    aufruf = harness.service.send_test.await_args.kwargs
    assert aufruf["recipient"] == "admin@demo.local"
    assert aufruf["data"].smtp_host == BODY["smtp_host"]


def test_put_contradictory_input(harness):
    harness.service.save.side_effect = MailSettingsInvalid("Passwort nötig")

    antwort = harness.client.put("/api/v1/settings/mail", json=BODY)

    assert antwort.status_code == 422
    assert antwort.json()["detail"] == {"message": "Passwort nötig"}
    harness.session.rollback.assert_awaited_once()
    harness.session.commit.assert_not_awaited()


def test_mail_test_without_body(harness):
    antwort = harness.client.post("/api/v1/settings/mail/test")

    assert antwort.status_code == 200
    assert harness.service.send_test.await_args.kwargs["data"] is None


@pytest.mark.parametrize("grund, status", [
    ("anmeldung", 502), ("empfaenger", 502), ("verbindung", 502),
    ("nicht_konfiguriert", 503), ("passwort", 422),
])
def test_mail_test_failure(harness, grund, status):
    harness.service.send_test.side_effect = MailTestFailed(grund, "Meldung")

    antwort = harness.client.post("/api/v1/settings/mail/test", json=BODY)

    assert antwort.status_code == status
    assert antwort.json()["detail"] == {"message": "Meldung", "grund": grund}


def test_delete(harness):
    antwort = harness.client.delete("/api/v1/settings/mail")

    assert antwort.status_code == 204
    aufruf = harness.service.delete.await_args.kwargs
    assert aufruf["tenant_id"] == TENANT and aufruf["user_id"] == ADMIN.user_id
    harness.session.commit.assert_awaited_once()


def test_wage(harness):
    assert harness.client.get("/api/v1/settings/mindestlohn").json() == {
        "mindestlohn_eur": None, "wirksam_eur": "13.90", "quelle": "server",
    }

    antwort = harness.client.put("/api/v1/settings/mindestlohn", json={"mindestlohn_eur": "13.90"})

    assert antwort.status_code == 200
    assert settings_router.setze_mindestlohn.await_args.kwargs["wert"] == Decimal("13.90")

    antwort = harness.client.put("/api/v1/settings/mindestlohn", json={"mindestlohn_eur": None})
    assert antwort.status_code == 200
    assert settings_router.setze_mindestlohn.await_args.kwargs["wert"] is None

    antwort = harness.client.put("/api/v1/settings/mindestlohn", json={"mindestlohn_eur": "0.50"})
    assert antwort.status_code == 422


def test_without_token(harness):
    for route in ROUTEN:
        assert harness.anonym.get(route).status_code == 401
    assert harness.anonym.put("/api/v1/settings/mail", json=BODY).status_code == 401
    assert harness.anonym.post("/api/v1/settings/mail/test", json=BODY).status_code == 401
    assert harness.anonym.delete("/api/v1/settings/mail").status_code == 401
    harness.service.save.assert_not_awaited()
    harness.service.send_test.assert_not_awaited()


def test_kolonnenfuehrer_has_no_access(harness):
    """kolonnenführer has operational admin rights elsewhere, but not over
    the settings of the whole tenant."""
    leiter = SimpleNamespace(
        user_id=uuid.uuid4(), email="leiter@demo.local",
        mitarbeiter=SimpleNamespace(rolle="kolonnenführer", is_active=True),
    )
    # the real dependency decides; the harness otherwise replaces it with an admin
    app.dependency_overrides.pop(require_tenant_admin)
    app.dependency_overrides[get_current_user] = lambda: leiter

    for route in ROUTEN:
        assert harness.client.get(route).status_code == 403
    assert harness.client.put("/api/v1/settings/mail", json=BODY).status_code == 403
    assert harness.client.post("/api/v1/settings/mail/test", json=BODY).status_code == 403
    harness.service.save.assert_not_awaited()
    harness.service.send_test.assert_not_awaited()


def test_every_route_requires_admin():
    for route in settings_router.router.routes:
        assert require_tenant_admin in [dependency.call for dependency in route.dependant.dependencies], route.path
