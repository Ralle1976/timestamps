"""References in two write routes must belong to the caller's tenant.

Gate S of #235: `POST /schichtplan/gruppen` took the crew from the body
without a tenant check, `POST /zeiterfassung/kolonne-stempeln` the order. A
foreign id was stored (201 and 200), an unknown or the nil id failed at flush
(500, raw database text). Real Postgres only; CI does not run this directory.
"""
import uuid
from datetime import date
from types import SimpleNamespace

import pytest

from app.core.limiter import limiter
from tests.integration.db_support import OTHER_TENANT_ID, TENANT_ID, USER_ID, connect

pytestmark = pytest.mark.integration

API = "/api/v1"
NIL = uuid.UUID(int=0)
KENNUNGEN = pytest.mark.parametrize("kennung", ["fremd", "unbekannt", "nil"])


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
    """Everything the two routes write: groups, time entries and audit entries."""
    return dict(
        _sql(
            "SELECT 'gruppen', count(*) FROM schicht_gruppen"
            " UNION ALL SELECT 'stempel', count(*) FROM zeiteintrag"
            " UNION ALL SELECT 'audit', count(*) FROM audit_log",
            zeilen=True,
        )
    )


def _kennung(fremd, lage):
    return {"fremd": fremd, "unbekannt": uuid.uuid4(), "nil": NIL}[lage]


@pytest.fixture
def vorlage(client, auth_headers_admin):
    """A cycle of the tenant, a crew with one member, and a crew and an order
    of each tenant."""
    eigene = uuid.UUID(
        client.post(f"{API}/kolonnen", headers=auth_headers_admin, json={"name": "Gate S"}).json()[
            "id"
        ]
    )
    fremd, auftrag, fremder_auftrag, zyklus = (uuid.uuid4() for _ in range(4))
    _sql(
        "INSERT INTO kolonnen (id, tenant_id, name) VALUES (%s, %s, 'Fremde Kolonne')",
        (fremd, OTHER_TENANT_ID),
    )
    _sql(
        "INSERT INTO kolonne_mitglied (id, tenant_id, kolonne_id, user_id, rolle, ist_haupt)"
        " VALUES (%s, %s, %s, %s, 'mitglied', false)",
        (uuid.uuid4(), TENANT_ID, eigene, USER_ID),
    )
    _sql(
        "INSERT INTO schicht_zyklen (id, tenant_id, name, muster, zyklus_laenge, zyklus_startdatum)"
        " VALUES (%s, %s, 'Gate S', '2F-2FREI', 4, %s)",
        (zyklus, TENANT_ID, date(2026, 1, 5)),
    )
    for kennung, mandant in ((auftrag, TENANT_ID), (fremder_auftrag, OTHER_TENANT_ID)):
        _sql(
            "INSERT INTO auftraege (id, tenant_id, name) VALUES (%s, %s, 'Baustelle')",
            (kennung, mandant),
        )
    return SimpleNamespace(
        zyklus=zyklus, eigene=eigene, fremd=fremd, auftrag=auftrag, fremder_auftrag=fremder_auftrag
    )


def _gruppe(client, kopf, vorlage, kolonne_id):
    return client.post(
        f"{API}/schichtplan/gruppen",
        headers=kopf,
        json={"name": "Gruppe A", "zyklus_id": str(vorlage.zyklus), "kolonne_id": str(kolonne_id)},
    )


def _stempel(client, kopf, vorlage, auftrag_id):
    return client.post(
        f"{API}/zeiterfassung/kolonne-stempeln",
        headers=kopf,
        json={"kolonne_id": str(vorlage.eigene), "typ": "kommen", "auftrag_id": str(auftrag_id)},
    )


@KENNUNGEN
def test_gruppe_lehnt_ab_ohne_spur(client, auth_headers_admin, vorlage, kennung):
    vorher = _stand()

    antwort = _gruppe(client, auth_headers_admin, vorlage, _kennung(vorlage.fremd, kennung))

    assert antwort.status_code == 422, antwort.text
    assert antwort.json()["detail"] == "Kolonne gehoert nicht zum eigenen Mandanten"
    assert _stand() == vorher


def test_gruppe_mit_eigener_kolonne(client, auth_headers_admin, vorlage):
    antwort = _gruppe(client, auth_headers_admin, vorlage, vorlage.eigene)

    assert antwort.status_code == 201, antwort.text
    assert antwort.json()["kolonne_id"] == str(vorlage.eigene)


@KENNUNGEN
def test_stempel_lehnt_ab_ohne_spur(client, auth_headers_admin, vorlage, kennung):
    vorher = _stand()

    antwort = _stempel(client, auth_headers_admin, vorlage, _kennung(vorlage.fremder_auftrag, kennung))

    assert antwort.status_code == 422, antwort.text
    assert antwort.json()["detail"] == "Auftrag gehoert nicht zum eigenen Mandanten"
    assert _stand() == vorher


def test_stempel_mit_eigenem_auftrag(client, auth_headers_admin, vorlage):
    antwort = _stempel(client, auth_headers_admin, vorlage, vorlage.auftrag)

    assert antwort.status_code == 200, antwort.text
    assert antwort.json()["gebucht_anzahl"] == 1, antwort.text
    assert _sql(
        "SELECT auftrag_id, kolonne_id FROM zeiteintrag WHERE user_id = %s", (USER_ID,), zeilen=True
    ) == [(str(vorlage.auftrag), str(vorlage.eigene))]
