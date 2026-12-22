"""Closed-year leave accounts against the real database (#225).

Guided flow including its dependants: an admin creates last year's account
with a transfer that has expired by now, five days of that year's leave get
approved, and every reader shows the year-end balance (20 days left, not
15): the create answer, the admin list, /me, a patch answer and the matrix
badge. A late request beyond the entitlement but inside entitlement plus
transfer is then accepted, and the approval context shows the same balance.
The current year keeps deciding by today's date; other roles stay out.
"""
from datetime import date, datetime, timedelta, timezone

import jwt
import pytest

from app.core.config import settings
from app.core.limiter import limiter
from tests.integration.db_support import ADMIN_ID, TENANT_ID, USER_ID

pytestmark = pytest.mark.integration

HEUTE = date.today()
JAHR = HEUTE.year - 1
# Der Uebertrag ist heute abgelaufen, gehoerte im abgeschlossenen Jahr aber noch dazu.
VERFALLEN = (HEUTE - timedelta(days=1)).isoformat()
KONTEN = "/api/v1/urlaubskonten"
_MONTAG = date(JAHR, 2, 1) + timedelta(days=(7 - date(JAHR, 2, 1).weekday()) % 7)
# Eine Woche (5 Arbeitstage); der Nachtrag liegt ein Wochen spaeter und umfasst
# drei Wochen plus einen Montag (16 Arbeitstage).
WOCHE = (_MONTAG, _MONTAG + timedelta(days=4))
NACHTRAG = (_MONTAG + timedelta(days=7), _MONTAG + timedelta(days=28))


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


def _anlage(client, kopf, jahr=JAHR):
    """Letztes Jahreskonto mit 20 Tagen Anspruch und 5 Tagen Uebertrag."""
    antwort = client.post(
        KONTEN,
        headers=kopf,
        json={
            "user_id": str(USER_ID),
            "jahr": jahr,
            "jahresanspruch_tage": 20,
            "uebertrag_tage": 5,
            "verfallen_am": VERFALLEN,
        },
    )
    assert antwort.status_code == 201, antwort.text
    return antwort.json()


def _urlaub(client, kopf, zeitraum, grund):
    antwort = client.post(
        "/api/v1/antraege",
        headers=kopf,
        json={
            "typ": "urlaub",
            "von_datum": zeitraum[0].isoformat(),
            "bis_datum": zeitraum[1].isoformat(),
            "grund": grund,
        },
    )
    assert antwort.status_code == 201, antwort.text
    return antwort.json()["id"]


def _summe(zeile):
    """Anspruch, Uebertrag, Verbrauch, Gesamtkontingent und Verbleibend einer
    Zeile: So sieht jede Aussage, ob sie aufgeht."""
    stand = zeile["stand"]
    return (
        stand["anspruch_anteilig_tage"],
        stand["uebertrag_tage"],
        stand["verbraucht_tage"],
        stand["gesamtkontingent_tage"],
        stand["verbleibend_tage"],
    )


class TestWorkflow:
    def test_vorjahreskonto_zeigt_jahresendestand(self, client, auth_headers):
        admin = _kopf(ADMIN_ID)

        # 1. Anlage: die Antwort geht auf, 20 + 5 + 0 = 25, noch nichts verbraucht
        anlage = _anlage(client, admin)
        assert (_summe(anlage), anlage["stand"]["uebertrag_verfallen"]) == (
            (20.0, 5.0, 0.0, 25.0, 25.0),
            False,
        )
        konto_id = anlage["konto"]["id"]

        # 2. Eine Woche Urlaub im Vorjahr wird genehmigt
        urlaub = _urlaub(client, auth_headers, WOCHE, "Urlaub im Vorjahr")
        genehmigt = client.patch(
            f"/api/v1/antraege/{urlaub}/approve", headers=admin, json={"status": "genehmigt"}
        )
        assert genehmigt.status_code == 200, genehmigt.text

        # 3. Jeder Leser zeigt den Jahresendestand: 20 + 5 - 5 = 20
        erwartet = (20.0, 5.0, 5.0, 25.0, 20.0)
        liste = client.get(KONTEN, headers=admin, params={"jahr": JAHR})
        assert [_summe(zeile) for zeile in liste.json()] == [erwartet]
        mein = client.get(f"{KONTEN}/me", headers=auth_headers, params={"jahr": JAHR})
        assert (_summe(mein.json()), mein.json()["stand"]["uebertrag_verfallen"]) == (
            erwartet,
            False,
        )
        patch = client.patch(
            f"{KONTEN}/{konto_id}", headers=admin, json={"notiz": "Jahresendestand geprueft"}
        )
        assert _summe(patch.json()) == erwartet
        matrix = client.get(
            f"{KONTEN}/matrix",
            headers=admin,
            params={"von": WOCHE[0].isoformat(), "bis": WOCHE[1].isoformat()},
        )
        assert matrix.status_code == 200, matrix.text
        # Die Matrix zeigt jeden Mitarbeiter, auch den ohne Konto
        rest = {z["user_id"]: z["urlaub_rest_tage"] for z in matrix.json()["zeilen"]}
        assert rest[str(USER_ID)] == 20.0

        # 4. Nachtrag ueber dem Anspruch, aber innerhalb Anspruch + Uebertrag: 16 Tage,
        #    mehr als nach der alten Rechnung uebrig waren (15)
        nachtrag = _urlaub(client, auth_headers, NACHTRAG, "Nachtrag im Vorjahr")

        # 5. Der Pruefkontext rechnet mit demselben Stand: 20 - 16 = 4, nicht ueberschritten
        kontext = client.get(f"/api/v1/antraege/{nachtrag}/kontext", headers=admin)
        assert kontext.status_code == 200, kontext.text
        assert (
            kontext.json()["beantragte_arbeitstage"],
            kontext.json()["resturlaub_tage"],
            kontext.json()["resturlaub_nach_genehmigung"],
            kontext.json()["resturlaub_ueberschritten"],
        ) == (16.0, 20.0, 4.0, False)
        assert not any("überschritten" in warnung for warnung in kontext.json()["warnungen"])


class TestGrenzen:
    def test_laufendes_jahr_entscheidet_weiter_nach_heute(self, client, auth_headers):
        """Ein im laufenden Jahr abgelaufener Uebertrag bleibt verfallen."""
        anlage = _anlage(client, _kopf(ADMIN_ID), jahr=HEUTE.year)
        assert (_summe(anlage), anlage["stand"]["uebertrag_verfallen"]) == (
            (20.0, 5.0, 0.0, 20.0, 20.0),
            True,
        )
        mein = client.get(f"{KONTEN}/me", headers=auth_headers, params={"jahr": HEUTE.year})
        assert _summe(mein.json()) == (20.0, 5.0, 0.0, 20.0, 20.0)

    def test_ohne_admin_recht_403(self, client, auth_headers):
        _anlage(client, _kopf(ADMIN_ID))

        liste = client.get(KONTEN, headers=auth_headers, params={"jahr": JAHR})
        assert liste.status_code == 403
