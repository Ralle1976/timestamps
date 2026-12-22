"""Own absences must not occupy the same day twice (#217) against the real database.

Guided flow including its dependants: an admin opens the leave account, the
employee files five working days, the admin approves them and the account
shows them consumed. The same days are then refused a second time — by the
employee, by an admin on their behalf, partly overlapping — while adjacent
days and a sick note during the leave stay possible, and leave on days
reported sick as well: a sick note occupies no day either way. Around it:
stock from before the fix (two open requests) is booked once only, a
counter-proposal cannot move a request onto booked days, and colleagues or
other tenants are not affected.
"""
import uuid
from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app.core.config import settings
from app.core.limiter import limiter
from tests.integration.db_support import OTHER_TENANT_ID, OTHER_USER_ID, TENANT_ID, USER_ID, connect

pytestmark = pytest.mark.integration

JAHR = 2031
API = "/api/v1/antraege"
URLAUB = ("2031-12-15", "2031-12-19")  # Monday to Friday
NENNUNG = "Urlaub, 15.12.2031 – 19.12.2031"
ANDERER = "Ein Tag kann nicht doppelt abwesend sein, anderen Zeitraum wählen."
SPERRE = "Eine Genehmigung ist nicht möglich."
DOPPEL_ID = uuid.UUID("66666666-6666-6666-6666-666666666666")  # open duplicate from before the fix
FREMDE_PERSON = uuid.UUID("55555555-5555-5555-5555-555555555555")  # employee of the other tenant
AKTIONEN = ["create_antrag", "approve_antrag", "antrag_gegenvorschlag", "antrag_gegenvorschlag_angenommen"]


@pytest.fixture(autouse=True)
def _limiter_leeren():
    limiter.reset()


def _kopf(sub, tenant_id=TENANT_ID):
    now = datetime.now(timezone.utc)
    token = jwt.encode(
        {
            "sub": str(sub),
            "tenant_id": str(tenant_id),
            "aud": "authenticated",
            "role": "authenticated",
            "exp": int((now + timedelta(hours=1)).timestamp()),
            "iat": int(now.timestamp()),
        },
        settings.JWT_SECRET,
        algorithm=settings.JWT_ALGORITHM,
    )
    return {"Authorization": f"Bearer {token}"}


def _sql(anweisung, werte=(), *, zeilen=False):
    """Runs a statement as the table owner, outside the app's session."""
    conn = connect()
    try:
        conn.autocommit = True
        with conn.cursor() as cur:
            cur.execute(anweisung, tuple(str(w) if isinstance(w, uuid.UUID) else w for w in werte))
            return cur.fetchall() if zeilen else None
    finally:
        conn.close()


def _antrag(client, kopf, von, bis, typ="urlaub", **zusatz):
    return client.post(
        API, headers=kopf, json={"typ": typ, "von_datum": von, "bis_datum": bis, "grund": "Testantrag", **zusatz}
    )


def _entscheiden(client, admin, antrag_id, ziel="genehmigt", **zusatz):
    return client.patch(f"{API}/{antrag_id}/approve", headers=admin, json={"status": ziel, **zusatz})


def _kontext(client, kopf, antrag_id):
    antwort = client.get(f"{API}/{antrag_id}/kontext", headers=kopf)
    assert antwort.status_code == 200, antwort.text
    return antwort.json()


def _konto_eroeffnen(client, admin, user_id=USER_ID):
    anlage = client.post(
        "/api/v1/urlaubskonten", headers=admin, json={"user_id": str(user_id), "jahr": JAHR, "jahresanspruch_tage": 30}
    )
    assert anlage.status_code == 201, anlage.text


def _bestand():
    zeilen = _sql(
        "SELECT status, von_datum::text, bis_datum::text FROM antrag WHERE user_id = %s ORDER BY created_at",
        (USER_ID,),
        zeilen=True,
    )
    return [tuple(zeile) for zeile in zeilen]


def _audit():
    zeilen = _sql(
        "SELECT aktion, count(*) FROM audit_log WHERE aktion = ANY(%s) GROUP BY aktion", (AKTIONEN,), zeilen=True
    )
    return dict(zeilen)


class TestWorkflow:
    def test_gleiche_tage_werden_nicht_zweimal_gebucht(self, client, auth_headers, auth_headers_admin):
        _konto_eroeffnen(client, auth_headers_admin)

        # 1. Five working days, filed by the employee, approved by the admin: booked once
        erster = _antrag(client, auth_headers, *URLAUB)
        assert erster.status_code == 201, erster.text
        assert _entscheiden(client, auth_headers_admin, erster.json()["id"]).status_code == 200
        assert _kontext(client, auth_headers_admin, erster.json()["id"])["verbraucht_tage"] == 5.0

        # 2. The same days again: refused for the employee ...
        nochmal = _antrag(client, auth_headers, *URLAUB)
        assert nochmal.status_code == 409, nochmal.text
        assert nochmal.json()["detail"] == (
            f"Zeitraum überschneidet sich mit bereits genehmigter Abwesenheit: {NENNUNG}. {ANDERER}"
        )

        # ... and for the admin who files them on the employee's behalf
        stellvertretend = _antrag(client, auth_headers_admin, *URLAUB, mitarbeiter_id=str(USER_ID))
        assert stellvertretend.status_code == 409, stellvertretend.text

        # 3. Partly overlapping days are refused as well
        teilweise = _antrag(client, auth_headers, "2031-12-17", "2031-12-23")
        assert teilweise.status_code == 409, teilweise.text

        # Nothing of it reached the tables, and nothing was audited
        assert _bestand() == [("genehmigt", *URLAUB)]
        assert _audit() == {"create_antrag": 1, "approve_antrag": 1}

        # 4. Adjacent days without overlap stay possible
        angrenzend = _antrag(client, auth_headers, "2031-12-22", "2031-12-23")
        assert angrenzend.status_code == 201, angrenzend.text

        # 5. A sick note during the leave is a display (§ 5 EFZG) and books nothing
        krank = _antrag(client, auth_headers, "2031-12-16", "2031-12-17", typ="krank")
        assert (krank.status_code, krank.json()["status"]) == (201, "angezeigt")
        assert _kontext(client, auth_headers_admin, erster.json()["id"])["verbraucht_tage"] == 5.0

        # 6. The other way round too: a sick note occupies no day, so leave on days
        #    reported sick stays possible — nothing can correct or withdraw a sick note.
        krank_vorher = _antrag(client, auth_headers, "2031-11-10", "2031-11-11", typ="krank")
        assert (krank_vorher.status_code, krank_vorher.json()["status"]) == (201, "angezeigt")
        ueber_krank = _antrag(client, auth_headers, "2031-11-10", "2031-11-12")
        assert ueber_krank.status_code == 201, ueber_krank.text
        kontext = _kontext(client, auth_headers_admin, ueber_krank.json()["id"])
        assert (kontext["genehmigung_geblockt"], kontext["warnungen"]) == (False, [])
        assert _entscheiden(client, auth_headers_admin, ueber_krank.json()["id"]).status_code == 200
        assert _kontext(client, auth_headers_admin, ueber_krank.json()["id"])["verbraucht_tage"] == 8.0


class TestAltdaten:
    def test_offener_doppelantrag_wird_nur_einmal_gebucht(self, client, auth_headers, auth_headers_admin):
        _konto_eroeffnen(client, auth_headers_admin)
        erster = _antrag(client, auth_headers, *URLAUB)
        _sql(
            "INSERT INTO antrag (id, tenant_id, user_id, typ, von_datum, bis_datum, status, created_at, updated_at)"
            " VALUES (%s, %s, %s, 'urlaub', '2031-12-17', '2031-12-19', 'offen', now(), now())",
            (DOPPEL_ID, TENANT_ID, USER_ID),
        )

        # Both are still open: the context points out the twin without blocking
        kontext = _kontext(client, auth_headers_admin, DOPPEL_ID)
        assert (kontext["genehmigung_geblockt"], kontext["warnungen"]) == (
            False,
            [f"Antrag überschneidet sich mit eigenem offenen Antrag: {NENNUNG}."],
        )

        # The first approval books the days ...
        assert _entscheiden(client, auth_headers_admin, DOPPEL_ID).status_code == 200

        # ... the context names the block before the second one ...
        kontext = _kontext(client, auth_headers_admin, erster.json()["id"])
        gesperrt = (
            f"Antrag überschneidet sich mit bereits genehmigter Abwesenheit: Urlaub, 17.12.2031 – 19.12.2031. {SPERRE}"
        )
        assert (kontext["genehmigung_geblockt"], kontext["warnungen"]) == (True, [gesperrt])

        # ... the approval is refused, rejecting stays possible
        verweigert = _entscheiden(client, auth_headers_admin, erster.json()["id"])
        assert (verweigert.status_code, verweigert.json()["detail"]) == (409, gesperrt)
        assert _entscheiden(
            client, auth_headers_admin, erster.json()["id"], ziel="abgelehnt", ablehnungsgrund="Doppelt beantragt"
        ).status_code == 200

        assert _kontext(client, auth_headers_admin, DOPPEL_ID)["verbraucht_tage"] == 3.0
        assert _audit() == {"create_antrag": 1, "approve_antrag": 2}


class TestGegenvorschlag:
    def test_vorschlag_kann_nicht_auf_gebuchte_tage_fuehren(self, client, auth_headers, auth_headers_admin):
        _konto_eroeffnen(client, auth_headers_admin)
        erster = _antrag(client, auth_headers, *URLAUB)
        assert _entscheiden(client, auth_headers_admin, erster.json()["id"]).status_code == 200
        offen = _antrag(client, auth_headers, "2031-12-22", "2031-12-23")
        antrag_id = offen.json()["id"]

        # A proposal onto the booked days is refused and leaves the request open
        belegt = client.post(
            f"{API}/{antrag_id}/gegenvorschlag",
            headers=auth_headers_admin,
            json={"von_datum": URLAUB[0], "bis_datum": URLAUB[1], "grund": "Betrieblich besser"},
        )
        assert (belegt.status_code, belegt.json()["detail"]) == (
            409,
            f"Gegenvorschlag überschneidet sich mit bereits genehmigter Abwesenheit: {NENNUNG}. Anderen Zeitraum wählen.",
        )

        # On free days it goes through, and accepting books exactly those days
        frei = client.post(
            f"{API}/{antrag_id}/gegenvorschlag",
            headers=auth_headers_admin,
            json={"von_datum": "2031-11-24", "bis_datum": "2031-11-25", "grund": "Betrieblich besser"},
        )
        assert (frei.status_code, frei.json()["status"]) == (200, "gegenvorschlag")
        annahme = client.post(f"{API}/{antrag_id}/gegenvorschlag-annehmen", headers=auth_headers, json={})
        assert (annahme.status_code, annahme.json()["von_datum"]) == (200, "2031-11-24")
        assert _kontext(client, auth_headers_admin, antrag_id)["verbraucht_tage"] == 7.0
        assert _audit() == {
            "create_antrag": 2,
            "approve_antrag": 1,
            "antrag_gegenvorschlag": 1,
            "antrag_gegenvorschlag_angenommen": 1,
        }


class TestNachbarn:
    def test_kollege_mit_gleichem_zeitraum_wird_nicht_ausgesperrt(self, client, auth_headers, auth_headers_admin):
        _konto_eroeffnen(client, auth_headers_admin)
        _konto_eroeffnen(client, auth_headers_admin, user_id=OTHER_USER_ID)
        erster = _antrag(client, auth_headers, *URLAUB)
        assert _entscheiden(client, auth_headers_admin, erster.json()["id"]).status_code == 200

        kollege = _antrag(client, _kopf(OTHER_USER_ID), *URLAUB)
        assert kollege.status_code == 201, kollege.text
        assert _entscheiden(client, auth_headers_admin, kollege.json()["id"]).status_code == 200

    def test_abwesenheit_im_anderen_mandanten_zaehlt_nicht(self, client, auth_headers, auth_headers_admin):
        _konto_eroeffnen(client, auth_headers_admin)
        _sql(
            "INSERT INTO mitarbeiter (id, tenant_id, auth_user_id, email, name, rolle,"
            " erfasst_eigene_zeit, is_active) VALUES"
            " (%s, %s, %s, 'fremd.urlauber@testbetrieb.de', 'Fremder Urlauber', 'mitarbeiter', true, true)",
            (FREMDE_PERSON, OTHER_TENANT_ID, FREMDE_PERSON),
        )
        _sql(
            "INSERT INTO antrag (id, tenant_id, user_id, typ, von_datum, bis_datum, status, created_at, updated_at)"
            " VALUES (%s, %s, %s, 'urlaub', %s, %s, 'genehmigt', now(), now())",
            (uuid.UUID("77777777-7777-7777-7777-777777777777"), OTHER_TENANT_ID, FREMDE_PERSON, *URLAUB),
        )

        antwort = _antrag(client, auth_headers, *URLAUB)
        assert antwort.status_code == 201, antwort.text
