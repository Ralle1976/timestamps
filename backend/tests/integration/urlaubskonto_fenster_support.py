"""Helpers of the issue #117 integration tests: accounts over the real route,
the employee master and the account audit (raw SQL as the table owner)."""
from datetime import date

from tests.integration.db_support import connect

KONTEN = "/api/v1/urlaubskonten"


def heute() -> str:
    """Today's date of the process that runs the app under test, read per call.

    The app is driven in-process and reads date.today() itself, so both see the
    same clock. A run that crosses local midnight must not compare against a
    day that was bound when the test modules were imported.
    """
    return date.today().isoformat()


def dieses_jahr() -> int:
    """The current year, read per call (same reason as heute())."""
    return date.today().year


def konto_anlegen(client, headers, user_id, jahr=None, **fenster):
    """Account with 30 days of entitlement; the window fields are optional."""
    antwort = client.post(
        KONTEN,
        headers=headers,
        json={
            "user_id": str(user_id),
            "jahr": dieses_jahr() if jahr is None else jahr,
            "jahresanspruch_tage": 30,
            **fenster,
        },
    )
    assert antwort.status_code == 201, antwort.text
    return antwort.json()["konto"]


def konten_nach_person(client, headers, jahr=None):
    antwort = client.get(KONTEN, headers=headers, params={"jahr": dieses_jahr() if jahr is None else jahr})
    assert antwort.status_code == 200, antwort.text
    return {zeile["konto"]["user_id"]: zeile for zeile in antwort.json()}


def fenster(zeile):
    """Ein-/Austritt of an account row as a pair, for short assertions."""
    return (zeile["konto"]["eintrittsdatum"], zeile["konto"]["austrittsdatum"])


def stammsatz_speichern(client, headers, user_id, **felder):
    antwort = client.patch(f"/api/v1/mitarbeiter/{user_id}", headers=headers, json=felder)
    assert antwort.status_code == 200, antwort.text
    return antwort.json()


def konto_audit(entitaet_id):
    """Update rows of the account audit, oldest first (raw SQL as the table owner)."""
    conn = connect()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT aktion, alt_wert, neuer_wert FROM audit_log"
                " WHERE entitaet_typ = 'urlaubskonto' AND entitaet_id = %s"
                " AND aktion = 'urlaubskonto_update'"
                " ORDER BY timestamp",
                (str(entitaet_id),),
            )
            return cur.fetchall()
    finally:
        conn.close()


def anteilig(zeile):
    return zeile["stand"]["anspruch_anteilig_tage"]
