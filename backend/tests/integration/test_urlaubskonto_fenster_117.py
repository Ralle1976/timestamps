"""The employment window of the Urlaubskonten follows the master (issue #117).

An account carries Ein-/Austritt as its own copy on the account row. So far
saving the employee data did not write to the accounts, so the prorated
entitlement stayed on the old window. These tests run over the real routes
against a real Postgres. Exit, return and exit again are in
tests/integration/test_mitarbeiter_fenster_117.py, the window rules without a
database in tests/unit/test_urlaubskonto_fenster_117.py.
"""
import pytest

from tests.integration.db_support import OTHER_USER_ID, USER_ID
from tests.integration.urlaubskonto_fenster_support import (
    anteilig,
    dieses_jahr,
    fenster,
    konto_anlegen,
    konto_audit,
    konten_nach_person,
    stammsatz_speichern,
)


@pytest.mark.integration
def test_austrittsdatum_folgt_ins_konto(client, auth_headers_admin):
    """Repro from the ticket: Sep 30 -> Oct 31 moves window and entitlement."""
    konto = konto_anlegen(client, auth_headers_admin, USER_ID, austrittsdatum=f"{dieses_jahr()}-09-30")
    assert anteilig(konten_nach_person(client, auth_headers_admin)[str(USER_ID)]) == 22.5

    stammsatz_speichern(client, auth_headers_admin, USER_ID, austrittsdatum=f"{dieses_jahr()}-10-31")

    zeile = konten_nach_person(client, auth_headers_admin)[str(USER_ID)]
    assert fenster(zeile) == (None, f"{dieses_jahr()}-10-31")
    assert anteilig(zeile) == 25.0  # January to October

    stammsatz_speichern(client, auth_headers_admin, USER_ID, eintrittsdatum=f"{dieses_jahr()}-04-01")

    zeile = konten_nach_person(client, auth_headers_admin)[str(USER_ID)]
    assert fenster(zeile) == (f"{dieses_jahr()}-04-01", f"{dieses_jahr()}-10-31")
    assert anteilig(zeile) == 17.5  # April to October

    assert konto_audit(konto["id"]) == [
        (
            "urlaubskonto_update",
            {"austrittsdatum": f"{dieses_jahr()}-09-30"},
            {"austrittsdatum": f"{dieses_jahr()}-10-31", "anlass": "mitarbeiterstamm"},
        ),
        (
            "urlaubskonto_update",
            {"eintrittsdatum": None},
            {"eintrittsdatum": f"{dieses_jahr()}-04-01", "anlass": "mitarbeiterstamm"},
        ),
    ]


@pytest.mark.integration
def test_vorjahr_behaelt_sein_fenster(client, auth_headers_admin):
    """An exit now reaches the accounts from its year on; the year before
    keeps its window and gets no audit row."""
    vorjahr = konto_anlegen(
        client, auth_headers_admin, USER_ID, jahr=dieses_jahr() - 1, eintrittsdatum=f"{dieses_jahr() - 1}-03-01"
    )
    konto_anlegen(client, auth_headers_admin, USER_ID)

    stammsatz_speichern(
        client,
        auth_headers_admin,
        USER_ID,
        eintrittsdatum=f"{dieses_jahr() - 1}-03-01",
        austrittsdatum=f"{dieses_jahr()}-10-31",
    )

    alte = konten_nach_person(client, auth_headers_admin, dieses_jahr() - 1)[str(USER_ID)]
    assert fenster(alte) == (f"{dieses_jahr() - 1}-03-01", None)
    assert anteilig(alte) == 25.0  # March to December
    assert konto_audit(vorjahr["id"]) == []
    assert fenster(konten_nach_person(client, auth_headers_admin)[str(USER_ID)]) == (
        f"{dieses_jahr() - 1}-03-01",
        f"{dieses_jahr()}-10-31",
    )


@pytest.mark.integration
def test_umgekehrtes_fenster_wird_abgelehnt(client, auth_headers_admin):
    """An exit before the entry is refused on the master, as on the account
    itself, and does not reach the accounts."""
    konto = konto_anlegen(client, auth_headers_admin, USER_ID)
    stammsatz_speichern(client, auth_headers_admin, USER_ID, eintrittsdatum=f"{dieses_jahr()}-04-01")

    # Stored entry plus a typed exit, then both dates in one request.
    for felder in (
        {"austrittsdatum": f"{dieses_jahr()}-03-31"},
        {"eintrittsdatum": f"{dieses_jahr()}-09-01", "austrittsdatum": f"{dieses_jahr()}-03-31"},
    ):
        antwort = client.patch(
            f"/api/v1/mitarbeiter/{USER_ID}", headers=auth_headers_admin, json=felder
        )
        assert antwort.status_code == 422, antwort.text
        assert "austrittsdatum liegt vor eintrittsdatum" in antwort.text

    zeile = konten_nach_person(client, auth_headers_admin)[str(USER_ID)]
    assert fenster(zeile) == (f"{dieses_jahr()}-04-01", None)
    assert anteilig(zeile) == 22.5
    assert len(konto_audit(konto["id"])) == 1


@pytest.mark.integration
def test_nur_wirkliche_aenderungen(client, auth_headers_admin):
    """An unrelated change and saving the same date again leave the accounts
    alone and write no account audit row."""
    konto = konto_anlegen(client, auth_headers_admin, USER_ID, austrittsdatum=f"{dieses_jahr()}-09-30")
    vorher = konten_nach_person(client, auth_headers_admin)[str(USER_ID)]["konto"]["updated_at"]

    stammsatz_speichern(client, auth_headers_admin, USER_ID, abteilung="Tiefbau")
    # The master had no date yet; the account already carries the value.
    stammsatz_speichern(client, auth_headers_admin, USER_ID, austrittsdatum=f"{dieses_jahr()}-09-30")
    stammsatz_speichern(client, auth_headers_admin, USER_ID, austrittsdatum=f"{dieses_jahr()}-09-30")

    zeile = konten_nach_person(client, auth_headers_admin)[str(USER_ID)]
    assert fenster(zeile) == (None, f"{dieses_jahr()}-09-30")
    assert zeile["konto"]["updated_at"] == vorher
    assert konto_audit(konto["id"]) == []


@pytest.mark.integration
def test_anlage_nimmt_stammfenster(client, auth_headers_admin):
    """Without an entry in the form the window of the master applies; an entry wins."""
    stammsatz_speichern(
        client, auth_headers_admin, OTHER_USER_ID, eintrittsdatum=f"{dieses_jahr()}-07-01"
    )

    uebernommen = konto_anlegen(client, auth_headers_admin, OTHER_USER_ID)
    assert (uebernommen["eintrittsdatum"], uebernommen["austrittsdatum"]) == (f"{dieses_jahr()}-07-01", None)
    assert anteilig(konten_nach_person(client, auth_headers_admin)[str(OTHER_USER_ID)]) == 15.0

    eigene_angabe = konto_anlegen(
        client, auth_headers_admin, OTHER_USER_ID, jahr=dieses_jahr() + 1, eintrittsdatum=f"{dieses_jahr() + 1}-04-01"
    )
    assert (eigene_angabe["eintrittsdatum"], eigene_angabe["austrittsdatum"]) == (
        f"{dieses_jahr() + 1}-04-01",
        None,
    )


@pytest.mark.integration
def test_ohne_recht_bleibt_das_konto(client, auth_headers, auth_headers_admin):
    konto_anlegen(client, auth_headers_admin, USER_ID)

    antwort = client.patch(
        f"/api/v1/mitarbeiter/{USER_ID}", headers=auth_headers, json={"austrittsdatum": f"{dieses_jahr()}-06-30"}
    )

    assert antwort.status_code == 403
    assert fenster(konten_nach_person(client, auth_headers_admin)[str(USER_ID)]) == (None, None)
