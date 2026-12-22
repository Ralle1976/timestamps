"""Team-Kollisionspruefung der Urlaubskonten auf echtem Schema (Issues #119, #214, #215, #216).

#119: Die Kollisionspruefung loest die Namen der betroffenen Mitarbeiter nur
im eigenen Mandanten auf. Das Schema laesst Querverweise zu (antrag.user_id
und kolonne_mitglied.user_id verweisen nur auf mitarbeiter.id, nicht auf
Mandant und Mitarbeiter zusammen) - darum steht hier eine Kolonne des
eigenen Mandants mit einer Person des Fremdmandants als Mitglied. Ihr Name
darf nicht ausgeliefert werden.

#214: Hat ein Eintrag keinen Stammsatz im eigenen Mandanten, nennt die Liste
den Grund ("Person nicht im Mandant") statt der Kennung - auf beiden Routen.
Seit #216 ist das ueber die Kolonne nicht mehr erreichbar (die fremde Person
zaehlt nicht mehr); geprueft wird es am Vertreter aus dem Urlaubskonto, den
die Route selbst seit #118 nicht mehr annimmt (Altdaten).

#215: Der Vertreter aus dem Urlaubskonto gehoert immer zur Pruefung, auch
wenn er nicht Mitglied der eigenen Kolonne ist - auf beiden Routen, die
die Pruefung ausgeben.

#216: Seit dem gemeinsamen Kolonnenkreis zaehlt die Kolonne nur Mitarbeitende
des eigenen Mandanten: Die fremde Person gehoert weder zur Kollisionspruefung
noch zur Matrix, Name und Kennung werden nicht ausgeliefert. Die Namens-Query
bleibt trotzdem mandantenbegrenzt (#119) - ohne Datenbank geprueft in
tests/unit/test_urlaubskonto_kollision.py.
"""
from uuid import UUID

import pytest

from app.core.limiter import limiter
from tests.integration.db_support import OTHER_TENANT_ID, TENANT_ID, USER_ID
from tests.integration.wave11_support import person_anlegen, run

KOLONNE_ID = UUID("bbbbbbbb-0000-4000-8000-000000000001")
KOLLEGE_ID = UUID("bbbbbbbb-0000-4000-8000-000000000002")
FREMDER_ID = UUID("bbbbbbbb-0000-4000-8000-000000000003")
ANTRAG_KOLLEGE_ID = UUID("bbbbbbbb-0000-4000-8000-000000000004")
ANTRAG_FREMDER_ID = UUID("bbbbbbbb-0000-4000-8000-000000000005")
ANTRAG_EIGEN_ID = UUID("bbbbbbbb-0000-4000-8000-000000000006")
VERTRETERIN_ID = UUID("bbbbbbbb-0000-4000-8000-000000000007")
ANTRAG_VERTRETERIN_ID = UUID("bbbbbbbb-0000-4000-8000-000000000008")
ZEITRAUM = "?von=2026-07-06&bis=2026-07-10"

NAME_OHNE_STAMMSATZ = "Person nicht im Mandant"

# Kollege Heim belongs to the own tenant; the other tenant's person is not
# part of the crew circle and is not listed at all.
ERWARTETE_NAMEN = {str(KOLLEGE_ID): "Kollege Heim"}


def szenario_anlegen() -> None:
    """Kolonne mit Antragsteller, Kollegen und der fremden Person; je ein
    genehmigter Urlaub des Kollegen und der fremden Person, dazu der
    offene eigene Antrag."""
    run(
        "INSERT INTO kolonnen (id, tenant_id, name) VALUES (%s, %s, 'Kolonne Sued')",
        [(str(KOLONNE_ID), str(TENANT_ID))],
    )
    person_anlegen(KOLLEGE_ID, tenant=TENANT_ID, email="test.kollege@testbetrieb.de", name="Kollege Heim")
    person_anlegen(
        FREMDER_ID,
        tenant=OTHER_TENANT_ID,
        email="test.fremd@testbetrieb.de",
        name="Fremdname Gast",
    )
    run(
        "INSERT INTO kolonne_mitglied (tenant_id, kolonne_id, user_id) VALUES (%s, %s, %s)",
        [
            (str(TENANT_ID), str(KOLONNE_ID), str(user))
            for user in (USER_ID, KOLLEGE_ID, FREMDER_ID)
        ],
    )
    run(
        "INSERT INTO antrag (id, tenant_id, user_id, typ, status, von_datum, bis_datum)"
        " VALUES (%s, %s, %s, 'urlaub', %s, %s, %s)",
        [
            (str(ANTRAG_KOLLEGE_ID), str(TENANT_ID), str(KOLLEGE_ID), "genehmigt", "2026-07-08", "2026-07-09"),
            (str(ANTRAG_FREMDER_ID), str(TENANT_ID), str(FREMDER_ID), "genehmigt", "2026-07-08", "2026-07-10"),
            (str(ANTRAG_EIGEN_ID), str(TENANT_ID), str(USER_ID), "offen", "2026-07-06", "2026-07-10"),
        ],
    )


def _namen(eintraege: list) -> dict:
    return {eintrag["user_id"]: eintrag["name"] for eintrag in eintraege}


@pytest.mark.integration
def test_fremde_person_zaehlt_nicht(client, auth_headers):
    szenario_anlegen()

    response = client.get(f"/api/v1/urlaubskonten/kollisionen{ZEITRAUM}", headers=auth_headers)

    assert response.status_code == 200
    assert _namen(response.json()) == ERWARTETE_NAMEN
    assert str(FREMDER_ID) not in response.text
    assert "Fremdname Gast" not in response.text


@pytest.mark.integration
def test_kontext_ohne_fremde_person(client, auth_headers_admin):
    szenario_anlegen()

    response = client.get(f"/api/v1/antraege/{ANTRAG_EIGEN_ID}/kontext", headers=auth_headers_admin)

    assert response.status_code == 200
    assert _namen(response.json()["kollisionen"]) == ERWARTETE_NAMEN
    assert str(FREMDER_ID) not in response.text
    assert "Fremdname Gast" not in response.text


# --- #215: Vertreter aus dem Urlaubskonto, mit und ohne Kolonne ---

JAHR = 2031
KONTEN = "/api/v1/urlaubskonten"
ZEITRAUM_VERTRETERIN = {"von": "2031-03-17", "bis": "2031-03-21"}
VERTRETER_WARNUNG = "Eingetragener Vertreter ist im Zeitraum bereits abwesend."


@pytest.fixture(autouse=True)
def _limiter_leeren():
    limiter.reset()


def szenario_mit_vertreterin(*, mit_kolonne: bool = True) -> None:
    """Kollege Heim ist das einzige weitere Mitglied der Kolonne des
    Antragstellers; Erika Vertretung, die Vertreterin im Urlaubskonto,
    steht in keiner. Beide haben im Zeitraum genehmigten Urlaub."""
    person_anlegen(KOLLEGE_ID, tenant=TENANT_ID, email="test.kollege@testbetrieb.de", name="Kollege Heim")
    person_anlegen(
        VERTRETERIN_ID,
        tenant=TENANT_ID,
        email="test.vertretung@testbetrieb.de",
        name="Erika Vertretung",
    )
    if mit_kolonne:
        run(
            "INSERT INTO kolonnen (id, tenant_id, name) VALUES (%s, %s, 'Kolonne Nord')",
            [(str(KOLONNE_ID), str(TENANT_ID))],
        )
        run(
            "INSERT INTO kolonne_mitglied (tenant_id, kolonne_id, user_id) VALUES (%s, %s, %s)",
            [(str(TENANT_ID), str(KOLONNE_ID), str(user)) for user in (USER_ID, KOLLEGE_ID)],
        )
    _urlaub_genehmigt(ANTRAG_KOLLEGE_ID, KOLLEGE_ID, "2031-03-18", "2031-03-19")
    _urlaub_genehmigt(ANTRAG_VERTRETERIN_ID, VERTRETERIN_ID, "2031-03-19", "2031-03-21")


def _urlaub_genehmigt(antrag_id: UUID, user_id: UUID, von: str, bis: str) -> None:
    run(
        "INSERT INTO antrag (id, tenant_id, user_id, typ, status, von_datum, bis_datum)"
        " VALUES (%s, %s, %s, 'urlaub', 'genehmigt', %s, %s)",
        [(str(antrag_id), str(TENANT_ID), str(user_id), von, bis)],
    )


def _konto_mit_vertreterin(client, auth_headers_admin) -> str:
    """Die Verwaltung traegt die Vertreterin ins Urlaubskonto des Antragstellers ein."""
    anlage = client.post(
        KONTEN,
        headers=auth_headers_admin,
        json={
            "user_id": str(USER_ID),
            "jahr": JAHR,
            "jahresanspruch_tage": 30,
            "vertreter_id": str(VERTRETERIN_ID),
        },
    )
    assert anlage.status_code == 201, anlage.text
    return anlage.json()["konto"]["id"]


def _kollisionen(client, auth_headers) -> list:
    response = client.get(
        f"{KONTEN}/kollisionen", headers=auth_headers, params=ZEITRAUM_VERTRETERIN
    )
    assert response.status_code == 200, response.text
    return [(k["name"], k["ist_vertreter"]) for k in response.json()]


@pytest.mark.integration
def test_vertreter_ausserhalb_der_kolonne(client, auth_headers, auth_headers_admin):
    szenario_mit_vertreterin()
    _konto_mit_vertreterin(client, auth_headers_admin)

    # Die Vertreterin steht zuerst, obwohl ihr Urlaub spaeter beginnt.
    assert _kollisionen(client, auth_headers) == [
        ("Erika Vertretung", True),
        ("Kollege Heim", False),
    ]

    # Kontrolle - der bisherige Weg: als Mitglied der Kolonne aendert sich nichts.
    run(
        "INSERT INTO kolonne_mitglied (tenant_id, kolonne_id, user_id) VALUES (%s, %s, %s)",
        [(str(TENANT_ID), str(KOLONNE_ID), str(VERTRETERIN_ID))],
    )
    assert _kollisionen(client, auth_headers) == [
        ("Erika Vertretung", True),
        ("Kollege Heim", False),
    ]


@pytest.mark.integration
def test_vertreter_ohne_eigene_kolonne(client, auth_headers, auth_headers_admin):
    szenario_mit_vertreterin(mit_kolonne=False)
    _konto_mit_vertreterin(client, auth_headers_admin)

    assert _kollisionen(client, auth_headers) == [("Erika Vertretung", True)]


@pytest.mark.integration
def test_kontext_warnt_vor_dem_vertreter(client, auth_headers, auth_headers_admin):
    szenario_mit_vertreterin()
    _konto_mit_vertreterin(client, auth_headers_admin)
    antrag = client.post(
        "/api/v1/antraege",
        headers=auth_headers,
        json={
            "typ": "urlaub",
            "grund": "Urlaub mit Vertretung",
            "von_datum": ZEITRAUM_VERTRETERIN["von"],
            "bis_datum": ZEITRAUM_VERTRETERIN["bis"],
        },
    )
    assert antrag.status_code == 201, antrag.text

    response = client.get(f"/api/v1/antraege/{antrag.json()['id']}/kontext", headers=auth_headers_admin)

    assert response.status_code == 200, response.text
    assert [(k["name"], k["ist_vertreter"]) for k in response.json()["kollisionen"]] == [
        ("Erika Vertretung", True),
        ("Kollege Heim", False),
    ]
    assert VERTRETER_WARNUNG in response.json()["warnungen"]


@pytest.mark.integration
def test_ohne_vertreter_im_konto(client, auth_headers, auth_headers_admin):
    """Der Eintrag kommt aus dem Konto: ohne ihn ist die Nicht-Kolonnin nicht zu finden."""
    szenario_mit_vertreterin()
    konto_id = _konto_mit_vertreterin(client, auth_headers_admin)
    entfernt = client.patch(f"{KONTEN}/{konto_id}", headers=auth_headers_admin, json={"vertreter_id": None})
    assert entfernt.status_code == 200, entfernt.text

    assert _kollisionen(client, auth_headers) == [("Kollege Heim", False)]


@pytest.mark.integration
def test_fremdvertreter_wird_nicht_benannt(client, auth_headers, auth_headers_admin):
    """Altdaten mit Vertreterin im anderen Mandanten: ihr Name bleibt dort."""
    szenario_mit_vertreterin(mit_kolonne=False)
    person_anlegen(
        FREMDER_ID,
        tenant=OTHER_TENANT_ID,
        email="test.fremd@testbetrieb.de",
        name="Fremdname Gast",
    )
    # Das Konto steht direkt in der Tabelle: die Route lehnt fremde Vertreter ab (#118).
    run(
        "INSERT INTO urlaubskonten (tenant_id, user_id, jahr, jahresanspruch_tage,"
        " vertreter_id, verfallen_am) VALUES (%s, %s, %s, 30, %s, '2032-03-31')",
        [(str(TENANT_ID), str(USER_ID), JAHR, str(FREMDER_ID))],
    )
    run(
        "UPDATE antrag SET user_id = %s WHERE id = %s",
        [(str(FREMDER_ID), str(ANTRAG_VERTRETERIN_ID))],
    )

    response = client.get(
        f"{KONTEN}/kollisionen", headers=auth_headers, params=ZEITRAUM_VERTRETERIN
    )

    assert response.status_code == 200, response.text
    assert [(k["user_id"], k["name"]) for k in response.json()] == [
        (str(FREMDER_ID), NAME_OHNE_STAMMSATZ)
    ]

    # The approval panel reads the same list (#214): the reason there as well.
    antrag = client.post(
        "/api/v1/antraege",
        headers=auth_headers,
        json={
            "typ": "urlaub",
            "grund": "Urlaub mit Vertretung",
            "von_datum": ZEITRAUM_VERTRETERIN["von"],
            "bis_datum": ZEITRAUM_VERTRETERIN["bis"],
        },
    )
    assert antrag.status_code == 201, antrag.text

    kontext = client.get(f"/api/v1/antraege/{antrag.json()['id']}/kontext", headers=auth_headers_admin)

    assert kontext.status_code == 200, kontext.text
    assert [(k["user_id"], k["name"]) for k in kontext.json()["kollisionen"]] == [
        (str(FREMDER_ID), NAME_OHNE_STAMMSATZ)
    ]
    assert VERTRETER_WARNUNG in kontext.json()["warnungen"]
    assert "Fremdname Gast" not in kontext.text
