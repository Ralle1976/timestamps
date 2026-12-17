"""GPS-Einwilligung auf dem echten Schema: der Ablauf aus der
Verfahrensdokumentation (Abschnitt 2.1.5), Ende bis Ende.

  Admin aktiviert das GPS-Add-on -> Stempel mit Koordinaten, Einwilligung
  und Zweck speichert Zeiteintrag UND gps_consent-Zeile -> derselbe Stempel
  ohne Einwilligung oder ohne Zweck endet in 422 und schreibt nichts ->
  ohne Koordinaten gibt es keinen Consent-Record. Dazu der Schema-Stand seit
  #88: die CHECK-Constraint gps_requires_consent existiert nicht mehr.

Run: pytest tests/integration/test_gps_consent_flow.py -v
"""
from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app.core.config import settings
from app.core.limiter import limiter
from tests.integration.db_support import USER_ID, connect

pytestmark = pytest.mark.integration

CLOCKIN = "/api/v1/zeiterfassung/clockin"
COORDS = {"gps_lat": 52.520008, "gps_lng": 13.404954}
ZWECK = "Arbeitszeitnachweis Baustelle"


def rows(sql, params=()):
    conn = connect()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchall()
    finally:
        conn.close()


def _token(sub, tenant_id) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "sub": str(sub),
            "tenant_id": str(tenant_id),
            "email": "test.user@testbetrieb.de",
            "role": "authenticated",  # Rolle kommt aus der DB, nicht aus dem Token
            "aud": "authenticated",
            "exp": int((now + timedelta(hours=1)).timestamp()),
            "iat": int(now.timestamp()),
        },
        settings.JWT_SECRET,
        algorithm=settings.JWT_ALGORITHM,
    )


@pytest.fixture(autouse=True)
def reset_rate_limiter():
    # Der Zaehler lebt ueber die Tests hinweg; ohne Reset teilt sich dieser
    # Ablauf das Clock-in-Budget mit den Tests davor.
    limiter.reset()
    yield
    limiter.reset()


@pytest.fixture
def auth_headers(test_user_id, test_tenant_id):
    return {"Authorization": f"Bearer {_token(test_user_id, test_tenant_id)}"}


@pytest.fixture
def admin_headers(admin_token):
    return {"Authorization": f"Bearer {admin_token}"}


def test_legacy_constraint_is_gone():
    """#88: die Datenbank prueft die Einwilligung nicht mehr, das Protokoll
    steht in der eigenen Tabelle."""
    assert rows("SELECT conname FROM pg_constraint WHERE conname = 'gps_requires_consent'") == []
    assert rows("SELECT to_regclass('public.gps_consent')") == [("gps_consent",)]


def test_gps_consent_flow(client, auth_headers, admin_headers):
    enabled = client.put(
        "/api/v1/settings/gps",
        json={"gps_addon_aktiv": True, "gps_modus": "optional"},
        headers=admin_headers,
    )
    assert enabled.status_code == 200, enabled.text
    assert enabled.json()["gps_addon_aktiv"] is True

    # Mit Einwilligung und Zweck: Zeiteintrag und Protokoll entstehen gemeinsam.
    accepted = client.post(
        CLOCKIN,
        json={"typ": "kommen", **COORDS, "gps_consent": True, "gps_zweck": ZWECK},
        headers=auth_headers,
    )
    assert accepted.status_code == 200, accepted.text

    eintraege = rows("SELECT id, gps_lat, gps_lng FROM zeiteintrag WHERE user_id = %s", (str(USER_ID),))
    assert len(eintraege) == 1
    eintrag_id, lat, lng = eintraege[0]
    assert (float(lat), float(lng)) == pytest.approx((COORDS["gps_lat"], COORDS["gps_lng"]))
    consents = rows(
        "SELECT zeiteintrag_id, zweck, consent_given, widerrufen_am, ip_adresse, user_agent "
        "FROM gps_consent WHERE user_id = %s",
        (str(USER_ID),),
    )
    assert len(consents) == 1
    assert consents[0][:3] == (eintrag_id, ZWECK, True)
    assert consents[0][3] is None
    assert consents[0][4] == "127.0.0.1"
    assert consents[0][5]

    # Ohne Einwilligung oder ohne Zweck: 422 aus dem Validator, nichts gespeichert.
    for payload, meldung in (
        ({"gps_consent": False}, "GPS consent required for location tracking"),
        ({"gps_consent": True, "gps_zweck": None}, "GPS purpose (zweck) required for location tracking"),
    ):
        refused = client.post(
            CLOCKIN,
            json={"typ": "kommen", **COORDS, "gps_zweck": ZWECK, **payload},
            headers=auth_headers,
        )
        assert refused.status_code == 422, refused.text
        assert meldung in refused.text

    assert rows("SELECT count(*) FROM zeiteintrag")[0][0] == 1
    assert rows("SELECT count(*) FROM gps_consent")[0][0] == 1

    # Ohne Koordinaten wird keine Einwilligung protokolliert.
    ohne_gps = client.post(CLOCKIN, json={"typ": "gehen"}, headers=auth_headers)
    assert ohne_gps.status_code == 200, ohne_gps.text
    assert rows("SELECT count(*) FROM zeiteintrag")[0][0] == 2
    assert rows("SELECT count(*) FROM gps_consent")[0][0] == 1
