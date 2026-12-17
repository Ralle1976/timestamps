"""TimeStamps MS 4 - Integrationstests fuer die versionierten Saetze.

API-getrieben ueber /api/v1/saetze: Qualifikationen, die vier Satz-Typen,
die 409-Vertraege (satz_ueberschneidung per DB-Trigger,
vier_augen_erforderlich bei rueckwirkendem gueltig_von) und das
Zeitraum-Update einer bestehenden Version.
"""
from datetime import date, timedelta
from uuid import UUID

import pytest

# Rueckwirkend = gueltig_von < heute_berlin(); MORGEN ist auch dann noch
# zulaessig, wenn die Zeitzone dem Test einen Tag voraus ist.
HEUTE = date.today()
MORGEN = HEUTE + timedelta(days=1)
ENDE = HEUTE + timedelta(days=30)


@pytest.fixture
def admin_headers(admin_token: str):
    """Die Integration-Rolle 'admin' sitzt in der DB-Zeile, nicht im Token."""
    return {"Authorization": f"Bearer {admin_token}"}


@pytest.fixture
def qualifikation(client, admin_headers):
    """Eine frische Tarifgruppe fuer die Satz-Tests."""
    antwort = client.post(
        "/api/v1/saetze/qualifikationen",
        json={"name": "Maurer", "beschreibung": None, "is_active": True},
        headers=admin_headers,
    )
    assert antwort.status_code == 201, antwort.text
    return antwort.json()


def test_qualifikation_lebenszyklus(client, admin_headers):
    neu = client.post(
        "/api/v1/saetze/qualifikationen",
        json={"name": "Elektriker", "beschreibung": "Elektroinstallation"},
        headers=admin_headers,
    )
    assert neu.status_code == 201, neu.text
    body = neu.json()
    assert body["name"] == "Elektriker"
    assert body["is_active"] is True

    liste = client.get("/api/v1/saetze/qualifikationen", headers=admin_headers)
    assert liste.status_code == 200
    assert any(q["id"] == body["id"] for q in liste.json())

    aendern = client.put(
        f"/api/v1/saetze/qualifikationen/{body['id']}",
        json={"is_active": False},
        headers=admin_headers,
    )
    assert aendern.status_code == 200, aendern.text
    assert aendern.json()["is_active"] is False

    fehlt = client.put(
        "/api/v1/saetze/qualifikationen/00000000-0000-0000-0000-000000000001",
        json={"is_active": False},
        headers=admin_headers,
    )
    assert fehlt.status_code == 404

def test_qualifikation_satz_ueberschneidung(client, admin_headers, qualifikation):
    """Zweiter Satz ueber einem bestehenden Zeitraum: Trigger 23P01 -> 409."""
    basis = {
        "qualifikation_id": qualifikation["id"],
        "lohnsatz_eur": "20.00",
        "kostensatz_eur": None,
        "gueltig_von": MORGEN.isoformat(),
        "gueltig_bis": ENDE.isoformat(),
        "grund": "Tarifrunde 2026",
    }
    erster = client.post(
        "/api/v1/saetze/qualifikation-saetze", json=basis, headers=admin_headers
    )
    assert erster.status_code == 201, erster.text
    assert erster.json()["gueltig_bis"] == ENDE.isoformat()

    ueberlappend = client.post(
        "/api/v1/saetze/qualifikation-saetze",
        json={**basis, "lohnsatz_eur": "22.00", "gueltig_von": (HEUTE + timedelta(days=5)).isoformat()},
        headers=admin_headers,
    )
    assert ueberlappend.status_code == 409
    detail = ueberlappend.json()["detail"]
    assert detail["code"] == "satz_ueberschneidung"

    # Anschliessend an den belegten Zeitraum ist erlaubt (inklusive Grenzen).
    naechste = client.post(
        "/api/v1/saetze/qualifikation-saetze",
        json={
            **basis,
            "lohnsatz_eur": "22.00",
            "gueltig_von": (ENDE + timedelta(days=1)).isoformat(),
            "gueltig_bis": None,  # offene Version, nicht ENDE aus basis erben
        },
        headers=admin_headers,
    )
    assert naechste.status_code == 201, naechste.text

    versionen = client.get(
        f"/api/v1/saetze/qualifikation-saetze/{qualifikation['id']}",
        headers=admin_headers,
    )
    assert versionen.status_code == 200
    versionen_body = versionen.json()["versionen"]
    assert len(versionen_body) == 2
    assert versionen_body[0]["grund"] == "Tarifrunde 2026"


def test_rueckwirkender_satz_verlangt_vier_augen(client, admin_headers, qualifikation):
    """gueltig_von in der Vergangenheit geht nur durch das Vier-Augen-Verfahren."""
    rueck = client.post(
        "/api/v1/saetze/qualifikation-saetze",
        json={
            "qualifikation_id": qualifikation["id"],
            "lohnsatz_eur": "18.00",
            "kostensatz_eur": "14.00",
            "gueltig_von": (HEUTE - timedelta(days=1)).isoformat(),
            "gueltig_bis": None,
            "grund": "Korrektur vergangene Entlohnung",
        },
        headers=admin_headers,
    )
    assert rueck.status_code == 409, rueck.text
    detail = rueck.json()["detail"]
    assert detail["code"] == "vier_augen_erforderlich"

def test_stundensatz_und_satztypen(client, admin_headers, qualifikation):
    """Mitarbeiter-Stundensatz, Verrechnungs- und Zuschlagssatz anlegen + lesen."""
    stunde = client.post(
        "/api/v1/saetze/mitarbeiter-stundensaetze",
        json={
            "mitarbeiter_id": "12345678-1234-1234-1234-123456789012",
            "lohnsatz_eur": "19.50",
            "kostensatz_eur": "15.00",
            "gueltig_von": MORGEN.isoformat(),
            "gueltig_bis": None,
            "grund": "Neueinstellung",
        },
        headers=admin_headers,
    )
    assert stunde.status_code == 201, stunde.text
    satz_id = stunde.json()["id"]

    liste = client.get(
        "/api/v1/saetze/mitarbeiter-stundensaetze/12345678-1234-1234-1234-123456789012",
        headers=admin_headers,
    )
    assert liste.status_code == 200
    assert [s["id"] for s in liste.json()["versionen"]] == [satz_id]

    verrechnung = client.post(
        "/api/v1/saetze/verrechnungssaetze",
        json={
            "auftrag_id": None,
            "leistung": "Hausmeisterservice",
            "satz_eur": "42.50",
            "gueltig_von": MORGEN.isoformat(),
            "gueltig_bis": None,
            "grund": "Kalkulation 2026",
        },
        headers=admin_headers,
    )
    assert verrechnung.status_code == 201, verrechnung.text

    zuschlag = client.post(
        "/api/v1/saetze/zuschlagssaetze",
        json={
            "typ": "nacht",
            "qualifikation_id": None,
            "prozent": "25.00",
            "fix_eur": None,
            "gueltig_von": MORGEN.isoformat(),
            "gueltig_bis": None,
            "grund": "Tarifvertrag Nachtschicht",
        },
        headers=admin_headers,
    )
    assert zuschlag.status_code == 201, zuschlag.text

    # Genau eines von prozent/fix_eur - sonst lehnt das Schema ab.
    beide = client.post(
        "/api/v1/saetze/zuschlagssaetze",
        json={
            "typ": "zulage",
            "prozent": "5.00",
            "fix_eur": "1.00",
            "gueltig_von": MORGEN.isoformat(),
            "gueltig_bis": None,
            "grund": "Ungueltig",
        },
        headers=admin_headers,
    )
    assert beide.status_code == 422

    for pfad in (
        "/api/v1/saetze/verrechnungssaetze",
        "/api/v1/saetze/zuschlagssaetze",
    ):
        resp = client.get(pfad, headers=admin_headers)
        assert resp.status_code == 200
        assert resp.json()["versionen"], f"Liste {pfad} sollte gefuellt sein"


async def test_satz_anlage_schreibt_audit_snapshot(
    owner_db_connection, client, admin_headers
):
    """Regression: Decimal/date/UUID aus der ORM-Zeile machten den
    audit_log-Insert unserialisierbar - die Anlage endete in einem 500."""
    stunde = client.post(
        "/api/v1/saetze/mitarbeiter-stundensaetze",
        json={
            "mitarbeiter_id": "12345678-1234-1234-1234-123456789012",
            "lohnsatz_eur": "19.50",
            "kostensatz_eur": "15.00",
            "gueltig_von": MORGEN.isoformat(),
            "gueltig_bis": None,
            "grund": "Neueinstellung",
        },
        headers=admin_headers,
    )
    assert stunde.status_code == 201, stunde.text

    eintrag = await owner_db_connection.fetchrow(
        "SELECT neuer_wert FROM audit_log "
        "WHERE entitaet_typ = 'mitarbeiter_stundensatz' AND entitaet_id = $1",
        UUID(stunde.json()["id"]),
    )
    assert eintrag["neuer_wert"]["lohnsatz_eur"] == "19.50"
    assert eintrag["neuer_wert"]["gueltig_von"] == MORGEN.isoformat()
    assert eintrag["neuer_wert"]["mitarbeiter_id"] == "12345678-1234-1234-1234-123456789012"


def test_satz_zeitraum_update(client, admin_headers, qualifikation):
    """gueltig_bis nachtraeglich setzen (Version schliessen) mit Grund."""
    erst = client.post(
        "/api/v1/saetze/qualifikation-saetze",
        json={
            "qualifikation_id": qualifikation["id"],
            "lohnsatz_eur": "20.00",
            "gueltig_von": MORGEN.isoformat(),
            "gueltig_bis": None,
            "grund": "Offene Version",
        },
        headers=admin_headers,
    )
    assert erst.status_code == 201, erst.text
    satz_id = erst.json()["id"]

    schliessen = client.put(
        f"/api/v1/saetze/saetze/qualifikation_satz/{satz_id}",
        json={"gueltig_bis": (MORGEN + timedelta(days=10)).isoformat(),
              "grund": "Vorbereitung fuer Nachfolgeversion"},
        headers=admin_headers,
    )
    assert schliessen.status_code == 200, schliessen.text
    assert schliessen.json()["versionen"][0]["gueltig_bis"] == (
        MORGEN + timedelta(days=10)
    ).isoformat()

    # gueltig_bis vor gueltig_von ist kein gueltiger Zeitraum.
    falsch = client.put(
        f"/api/v1/saetze/saetze/qualifikation_satz/{satz_id}",
        json={"gueltig_bis": HEUTE.isoformat(), "grund": "Falsch"},
        headers=admin_headers,
    )
    assert falsch.status_code == 409

    unbekannt = client.put(
        "/api/v1/saetze/saetze/qualifikation_satz/00000000-0000-0000-0000-000000000002",
        json={"gueltig_bis": None, "grund": "Fehlt"},
        headers=admin_headers,
    )
    assert unbekannt.status_code == 404
