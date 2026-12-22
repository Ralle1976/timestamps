"""Employee references in write routes must belong to the caller's tenant.

Gate S of #118: four sibling routes of /urlaubskonten took the id of an
employee from the body without a tenant check. A foreign id was written with
201 (at /schichtplan/tausche the original shift was storniert for it), an
unknown or nil id answered 500 and /zeitmodelle a misleading 400. Real
Postgres only; CI does not run this directory.
"""
import uuid

import pytest

from app.core.limiter import limiter
from tests.integration.db_support import OTHER_TENANT_ID, OTHER_USER_ID, USER_ID, connect

pytestmark = pytest.mark.integration

API = "/api/v1"
MELDUNG = "Mitarbeiter nicht gefunden"
NIL = uuid.UUID(int=0)
FREMDE_PERSON = uuid.uuid4()  # employee of the other tenant
ROUTES = ["antrag", "zuordnung", "tausch", "zuweisung"]
KENNUNGEN = pytest.mark.parametrize(
    "kennung", [FREMDE_PERSON, uuid.uuid4(), NIL], ids=["fremd", "unbekannt", "nil"]
)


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
    """Everything the four routes write: rows, storno flags and audit entries."""
    return dict(
        _sql(
            "SELECT 'antrag', count(*) FROM antrag"
            " UNION ALL SELECT 'zuordnung', count(*) FROM schicht_zuordnungen"
            " UNION ALL SELECT 'storniert', count(*) FROM schicht_zuordnungen"
            "  WHERE is_storniert"
            " UNION ALL SELECT 'zuweisung', count(*) FROM mitarbeiter_zeitmodelle"
            " UNION ALL SELECT 'audit', count(*) FROM audit_log",
            zeilen=True,
        )
    )


def _antrag(client, kopf, uid, ids):
    return client.post(
        f"{API}/antraege",
        headers=kopf,
        json={
            "typ": "urlaub",
            "von_datum": "2031-03-02",
            "bis_datum": "2031-03-06",
            "grund": "Gate S",
            "mitarbeiter_id": str(uid),
        },
    )


def _zuordnung(client, kopf, uid, ids, datum="2031-03-02"):
    return client.post(
        f"{API}/schichtplan/zuordnungen",
        headers=kopf,
        json={
            "user_id": str(uid),
            "datum": datum,
            "schicht_definition_id": str(ids["definition_id"]),
            "grund": "Gate S",
            "force": True,
        },
    )


def _tausch(client, kopf, uid, ids):
    return client.post(
        f"{API}/schichtplan/tausche",
        headers=kopf,
        json={
            "zuordnung_id": str(ids["original_id"]),
            "neuer_user_id": str(uid),
            "grund": "Gate S",
            "force": True,
        },
    )


def _zuweisung(client, kopf, uid, ids):
    return client.post(
        f"{API}/zeitmodelle/{ids['modell_id']}/zuweisungen",
        headers=kopf,
        json={"mitarbeiter_id": str(uid), "gueltig_von": "2031-01-01", "grund": "Gate S"},
    )


AUFRUFE = {"antrag": _antrag, "zuordnung": _zuordnung, "tausch": _tausch, "zuweisung": _zuweisung}


@pytest.fixture
def vorlage(client, auth_headers_admin):
    """A shift definition and a time model of the tenant plus an employee of the other tenant."""
    kopf = auth_headers_admin
    definition = client.post(
        f"{API}/schichtplan/definitionen",
        headers=kopf,
        json={
            "code": "GS-FRUEH",
            "name": "Frueh Gate S",
            "schichtart": "frueh",
            "start_zeit": "06:00:00",
            "ende_zeit": "14:00:00",
        },
    )
    assert definition.status_code == 201, definition.text
    modell = client.post(
        f"{API}/zeitmodelle",
        headers=kopf,
        json={
            "name": "Gate S 40h",
            "typ": "woche",
            "konfiguration": {"soll_wochenstunden": "40", "arbeitstage": ["mo"]},
        },
    )
    assert modell.status_code == 201, modell.text
    _sql(
        "INSERT INTO mitarbeiter (id, tenant_id, auth_user_id, email, name, rolle,"
        " erfasst_eigene_zeit, is_active) VALUES"
        " (%s, %s, %s, 'fremd.person@testbetrieb.de', 'Fremde Person', 'mitarbeiter', true, true)",
        (FREMDE_PERSON, OTHER_TENANT_ID, FREMDE_PERSON),
    )
    return kopf, {"definition_id": definition.json()["id"], "modell_id": modell.json()["id"]}


def _original(client, kopf, ids):
    """A swap needs an existing shift of the tenant that is about to change owner."""
    antwort = _zuordnung(client, kopf, USER_ID, ids, datum="2031-03-03")
    assert antwort.status_code == 201, antwort.text
    return antwort.json()["id"]


@KENNUNGEN
@pytest.mark.parametrize("route", ROUTES)
def test_lehnen_ab_ohne_spur(client, vorlage, route, kennung):
    kopf, ids = vorlage
    if route == "tausch":
        ids["original_id"] = _original(client, kopf, ids)
    vorher = _stand()

    antwort = AUFRUFE[route](client, kopf, kennung, ids)

    assert antwort.status_code == 404, antwort.text
    assert antwort.json()["detail"] == MELDUNG
    assert _stand() == vorher


@pytest.mark.parametrize("route", ROUTES)
def test_eigener_mitarbeiter_201(client, vorlage, route):
    kopf, ids = vorlage
    if route == "tausch":
        ids["original_id"] = _original(client, kopf, ids)
    if route == "antrag":
        # Ohne Urlaubskonto lehnt die Kontingentpruefung den Urlaub ab (#114)
        konto = client.post(
            f"{API}/urlaubskonten",
            headers=kopf,
            json={"user_id": str(OTHER_USER_ID), "jahr": 2031, "jahresanspruch_tage": 30},
        )
        assert konto.status_code == 201, konto.text

    antwort = AUFRUFE[route](client, kopf, OTHER_USER_ID, ids)

    assert antwort.status_code == 201, antwort.text
