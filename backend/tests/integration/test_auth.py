"""Auth API against the contract the router lives (app/routers/auth.py,
app/routers/password_reset.py).

The file of #302 was written against a register route that never existed:
there is no /auth/register, the admin makes accounts (POST /mitarbeiter) and
the answer carries no token. Logout revokes the refresh tokens; an access
token dies with its short TTL. Two old tests were the middleware tests of
tests/integration/test_auth_middleware.py - decided in SPEC_WALL.md.
Password rule and timings: test_auth_passwort.py.
"""
import pytest

from app.core.config import settings
from app.core.security import generate_password_reset_token, verify_token
from tests.integration import wave11_support
from tests.integration.db_support import OTHER_TENANT_ID, TENANT_ID
from tests.integration.s302_support import (
    AUTH,
    EMAIL,
    konto_anlegen,
    konto_koerper,
    lesen,
    login,
)
from tests.integration.stempel_support import (
    rate_limiter_zurueck,  # noqa: F401 - fixture, autouse
    audit_zeilen,
    token,
)
from tests.integration.wave11_support import FREMD_PERSON_ID, fremde_person_anlegen

pytestmark = pytest.mark.integration

GENERIC_RESET_MESSAGE = "If the email address is registered, you will receive a link to reset your password."


def bearer(access_token: str) -> dict:
    return {"Authorization": f"Bearer {access_token}"}


def storno(client, headers, eintrag):
    return client.delete(
        f"/api/v1/zeiterfassung/entries/{eintrag}", headers=headers, params={"grund": "Anderer Mandant"}
    )


def token_version() -> list[tuple]:
    return lesen("SELECT token_version FROM mitarbeiter WHERE email = %s", (EMAIL,))


class TestAuthenticationAPI:
    def test_register_new_user(self, client, auth_headers_admin):
        # there is no self-registration: anonymous callers stop at the
        # middleware, the admin at the router
        assert client.post(f"{AUTH}/register", json=konto_koerper()).status_code == 401
        assert client.post(f"{AUTH}/register", headers=auth_headers_admin, json=konto_koerper()).status_code == 404
        assert len(lesen("SELECT id FROM mitarbeiter WHERE email = %s", (EMAIL,))) == 0

        data = konto_anlegen(client, auth_headers_admin)

        assert data["email"] == EMAIL
        assert data["rolle"] == "mitarbeiter"
        assert "access_token" not in data
        assert lesen("SELECT rolle, is_active FROM mitarbeiter WHERE id = %s", (data["id"],)) == [
            ("mitarbeiter", True)
        ]

    def test_register_duplicate_email_fails(self, client, auth_headers_admin):
        konto_anlegen(client, auth_headers_admin)

        response = client.post("/api/v1/mitarbeiter", headers=auth_headers_admin, json=konto_koerper())

        assert response.status_code == 409
        assert "existiert bereits" in response.json()["detail"]
        assert len(lesen("SELECT id FROM mitarbeiter WHERE email = %s", (EMAIL,))) == 1

    def test_login_with_valid_credentials(self, client, auth_headers_admin):
        konto_id = konto_anlegen(client, auth_headers_admin)["id"]

        response = login(client)

        assert response.status_code == 200, response.text
        data = response.json()
        assert data["token_type"] == "bearer"
        assert data["user"]["id"] == konto_id
        ich = client.get(f"{AUTH}/me", headers=bearer(data["access_token"]))
        assert ich.status_code == 200
        assert ich.json()["email"] == EMAIL

    def test_login_with_invalid_password(self, client, auth_headers_admin):
        konto_anlegen(client, auth_headers_admin)

        response = login(client, password="dummy-falsch-2026")

        assert response.status_code == 401

    def test_login_with_nonexistent_user(self, client, auth_headers_admin):
        konto_anlegen(client, auth_headers_admin)

        response = login(client, email="niemand@testbetrieb.de")

        # the same answer as for a wrong password - nobody learns whether the address exists
        assert response.status_code == 401
        assert response.json() == login(client, password="dummy-falsch-2026").json()

    def test_refresh_token(self, client, auth_headers_admin):
        konto_anlegen(client, auth_headers_admin)
        tokens = login(client).json()

        response = client.post(f"{AUTH}/refresh", json={"refresh_token": tokens["refresh_token"]})

        assert response.status_code == 200, response.text
        assert response.json()["token_type"] == "bearer"
        assert response.json()["user"]["id"] == tokens["user"]["id"]
        ich = client.get(f"{AUTH}/me", headers=bearer(response.json()["access_token"]))
        assert ich.status_code == 200
        assert ich.json()["email"] == EMAIL
        # an access token is no refresh token
        falsch = client.post(f"{AUTH}/refresh", json={"refresh_token": tokens["access_token"]})
        assert falsch.status_code == 401
        # a refresh rotates nothing on its own: the pair it came from stays
        # valid until logout, password change or reset bump the version
        assert client.post(f"{AUTH}/refresh", json={"refresh_token": tokens["refresh_token"]}).status_code == 200
        assert token_version() == [(0,)]

    def test_logout(self, client, auth_headers_admin):
        konto_anlegen(client, auth_headers_admin)
        tokens = login(client).json()

        response = client.post(f"{AUTH}/logout", headers=bearer(tokens["access_token"]))

        assert response.status_code == 200
        assert response.json() == {"message": "Logged out"}
        # every refresh token of the account is revoked
        erneut = client.post(f"{AUTH}/refresh", json={"refresh_token": tokens["refresh_token"]})
        assert erneut.status_code == 401
        assert erneut.json()["detail"] == "Refresh token was revoked"
        assert token_version() == [(1,)]


class TestMultiTenantAuth:
    def test_user_cannot_access_other_tenant_data(self, client, auth_headers):
        fremde_person_anlegen()
        eigener = wave11_support.stempel({"stempel": "2026-03-02T08:00:00+01:00"})[0]
        fremder = wave11_support.stempel(
            {"stempel": "2026-03-02T08:00:00+01:00", "user": FREMD_PERSON_ID, "tenant": OTHER_TENANT_ID}
        )[0]
        fremde_headers = token(FREMD_PERSON_ID, tenant_id=OTHER_TENANT_ID, email="test.fremd@example.com")

        # the tenant comes from the token, never from the request - in both directions
        for headers, eintrag in ((auth_headers, fremder), (fremde_headers, eigener)):
            assert storno(client, headers, eintrag).status_code == 404

        gelesen = lesen("SELECT id FROM zeiteintrag WHERE id IN (%s, %s) AND NOT is_storniert", (eigener, fremder))
        assert len(gelesen) == 2

    def test_jwt_contains_tenant_id(self, client, auth_headers_admin):
        konto_id = konto_anlegen(client, auth_headers_admin)["id"]

        payload = verify_token(login(client).json()["access_token"])

        assert payload["tenant_id"] == str(TENANT_ID)
        assert payload["sub"] == konto_id
        assert payload["aud"] == "authenticated"


class TestPasswordReset:
    def test_request_password_reset(self, client, auth_headers_admin):
        konto_anlegen(client, auth_headers_admin)

        bekannt = client.post(f"{AUTH}/password-reset-request", json={"email": EMAIL})
        unbekannt = client.post(f"{AUTH}/password-reset-request", json={"email": "niemand@testbetrieb.de"})

        assert bekannt.status_code == 202
        assert bekannt.json() == {"message": GENERIC_RESET_MESSAGE}
        # the same answer for an address without account: no enumeration
        assert unbekannt.status_code == 202
        assert unbekannt.json() == bekannt.json()
        assert len(lesen("SELECT id FROM audit_log WHERE aktion = 'password_reset_requested'")) == 1

    def test_reset_password_with_token(self, client, auth_headers_admin):
        konto_id = konto_anlegen(client, auth_headers_admin)["id"]
        reset_token = generate_password_reset_token(EMAIL, user_id=str(konto_id))

        response = client.post(
            f"{AUTH}/password-reset-confirm", json={"token": reset_token, "new_password": "dummy-neu-2026"}
        )

        assert response.status_code == 200, response.text
        assert login(client).status_code == 401
        assert login(client, password="dummy-neu-2026").status_code == 200
        assert audit_zeilen("password_reset_completed", konto_id)[0]["neuer_wert"] == {"password_hash": "[redacted]"}
        # no audit row of the flow carries a hash
        zeilen = lesen(
            "SELECT COALESCE(alt_wert::text, '') || COALESCE(neuer_wert::text, '') FROM audit_log WHERE aktion LIKE %s",
            ("password%",),
        )
        assert zeilen and all("$2b$" not in z[0] for z in zeilen)

    def test_expired_reset_token_rejected(self, client, auth_headers_admin, monkeypatch):
        monkeypatch.setattr(settings, "PASSWORD_RESET_TOKEN_EXPIRE_MINUTES", -1)
        konto_id = konto_anlegen(client, auth_headers_admin)["id"]
        reset_token = generate_password_reset_token(EMAIL, user_id=str(konto_id))

        response = client.post(
            f"{AUTH}/password-reset-confirm", json={"token": reset_token, "new_password": "Neues2026"}
        )

        assert response.status_code == 400
        assert response.json()["detail"] == "Invalid or expired reset token"
        assert login(client).status_code == 200
        assert audit_zeilen("password_reset_completed", konto_id) == []
