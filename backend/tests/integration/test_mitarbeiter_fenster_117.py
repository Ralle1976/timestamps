"""Exit, return and exit again on the employee master (issue #117): master
and Urlaubskonten describe the current employment each time. The rules
without a database are in tests/unit/test_mitarbeiter_fenster_117.py, the
window on the accounts in
tests/integration/test_urlaubskonto_fenster_117.py.
"""
from datetime import date, timedelta

import pytest

from tests.integration.db_support import OTHER_USER_ID, TENANT_ID, USER_ID, connect
from tests.integration.urlaubskonto_fenster_support import (
    anteilig,
    dieses_jahr,
    fenster,
    heute,
    konto_anlegen,
    konto_audit,
    konten_nach_person,
    stammsatz_speichern,
)


@pytest.mark.integration
def test_austritt_dann_wiedereintritt(client, auth_headers_admin):
    """Exit, return, exit again – each without a date."""
    # Entry on the first of the current month: never in the future, so the
    # exit below never lies before it (a future entry is refused with 422).
    heute_ = date.today()
    eintritt = date(heute_.year, heute_.month, 1).isoformat()
    konto_anlegen(client, auth_headers_admin, USER_ID)
    stammsatz_speichern(client, auth_headers_admin, USER_ID, eintrittsdatum=eintritt)

    # Leaving: the exit is today and the account ends there.
    stammsatz_speichern(client, auth_headers_admin, USER_ID, is_active=False)
    zeile = konten_nach_person(client, auth_headers_admin)[str(USER_ID)]
    assert fenster(zeile) == (eintritt, heute())
    assert zeile["konto"]["mitarbeiter_aktiv"] is False

    # Return: the current employment begins today, the old exit is gone.
    stamm = stammsatz_speichern(client, auth_headers_admin, USER_ID, is_active=True)
    assert (stamm["eintrittsdatum"], stamm["austrittsdatum"]) == (heute(), None)
    zeile = konten_nach_person(client, auth_headers_admin)[str(USER_ID)]
    assert zeile["konto"]["mitarbeiter_aktiv"] is True
    # Exit and return in one year: the account keeps its entry and is only opened.
    assert fenster(zeile) == (eintritt, None)
    assert anteilig(zeile) == 30 * (13 - heute_.month) / 12  # entry month to December

    # Leaving again: the account closes on today, not on the exit before the return.
    stamm = stammsatz_speichern(client, auth_headers_admin, USER_ID, is_active=False)
    assert stamm["austrittsdatum"] == heute()
    zeile = konten_nach_person(client, auth_headers_admin)[str(USER_ID)]
    assert fenster(zeile)[-1] == heute()
    assert zeile["konto"]["mitarbeiter_aktiv"] is False


@pytest.mark.integration
def test_wiedereintritt_oeffnet_diesjahr(client, auth_headers_admin):
    """Exit last year, return now: last year keeps its exit, this year starts
    on the day of return and is open until the end of the year."""
    konto_anlegen(client, auth_headers_admin, OTHER_USER_ID, jahr=dieses_jahr() - 1)
    konto_anlegen(client, auth_headers_admin, OTHER_USER_ID)
    stammsatz_speichern(
        client, auth_headers_admin, OTHER_USER_ID, eintrittsdatum=f"{dieses_jahr() - 1}-01-01"
    )
    stammsatz_speichern(
        client,
        auth_headers_admin,
        OTHER_USER_ID,
        is_active=False,
        austrittsdatum=f"{dieses_jahr() - 1}-11-30",
    )
    assert anteilig(konten_nach_person(client, auth_headers_admin, dieses_jahr() - 1)[str(OTHER_USER_ID)]) == 27.5
    assert anteilig(konten_nach_person(client, auth_headers_admin)[str(OTHER_USER_ID)]) == 0.0

    stamm = stammsatz_speichern(client, auth_headers_admin, OTHER_USER_ID, is_active=True)

    assert (stamm["eintrittsdatum"], stamm["austrittsdatum"]) == (heute(), None)
    vorjahr = konten_nach_person(client, auth_headers_admin, dieses_jahr() - 1)[str(OTHER_USER_ID)]
    assert fenster(vorjahr) == (f"{dieses_jahr() - 1}-01-01", f"{dieses_jahr() - 1}-11-30")
    assert anteilig(vorjahr) == 27.5
    dieses = konten_nach_person(client, auth_headers_admin)[str(OTHER_USER_ID)]
    assert fenster(dieses) == (heute(), None)
    volle_monate = sum(1 for m in range(1, 13) if date(dieses_jahr(), m, 1) >= date.today())
    assert anteilig(dieses) == 30 * volle_monate / 12


@pytest.mark.integration
def test_zweiter_austritt_nach_rueckkehr(client, auth_headers_admin):
    """Left last year, returned, leaves again without a date."""
    konto_anlegen(client, auth_headers_admin, USER_ID, jahr=dieses_jahr() - 1)
    konto_anlegen(client, auth_headers_admin, USER_ID)
    stammsatz_speichern(
        client,
        auth_headers_admin,
        USER_ID,
        eintrittsdatum=f"{dieses_jahr() - 1}-01-01",
        is_active=False,
        austrittsdatum=f"{dieses_jahr() - 1}-11-30",
    )
    stammsatz_speichern(client, auth_headers_admin, USER_ID, is_active=True)

    stamm = stammsatz_speichern(client, auth_headers_admin, USER_ID, is_active=False)

    assert stamm["austrittsdatum"] == heute()
    assert fenster(konten_nach_person(client, auth_headers_admin)[str(USER_ID)]) == (heute(), heute())
    assert fenster(konten_nach_person(client, auth_headers_admin, dieses_jahr() - 1)[str(USER_ID)]) == (
        f"{dieses_jahr() - 1}-01-01",
        f"{dieses_jahr() - 1}-11-30",
    )


@pytest.mark.integration
def test_altdaten_austritt_vor_rueckkehr(client, auth_headers_admin):
    """Before #117 a return left the old exit on the active employee. Saving
    such an employee – here leaving again with the offered old date – brings
    master and accounts onto the current employment."""
    konto = konto_anlegen(client, auth_headers_admin, USER_ID)
    alter_austritt = (date.today() - timedelta(days=60)).isoformat()
    rueckkehr = (date.today() - timedelta(days=30)).isoformat()
    stammsatz_speichern(
        client, auth_headers_admin, USER_ID, is_active=False, austrittsdatum=alter_austritt
    )
    # State as the old flow left it: active again, the exit still on the master.
    conn = connect()
    try:
        with conn.cursor() as cur:
            cur.execute("UPDATE mitarbeiter SET is_active = true WHERE id = %s", (str(USER_ID),))
            cur.execute(
                "INSERT INTO mitarbeiter_historie"
                " (tenant_id, mitarbeiter_id, kategorie, aktion, alter_wert, neuer_wert, gueltig_ab)"
                " VALUES (%s, %s, 'beschaeftigung', 'wiedereintritt', 'inaktiv', 'aktiv', %s)",
                (str(TENANT_ID), str(USER_ID), rueckkehr),
            )
        conn.commit()
    finally:
        conn.close()

    stamm = stammsatz_speichern(
        client, auth_headers_admin, USER_ID, is_active=False, austrittsdatum=alter_austritt
    )

    assert (stamm["eintrittsdatum"], stamm["austrittsdatum"]) == (rueckkehr, heute())
    zeile = konten_nach_person(client, auth_headers_admin)[str(USER_ID)]
    assert fenster(zeile)[-1] == heute()
    assert zeile["konto"]["mitarbeiter_aktiv"] is False
    # The first exit has its row; the healing adds one that ends on today.
    assert konto_audit(konto["id"])[-1][2]["austrittsdatum"] == heute()
