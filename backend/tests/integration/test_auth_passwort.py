"""Password rule and auth timings against the lived contract.

The documented policy (docs/compliance/anhaenge/datenschutz_massnahmen.md,
Passwort-Richtlinien): at least 8 characters, letters AND numbers. The file
of #302 expected a special character as well - no rule stands behind that.
The rule holds wherever a password enters: account creation, change, reset.
"""
import pytest

from app.core.security import generate_password_reset_token, verify_password
from tests.integration.s302_support import (
    AUTH,
    EMAIL,
    PASSWORT,
    dauer_von,
    konto_anlegen,
    konto_koerper,
    lesen,
    login,
)
from tests.integration.stempel_support import rate_limiter_zurueck  # noqa: F401 - fixture, autouse

pytestmark = pytest.mark.integration

SCHLECHT = "password"  # long enough, no digit


def konten() -> list[tuple]:
    return lesen("SELECT id FROM mitarbeiter WHERE email = %s", (EMAIL,))


class TestPasswordSecurity:
    def test_password_is_hashed(self, client, auth_headers_admin):
        data = konto_anlegen(client, auth_headers_admin)

        hash_es = lesen("SELECT password_hash FROM mitarbeiter WHERE id = %s", (data["id"],))[0][0]
        assert hash_es.startswith("$2b$")
        assert PASSWORT not in hash_es
        assert verify_password(PASSWORT, hash_es) is True
        assert verify_password("Rohde2027", hash_es) is False

    def test_weak_password_is_rejected(self, client, auth_headers_admin):
        response = client.post(
            "/api/v1/mitarbeiter", headers=auth_headers_admin, json=konto_koerper("weak")
        )

        assert response.status_code == 422
        assert [fehler["loc"] for fehler in response.json()["detail"]] == [["body", "password"]]
        assert konten() == []

    @pytest.mark.parametrize("passwort", ["short", "12345678", "password", "NoDigits!"])
    def test_various_weak_passwords_rejected(self, client, auth_headers_admin, passwort):
        response = client.post(
            "/api/v1/mitarbeiter", headers=auth_headers_admin, json=konto_koerper(passwort)
        )

        assert response.status_code == 422, response.text
        assert [fehler["loc"] for fehler in response.json()["detail"]] == [["body", "password"]]
        assert konten() == []

    def test_letters_and_digits_accepted(self, client, auth_headers_admin):
        # letters and numbers is the whole rule: no special character is demanded
        konto_anlegen(client, auth_headers_admin, password="dummy2026")

        assert login(client, password="dummy2026").status_code == 200

    @pytest.mark.parametrize(
        "route",
        ["/api/v1/auth/change-password", "/api/v1/auth/password-reset-confirm", "/api/v1/auth/admin/reset-password"],
    )
    def test_rule_holds_on_every_password_route(self, client, auth_headers_admin, route):
        konto_id = konto_anlegen(client, auth_headers_admin)["id"]
        eigene = {"Authorization": f"Bearer {login(client).json()['access_token']}"}
        if route.endswith("change-password"):
            body, headers = {"old_password": PASSWORT, "new_password": SCHLECHT}, eigene
        elif route.endswith("password-reset-confirm"):
            body, headers = {"token": generate_password_reset_token(EMAIL, user_id=str(konto_id)), "new_password": SCHLECHT}, {}
        else:
            body, headers = {"user_id": konto_id, "new_password": SCHLECHT}, auth_headers_admin

        response = client.post(route, headers=headers, json=body)

        assert response.status_code == 422, response.text
        assert [fehler["loc"] for fehler in response.json()["detail"]] == [["body", "new_password"]]
        assert login(client).status_code == 200


class TestAuthPerformance:
    def test_login_performance(self, client, auth_headers_admin):
        konto_anlegen(client, auth_headers_admin)

        def aufruf():
            assert login(client).status_code == 200

        dauer = dauer_von(aufruf)
        print(f"\nlogin (bcrypt), slowest of 5: {dauer * 1000:.0f} ms")
        assert dauer < 0.5, f"Login too slow: {dauer:.3f}s"

    def test_jwt_verification_performance(self, client, auth_headers):
        def aufruf():
            assert client.get(f"{AUTH}/me", headers=auth_headers).status_code == 200

        dauer = dauer_von(aufruf)
        print(f"\n/auth/me (JWT), slowest of 5: {dauer * 1000:.1f} ms")
        assert dauer < 0.1, f"JWT verification too slow: {dauer:.3f}s"
