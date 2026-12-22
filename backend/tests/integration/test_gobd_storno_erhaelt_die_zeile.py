"""GoBD over the API: a storno keeps the row.

The three DELETE routes of the immutable ledgers are called against the real
database. Afterwards the row is still there, marked as stornoed with the
reason, and the audit log holds the entry. The route guard in
tests/security/test_gobd_storno_routen.py reads the handler source; this file
reads what the storno left in the tables.
"""
from datetime import date
from uuid import UUID

import pytest

from app.core.limiter import limiter
from tests.integration.db_support import ADMIN_ID, TENANT_ID, USER_ID, connect
from tests.integration.ms3_support import lokal
from tests.integration.wave11_support import run

API = "/api/v1"
GRUND = "Falsche Buchung am Terminal"
AUFTRAG_ID = UUID("bbbbbbbb-0000-4000-8000-000000000001")
BUCHUNG_ID = UUID("bbbbbbbb-0000-4000-8000-000000000002")
BERICHT_ID = UUID("bbbbbbbb-0000-4000-8000-000000000003")
UNFALL_ID = UUID("bbbbbbbb-0000-4000-8000-000000000004")
TAG = date(2026, 3, 10)


@pytest.fixture(autouse=True)
def _limits_zuruecksetzen():
    limiter.reset()


def _zeilen(sql: str, parameter=()) -> list[tuple]:
    """One read as the table owner, on a connection of its own."""
    conn = connect()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, parameter)
            return cur.fetchall()
    finally:
        conn.close()


def _auftrag_anlegen() -> None:
    run(
        "INSERT INTO auftraege (id, tenant_id, name, nummer, kunde) VALUES (%s, %s, 'Brücke Mitte', 'B-100', 'Stadtwerke')",
        [(str(AUFTRAG_ID), str(TENANT_ID))],
    )


def _storno(client, admin_token: str, pfad: str):
    return client.delete(f"{API}{pfad}", params={"grund": GRUND}, headers={"Authorization": f"Bearer {admin_token}"})


def test_zeitbuchung_bleibt_nach_dem_storno(client, admin_token):
    _auftrag_anlegen()
    run(
        """
        INSERT INTO zeiteintrag_leistungen
            (id, tenant_id, user_id, auftrag_id, start_zeit, end_zeit, is_storniert, ist_produktiv)
        VALUES (%s, %s, %s, %s, %s, %s, false, true)
        """,
        [(str(BUCHUNG_ID), str(TENANT_ID), str(USER_ID), str(AUFTRAG_ID), lokal(TAG, 7), lokal(TAG, 15, 30))],
    )

    antwort = _storno(client, admin_token, f"/zeitbuchungen/{BUCHUNG_ID}")

    assert antwort.status_code == 204, antwort.text
    assert _zeilen(
        "SELECT is_storniert, storno_grund, storniert_von::text, storniert_am IS NOT NULL "
        "FROM zeiteintrag_leistungen WHERE id = %s",
        (str(BUCHUNG_ID),),
    ) == [(True, GRUND, str(ADMIN_ID), True)]
    assert _zeilen(
        "SELECT aktion FROM audit_log WHERE entitaet_typ = 'zeitbuchung' AND entitaet_id = %s",
        (str(BUCHUNG_ID),),
    ) == [("storno_zeitbuchung",)]
    # A storno is not undone by a second one; the row stays as it is.
    assert _storno(client, admin_token, f"/zeitbuchungen/{BUCHUNG_ID}").status_code == 409


def test_regiebericht_bleibt_nach_dem_storno(client, admin_token):
    run(
        "INSERT INTO tenant_settings (tenant_id, aussendienst_pro_aktiv) VALUES (%s, true) "
        "ON CONFLICT (tenant_id) DO UPDATE SET aussendienst_pro_aktiv = EXCLUDED.aussendienst_pro_aktiv",
        [(str(TENANT_ID),)],
    )
    _auftrag_anlegen()
    run(
        "INSERT INTO regieberichte (id, tenant_id, auftrag_id, bericht_nummer, status, erstellt_von_user_id) "
        "VALUES (%s, %s, %s, 'RB-001', 'offen', %s)",
        [(str(BERICHT_ID), str(TENANT_ID), str(AUFTRAG_ID), str(USER_ID))],
    )

    antwort = _storno(client, admin_token, f"/aussendienst/regieberichte/{BERICHT_ID}")

    assert antwort.status_code == 204, antwort.text
    assert _zeilen(
        "SELECT status, storno_grund, storniert_am IS NOT NULL FROM regieberichte WHERE id = %s",
        (str(BERICHT_ID),),
    ) == [("storniert", GRUND, True)]
    assert _zeilen(
        "SELECT aktion FROM audit_log WHERE entitaet_typ = 'regiebericht' AND entitaet_id = %s",
        (str(BERICHT_ID),),
    ) == [("regiebericht_storniert",)]
    assert _storno(client, admin_token, f"/aussendienst/regieberichte/{BERICHT_ID}").status_code == 422


def test_arbeitsunfall_bleibt_nach_dem_storno(client, admin_token):
    run(
        """
        INSERT INTO arbeitsunfaelle
            (id, tenant_id, betroffener_name, unfall_nummer, ereignis_zeitpunkt, ort, unfallhergang,
             verletzungsart, toedlich, kenntnisnahme_am, meldefrist_bis, status)
        VALUES (%s, %s, 'Testperson', 'AU-001', %s, 'Baustelle', 'Sturz von der Leiter', 'Prellung',
                false, %s, %s, 'erfasst')
        """,
        [(str(UNFALL_ID), str(TENANT_ID), lokal(TAG, 9), TAG, TAG)],
    )

    antwort = _storno(client, admin_token, f"/arbeitsunfaelle/{UNFALL_ID}")

    assert antwort.status_code == 204, antwort.text
    assert _zeilen(
        "SELECT status, storno_grund, storniert_durch_user_id::text, storniert_am IS NOT NULL "
        "FROM arbeitsunfaelle WHERE id = %s",
        (str(UNFALL_ID),),
    ) == [("storniert", GRUND, str(ADMIN_ID), True)]
    assert _zeilen(
        "SELECT aktion FROM audit_log WHERE entitaet_typ = 'arbeitsunfall' AND entitaet_id = %s",
        (str(UNFALL_ID),),
    ) == [("arbeitsunfall_storniert",)]
    assert _storno(client, admin_token, f"/arbeitsunfaelle/{UNFALL_ID}").status_code == 409
