"""Integration: Pflicht-2FA-Flow (Login-Enforcement, Setup, TOTP, Recovery, Reset).

Laueft gegen die echte Test-DB (conftest): Login-Gate, Forced-Setup mit
5-Minuten-mfa-Token, Aktivierung mit Recovery-Codes, TOTP- und
Recovery-Login (Replay-Schutz), Vier-Augen-Reset via generic-Endpoint.
"""
import time
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from cryptography.fernet import Fernet
from jose import jwt
from psycopg2.extras import Json

from app.core import settings_crypto
from app.core.config import settings
from app.core.security import hash_password
from app.core.settings_crypto import decrypt_secret
from app.services import totp as totp_modul
from tests.integration.db_support import ADMIN_ID, TENANT_ID, USER_ID, connect

API = "/api/v1"
TEST_PASSWORD = "TestPasswort123!"
ZWEIT_ADMIN_ID = uuid.UUID("12345678-1234-1234-1234-123456789014")
ZWEIT_ADMIN_EMAIL = "test.zweitadmin@zeitralle.local"


@pytest.fixture(autouse=True)
def _ensure_encryption_key(monkeypatch):
    """Fernet-Schluessel bereitstellen, falls CI/Umgebung keinen setzt."""
    if not settings_crypto.settings.SETTINGS_ENCRYPTION_KEY:
        monkeypatch.setattr(
            settings_crypto.settings,
            "SETTINGS_ENCRYPTION_KEY",
            Fernet.generate_key().decode(),
        )


def _setup_db(aktiv, alle=False, rollen=None):
    """TenantSettings-Policy + Login-Passwort fuer den Seed-Mitarbeiter."""
    conn = connect()
    try:
        conn.autocommit = True
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO tenant_settings (tenant_id, mfa_pflicht_aktiv,
                    mfa_pflicht_alle_rollen, mfa_pflicht_rollen)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (tenant_id) DO UPDATE SET
                    mfa_pflicht_aktiv = EXCLUDED.mfa_pflicht_aktiv,
                    mfa_pflicht_alle_rollen = EXCLUDED.mfa_pflicht_alle_rollen,
                    mfa_pflicht_rollen = EXCLUDED.mfa_pflicht_rollen
                """,
                (str(TENANT_ID), aktiv, alle, None if rollen is None else Json(rollen)),
            )
            cur.execute(
                "UPDATE mitarbeiter SET password_hash = %s WHERE id = %s",
                (hash_password(TEST_PASSWORD), str(USER_ID)),
            )
    finally:
        conn.close()


def _zweit_admin_anlegen():
    conn = connect()
    try:
        conn.autocommit = True
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO mitarbeiter
                    (id, tenant_id, auth_user_id, email, name, rolle, is_active)
                VALUES (%s, %s, %s, %s, 'Zweitadmin', 'admin', true)
                ON CONFLICT (id) DO UPDATE SET rolle = 'admin', is_active = true
                """,
                (str(ZWEIT_ADMIN_ID), str(TENANT_ID), str(ZWEIT_ADMIN_ID), ZWEIT_ADMIN_EMAIL),
            )
    finally:
        conn.close()


def _login(client, email="test.user@zeitralle.local", password=TEST_PASSWORD):
    # Flow-Test macht 7 Logins; Limit ist 5/minute -> pro Login freigeben.
    from app.core.limiter import limiter

    limiter.reset()
    return client.post(
        f"{API}/auth/login", json={"email": email, "password": password}
    )


def _mfa_aktivieren(client) -> list[str]:
    """Forced-Setup-Flow durchlaufen -> Liste der Recovery-Codes."""
    r = _login(client)
    assert r.status_code == 200, r.text
    challenge = r.json()
    assert challenge["mfa_required"] == "setup_required"
    token = challenge["mfa_token"]

    setup = client.post(
        f"{API}/auth/mfa/setup", headers={"Authorization": f"Bearer {token}"}
    )
    assert setup.status_code == 200, setup.text
    secret = setup.json()["secret"]

    # Aktivierungs-Code aus dem VORHERIGEN 30s-Fenster (verifiziere-Fenster
    # +-1 akzeptiert ihn); der nachfolgende Login-Code ist dann kein Replay.
    code = totp_modul.code_fuer_zeitpunkt(secret, time.time() - 30)
    verify = client.post(
        f"{API}/auth/mfa/verify",
        headers={"Authorization": f"Bearer {token}"},
        json={"code": code},
    )
    assert verify.status_code == 200, verify.text
    return verify.json()["recovery_codes"]


def test_pflicht_2fa_kompletter_flow(client):
    """Enforcement -> Forced-Setup -> TOTP-Login -> Replay 401 -> Recovery einmalig."""
    _setup_db(aktiv=True, rollen=["mitarbeiter"])

    # 1. Erst-Login blockiert: mfa-Challenge, KEINE Tokens
    r = _login(client)
    body = r.json()
    assert r.status_code == 200
    assert body["mfa_required"] == "setup_required"
    assert "access_token" not in body and "refresh_token" not in body

    # 2. Aktivierung mit echtem TOTP-Code -> Recovery-Codes
    codes = _mfa_aktivieren(client)
    assert len(codes) == 10 and len(set(codes)) == 10

    # 3. Login liefert jetzt totp-Challenge; Verify-Login gibt Token-Paar
    r = _login(client)
    assert r.json()["mfa_required"] == "totp"
    mfa_token = r.json()["mfa_token"]
    with connect() as conn:
        conn.autocommit = True
        with conn.cursor() as cur:
            cur.execute(
                "SELECT totp_secret_enc FROM user_mfa_totp WHERE mitarbeiter_id = %s",
                (str(USER_ID),),
            )
            zeile = cur.fetchone()
            assert zeile is not None
    secret = decrypt_secret(zeile[0])

    secret = decrypt_secret(zeile[0])
    code = totp_modul.code_fuer_zeitpunkt(secret, time.time())
    verify = client.post(
        f"{API}/auth/mfa/verify-login",
        json={"mfa_token": mfa_token, "code": code},
    )
    assert verify.status_code == 200, verify.text
    pair = verify.json()
    assert pair["access_token"] and pair["refresh_token"]
    assert pair["user"]["id"] == str(USER_ID)

    # 4. Replay desselben Codes -> 401 (Server merkt sich den letzten Schritt)
    r = _login(client)
    replay_token = r.json()["mfa_token"]
    replay = client.post(
        f"{API}/auth/mfa/verify-login",
        json={"mfa_token": replay_token, "code": code},
    )
    assert replay.status_code == 401, replay.text

    # 5. Recovery-Login: Code einmal nutzbar, zweiter Einsatz 401
    r = _login(client)
    rec_token = r.json()["mfa_token"]
    ok = client.post(
        f"{API}/auth/mfa/recovery-login",
        json={"mfa_token": rec_token, "recovery_code": codes[0]},
    )
    assert ok.status_code == 200, ok.text
    assert ok.json()["access_token"]
    r = _login(client)
    rec_token2 = r.json()["mfa_token"]
    nochmal = client.post(
        f"{API}/auth/mfa/recovery-login",
        json={"mfa_token": rec_token2, "recovery_code": codes[0]},
    )
    assert nochmal.status_code == 401, nochmal.text


def test_ohne_pflicht_login_liefert_token_pair(client):
    """Policy inaktiv -> Login gibt direkt access/refresh (kein MFA-Gate)."""
    _setup_db(aktiv=False)
    r = _login(client)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body.get("access_token")
    assert "mfa_required" not in body


@pytest.fixture(autouse=True)
def _rate_limit_frisch():
    """Login-Limit (5/min, MemoryStorage) pro Test zuruecksetzen."""
    from app.core.limiter import limiter

    limiter.reset()
    yield
    limiter.reset()


def test_mfa_policy_endpunkte(client, admin_token):
    """GET liefert Server-Default, PUT setzt Policy, unbekannte Rolle -> 422."""
    _setup_db(aktiv=False)
    head = {"Authorization": f"Bearer {admin_token}"}

    get1 = client.get(f"{API}/settings/mfa-policy", headers=head)
    assert get1.status_code == 200, get1.text
    assert get1.json()["mfa_pflicht_aktiv"] is False
    assert "admin" in get1.json()["mfa_pflicht_rollen"]

    put = client.put(
        f"{API}/settings/mfa-policy",
        headers=head,
        json={"mfa_pflicht_aktiv": True, "mfa_pflicht_alle_rollen": False,
              "mfa_pflicht_rollen": ["mitarbeiter", "projektleiter"]},
    )
    assert put.status_code == 200, put.text
    assert put.json()["mfa_pflicht_rollen"] == ["mitarbeiter", "projektleiter"]

    get2 = client.get(f"{API}/settings/mfa-policy", headers=head)
    assert get2.json()["mfa_pflicht_aktiv"] is True

    fehler = client.put(
        f"{API}/settings/mfa-policy",
        headers=head,
        json={"mfa_pflicht_aktiv": True, "mfa_pflicht_rollen": ["chefbonus"]},
    )
    assert fehler.status_code == 422, fehler.text
    assert "chefbonus" in str(fehler.json()["detail"])


def test_vier_augen_mfa_reset(client, admin_token):
    """Admin-Reset nur im 4-Augen-Prinzip: anfordern -> Fremdfreigabe -> ausfuehren."""
    _setup_db(aktiv=True, rollen=["mitarbeiter"])
    _zweit_admin_anlegen()
    codes = _mfa_aktivieren(client)
    assert codes

    head_admin = {"Authorization": f"Bearer {admin_token}"}
    now = datetime.now(timezone.utc)
    head_zweit = {"Authorization": "Bearer " + jwt.encode(
        {
            "sub": str(ZWEIT_ADMIN_ID),
            "tenant_id": str(TENANT_ID),
            "email": ZWEIT_ADMIN_EMAIL,
            "role": "authenticated",
            "aud": "authenticated",
            "exp": int((now + timedelta(hours=1)).timestamp()),
            "iat": int(now.timestamp()),
        },
        settings.JWT_SECRET,
        algorithm=settings.JWT_ALGORITHM,
    )}
    ziel = str(USER_ID)

    antrag = client.post(
        f"{API}/vier-augen/anfordern",
        headers=head_admin,
        json={"aktion": "mfa_reset", "ziel_referenz": {"mitarbeiter_id": ziel},
              "payload": {"mitarbeiter_id": ziel},
              "grund": "Geraet verloren - Reset nach MS-7-Prozess"},
    )
    assert antrag.status_code == 201, antrag.text
    freigabe_id = antrag.json()["id"]

    # Selbstfreigabe-Verbot: der Anfordernde kann nicht entscheiden
    selbst = client.post(
        f"{API}/vier-augen/{freigabe_id}/entscheiden",
        headers=head_admin,
        json={"entscheidung": "freigegeben"},
    )
    assert selbst.status_code in (400, 403, 409, 422), selbst.text

    # Zweit-Admin gibt frei, dann ausfuehren
    frei = client.post(
        f"{API}/vier-augen/{freigabe_id}/entscheiden",
        headers=head_zweit,
        json={"entscheidung": "freigegeben"},
    )
    assert frei.status_code == 200, frei.text

    ausgef = client.post(
        f"{API}/vier-augen/{freigabe_id}/ausfuehren", headers=head_admin
    )
    assert ausgef.status_code == 200, ausgef.text
    assert ausgef.json()["ergebnis"]["mfa_reset"] is True

    # Nach dem Reset greift an der naechsten Anmeldung wieder Forced-Setup
    r = _login(client)
    assert r.json()["mfa_required"] == "setup_required"
