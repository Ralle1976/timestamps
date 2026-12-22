"""The crew of an employee on the Stammblatt (issue #235): tenant check and
crew move on POST and PATCH /mitarbeiter.

`POST /mitarbeiter` wrote `kolonne_id` unchecked into the new row: the crew of
another tenant was rejected (422) only because its id passed the global foreign
key, an unknown or the nil id failed at flush (500, raw database text). A move
to another crew on `PATCH` added a second main membership and failed on
uq_kolonne_mitglied_haupt (500). Real Postgres only; CI does not run this
directory.
"""
import uuid

import pytest

from app.core.limiter import limiter
from tests.integration.db_support import OTHER_TENANT_ID, connect

pytestmark = pytest.mark.integration

API = "/api/v1"
MELDUNG = "Kolonne gehoert nicht zum eigenen Mandanten"
NIL = uuid.UUID(int=0)
KENNUNGEN = pytest.mark.parametrize("kennung", [uuid.uuid4(), NIL], ids=["unbekannt", "nil"])


@pytest.fixture(autouse=True)
def _limiter_leeren():
    limiter.reset()


def _sql(anweisung, werte=(), *, zeilen=False):
    """Runs a statement as the table owner, outside the app's session."""
    conn = connect()
    try:
        conn.autocommit = True
        with conn.cursor() as cur:
            cur.execute(anweisung, tuple(str(w) for w in werte))
            return cur.fetchall() if zeilen else None
    finally:
        conn.close()


def _stand():
    """Everything the two routes write: rows, memberships, history, audit."""
    return dict(
        _sql(
            "SELECT 'mitarbeiter', count(*) FROM mitarbeiter"
            " UNION ALL SELECT 'mitglied', count(*) FROM kolonne_mitglied"
            " UNION ALL SELECT 'historie', count(*) FROM mitarbeiter_historie"
            " UNION ALL SELECT 'audit', count(*) FROM audit_log"
            " UNION ALL SELECT 'aenderung', count(*) FROM audit_change_history",
            zeilen=True,
        )
    )


def _mitgliedschaften(person):
    """Crew and main flag of every membership of the employee."""
    return _sql(
        "SELECT kolonne_id, ist_haupt FROM kolonne_mitglied WHERE user_id = %s",
        (person,),
        zeilen=True,
    )


def _kolonne(client, kopf, name):
    antwort = client.post(f"{API}/kolonnen", headers=kopf, json={"name": name})
    assert antwort.status_code == 201, antwort.text
    return uuid.UUID(antwort.json()["id"])


def _anlage(client, kopf, kolonne_id, name="Nora Neu"):
    vorname, nachname = name.split()
    return client.post(
        f"{API}/mitarbeiter",
        headers=kopf,
        json={
            "vorname": vorname,
            "nachname": nachname,
            "email": f"{vorname.lower()}.{nachname.lower()}@testbetrieb.de",
            "password": "Gate-S-235-gutes-Passwort",
            "rolle": "mitarbeiter",
            "kolonne_id": str(kolonne_id) if kolonne_id is not None else None,
        },
    )


def _wechsel(client, kopf, person, kolonne_id):
    return client.patch(
        f"{API}/mitarbeiter/{person}", headers=kopf, json={"kolonne_id": str(kolonne_id)}
    )


@pytest.fixture
def fremde_kolonne():
    """A crew of the other tenant: its id exists, so the foreign key passes."""
    kennung = uuid.uuid4()
    _sql(
        "INSERT INTO kolonnen (id, tenant_id, name) VALUES (%s, %s, 'Fremde Kolonne')",
        (kennung, OTHER_TENANT_ID),
    )
    return kennung


@KENNUNGEN
def test_anlage_lehnt_ab_ohne_spur(client, auth_headers_admin, kennung):
    vorher = _stand()

    antwort = _anlage(client, auth_headers_admin, kennung)

    assert antwort.status_code == 422, antwort.text
    assert antwort.json()["detail"] == MELDUNG
    assert _stand() == vorher


def test_fremde_kolonne_422(client, auth_headers_admin, fremde_kolonne):
    vorher = _stand()

    antwort = _anlage(client, auth_headers_admin, fremde_kolonne)

    assert antwort.status_code == 422, antwort.text
    assert antwort.json()["detail"] == MELDUNG
    assert _stand() == vorher


def test_workflow_anlage_und_wechsel(client, auth_headers_admin, fremde_kolonne):
    """Create in a crew, find it in the list, keep it on every rejected move, move it."""
    erste = _kolonne(client, auth_headers_admin, "Erste Kolonne")
    zweite = _kolonne(client, auth_headers_admin, "Zweite Kolonne")
    vorher = _stand()

    angelegt = _anlage(client, auth_headers_admin, erste)
    assert angelegt.status_code == 201, angelegt.text
    person = angelegt.json()["id"]
    assert angelegt.json()["kolonne_id"] == str(erste)

    liste = client.get(f"{API}/mitarbeiter", headers=auth_headers_admin).json()
    assert next(m for m in liste if m["id"] == person)["kolonne_id"] == str(erste)
    assert _mitgliedschaften(person) == [(str(erste), True)]
    # one employee: its row, the membership, the entry in both histories, the audit entry
    nachher = _stand()
    assert {name: nachher[name] - vorher[name] for name in nachher} == {
        "mitarbeiter": 1,
        "mitglied": 1,
        "historie": 1,
        "audit": 1,
        "aenderung": 1,
    }

    for kennung in (uuid.uuid4(), NIL, fremde_kolonne):
        vorher = _stand()
        antwort = _wechsel(client, auth_headers_admin, person, kennung)
        assert antwort.status_code == 422, antwort.text
        assert antwort.json()["detail"] == MELDUNG
        assert _stand() == vorher
    assert _mitgliedschaften(person) == [(str(erste), True)]

    verschoben = _wechsel(client, auth_headers_admin, person, zweite)
    assert verschoben.status_code == 200, verschoben.text
    assert verschoben.json()["kolonne_id"] == str(zweite)
    assert _sql("SELECT kolonne_id FROM mitarbeiter WHERE id = %s", (person,), zeilen=True) == [
        (str(zweite),)
    ]
    # the membership moved along: one row, in the new crew
    assert _mitgliedschaften(person) == [(str(zweite), True)]

    # naming the crew the employee is already in leaves everything as it is
    wieder = _wechsel(client, auth_headers_admin, person, zweite)
    assert wieder.status_code == 200, wieder.text
    assert _mitgliedschaften(person) == [(str(zweite), True)]


def test_altbestand_ohne_mitgliedszeile(client, auth_headers_admin):
    """A crew set before the memberships existed has no row; a move still works."""
    erste = _kolonne(client, auth_headers_admin, "Erste Kolonne")
    zweite = _kolonne(client, auth_headers_admin, "Zweite Kolonne")
    person = _anlage(client, auth_headers_admin, erste).json()["id"]
    _sql("DELETE FROM kolonne_mitglied WHERE user_id = %s", (person,))

    antwort = _wechsel(client, auth_headers_admin, person, zweite)

    assert antwort.status_code == 200, antwort.text
    assert _mitgliedschaften(person) == [(str(zweite), True)]


def test_ohne_recht_403(client, auth_headers, fremde_kolonne):
    """A plain employee may not create accounts, whatever crew they name."""
    for kennung in (fremde_kolonne, uuid.uuid4()):
        antwort = _anlage(client, auth_headers, kennung, name="Otto Normal")
        assert antwort.status_code == 403, antwort.text
