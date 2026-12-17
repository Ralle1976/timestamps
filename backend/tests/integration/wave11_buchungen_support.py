"""Buchungen des Wunschberichts in den Wave-11-Integrationstests."""
from datetime import date
from uuid import UUID

from tests.integration.db_support import OTHER_TENANT_ID, TENANT_ID, USER_ID
from tests.integration.ms3_support import lokal
from tests.integration.wave11_support import FREMD_PERSON_ID, MAERZ, fremde_person_anlegen, run

AUFTRAG_ID = UUID("aaaaaaaa-0000-4000-8000-000000000001")
FREMD_AUFTRAG_ID = UUID("aaaaaaaa-0000-4000-8000-000000000002")
KOLONNE_ID = UUID("aaaaaaaa-0000-4000-8000-000000000003")
WUNSCHBERICHT = "/api/v1/analytics/wunschbericht"


def buchungen_anlegen(unproduktiv_grund: str | None = None) -> None:
    """Vier Buchungen am Auftrag Bruecke Mitte (eine storniert), eine im Fremdmandanten.

    unproduktiv_grund macht die erste Buchung unproduktiv und nennt den Grund.
    """
    fremde_person_anlegen()
    run(
        "INSERT INTO auftraege (id, tenant_id, name, nummer, kunde) VALUES (%s, %s, 'Brücke Mitte', 'B-100', 'Stadtwerke')",
        [(str(AUFTRAG_ID), str(TENANT_ID))],
    )
    run(
        "INSERT INTO auftraege (id, tenant_id, name, nummer, kunde) VALUES (%s, %s, 'Fremdbrücke', 'F-1', 'Anderer Mandant')",
        [(str(FREMD_AUFTRAG_ID), str(OTHER_TENANT_ID))],
    )
    run(
        "INSERT INTO kolonnen (id, tenant_id, name) VALUES (%s, %s, 'Kolonne Nord')",
        [(str(KOLONNE_ID), str(TENANT_ID))],
    )
    _buchung(date(2026, 3, 10), (7, 0), (15, 30), kolonne=KOLONNE_ID, unproduktiv_grund=unproduktiv_grund)
    _buchung(date(2026, 3, 12), (8, 0), (16, 30))
    _buchung(date(2026, 3, 13), (8, 0), (10, 0))
    _buchung(date(2026, 3, 14), (8, 0), (17, 0), storniert=True)
    _buchung(
        date(2026, 3, 10), (8, 0), (16, 0),
        user=FREMD_PERSON_ID, tenant=OTHER_TENANT_ID, auftrag=FREMD_AUFTRAG_ID,
    )


def _buchung(tag: date, start: tuple, ende: tuple, **optionen) -> None:
    werte = {
        "user": USER_ID,
        "tenant": TENANT_ID,
        "auftrag": AUFTRAG_ID,
        "kolonne": None,
        "storniert": False,
        "unproduktiv_grund": None,
        **optionen,
    }
    run(
        """
        INSERT INTO zeiteintrag_leistungen (
            tenant_id, user_id, auftrag_id, kolonne_id, start_zeit, end_zeit, is_storniert,
            ist_produktiv, unproduktiv_grund
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        [
            (
                str(werte["tenant"]),
                str(werte["user"]),
                str(werte["auftrag"]),
                str(werte["kolonne"]) if werte["kolonne"] else None,
                lokal(tag, *start),
                lokal(tag, *ende),
                werte["storniert"],
                werte["unproduktiv_grund"] is None,
                werte["unproduktiv_grund"],
            )
        ],
    )


def bericht(client, headers: dict, **spec) -> dict:
    """POST /analytics/wunschbericht ueber Maerz 2026; erwartet 200."""
    res = client.post(WUNSCHBERICHT, json={**MAERZ, **spec}, headers=headers)
    assert res.status_code == 200, res.text
    return res.json()
