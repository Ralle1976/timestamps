"""No leave without an employment (#116) against the real database.

Guided flow including its dependants: an employee files leave, the admin
approves it, the account shows the days consumed. Then the employment ends
while the account stays active — the state of the QA report — and leave is
refused: filed by the employee, filed by the admin on their behalf, approved
from stock (an open request from before the exit) and as a counter-proposal.
What stays possible: a sick note (a display, § 5 EFZG) and rejecting the
request. Around it: the window itself (before the entry, after a planned
exit), a deactivated account from before #117, stock approved outside the
window, a proposal accepted after the exit, and colleagues unaffected.
"""
import uuid
from datetime import date, timedelta

import pytest

from tests.integration.db_support import OTHER_USER_ID, TENANT_ID, USER_ID
from tests.integration.test_antraege_ueberlappung import (
    _antrag,
    _audit,
    _bestand,
    _entscheiden,
    _kontext,
    _konto_eroeffnen,
    _kopf,
    _sql,
)
from tests.integration.urlaubskonto_fenster_support import stammsatz_speichern

pytestmark = pytest.mark.integration

JAHR = 2031
API = "/api/v1/antraege"
URLAUB = ("2031-12-15", "2031-12-19")  # Monday to Friday
OFFENE_TAGE = ("2031-12-22", "2031-12-24")
KRANK = ("2031-11-10", "2031-11-11")
# Exit twelve weeks ago, leave in a fortnight: the period of the QA report.
AUSTRITT = date.today() - timedelta(days=80)
NACH_AUSTRITT = tuple((date.today() + timedelta(days=t)).isoformat() for t in (13, 16))
GESCHIEDEN = f"Mitarbeiter zum {AUSTRITT.strftime('%d.%m.%Y')} ausgeschieden."
DEAKTIVIERT = "Mitarbeiterkonto ist deaktiviert (inaktiv)."
# Stock from before the fix: one open and one approved request beyond the exit
OFFEN_ID = uuid.UUID("44444444-4444-4444-4444-000000000116")
GENEHMIGT_ID = uuid.UUID("44444444-4444-4444-4444-000000002116")


def _vorschlag(client, admin, antrag_id, von, bis):
    return client.post(
        f"{API}/{antrag_id}/gegenvorschlag",
        headers=admin,
        json={"von_datum": von, "bis_datum": bis, "grund": "Betrieblich besser"},
    )


def _altantrag(antrag_id, status, von, bis):
    _sql(
        "INSERT INTO antrag (id, tenant_id, user_id, typ, von_datum, bis_datum, status, created_at, updated_at)"
        " VALUES (%s, %s, %s, 'urlaub', %s, %s, %s, now(), now())",
        (antrag_id, TENANT_ID, USER_ID, von, bis, status),
    )


class TestWorkflow:
    def test_nach_austritt_wird_nichts_mehr_angenommen(self, client, auth_headers, auth_headers_admin):
        _konto_eroeffnen(client, auth_headers_admin)

        # 1. Employed: five working days, filed by the employee, approved by the admin
        erster = _antrag(client, auth_headers, *URLAUB)
        assert erster.status_code == 201, erster.text
        assert _entscheiden(client, auth_headers_admin, erster.json()["id"]).status_code == 200

        # 2. A second request stays open — the exit comes before it is decided
        offen = _antrag(client, auth_headers, *OFFENE_TAGE)
        assert offen.status_code == 201, offen.text
        antrag_id = offen.json()["id"]

        # 3. The employment ends; the account stays active, so the person can still log in
        stamm = stammsatz_speichern(client, auth_headers_admin, USER_ID, austrittsdatum=AUSTRITT.isoformat())
        assert (stamm["is_active"], stamm["austrittsdatum"]) == (True, AUSTRITT.isoformat())

        # 4. Repro a: the employee files leave for after the exit — refused, the reason named
        eigen = _antrag(client, auth_headers, *NACH_AUSTRITT)
        assert (eigen.status_code, eigen.json()["detail"]) == (409, GESCHIEDEN)

        # 5. Repro b: the admin filing on their behalf — refused the same way
        stellvertretend = _antrag(client, auth_headers_admin, *NACH_AUSTRITT, mitarbeiter_id=str(USER_ID))
        assert (stellvertretend.status_code, stellvertretend.json()["detail"]) == (409, GESCHIEDEN)

        # 6. Repro c: the panel knows the reason before anyone clicks
        kontext = _kontext(client, auth_headers_admin, antrag_id)
        assert (kontext["beschaeftigungsstatus"], kontext["beschaeftigungs_sperre_grund"]) == (
            "ausgeschieden",
            GESCHIEDEN,
        )
        assert GESCHIEDEN in kontext["warnungen"]

        # 7. The approval is refused with that sentence; request and account stay as they are
        stand_vorher = _kontext(client, auth_headers_admin, antrag_id)
        verweigert = _entscheiden(client, auth_headers_admin, antrag_id)
        assert (verweigert.status_code, verweigert.json()["detail"]) == (409, GESCHIEDEN)
        stand_nachher = _kontext(client, auth_headers_admin, antrag_id)
        assert stand_vorher == stand_nachher

        # 8. A counter-proposal needs the employment as well
        vorschlag = _vorschlag(client, auth_headers_admin, antrag_id, "2031-12-28", "2031-12-29")
        assert (vorschlag.status_code, vorschlag.json()["detail"]) == (409, GESCHIEDEN)

        # 9. A sick note is a display (§ 5 EFZG) and stays possible
        krank = _antrag(client, auth_headers, *KRANK, typ="krank")
        assert (krank.status_code, krank.json()["status"]) == (201, "angezeigt")

        # Nothing refused reached the tables or the audit trail
        assert _bestand() == [("genehmigt", *URLAUB), ("offen", *OFFENE_TAGE), ("angezeigt", *KRANK)]
        assert _audit() == {"create_antrag": 3, "approve_antrag": 1}

        # 10. Rejecting is the way out of the open request
        abgelehnt = _entscheiden(
            client, auth_headers_admin, antrag_id, ziel="abgelehnt", ablehnungsgrund="Beschäftigung beendet"
        )
        assert (abgelehnt.status_code, abgelehnt.json()["status"]) == (200, "abgelehnt")
        assert _audit() == {"create_antrag": 3, "approve_antrag": 2}


class TestFenster:
    def test_vor_eintritt_und_nach_geplantem_austritt(self, client, auth_headers, auth_headers_admin):
        # The account exists before the master data narrows the employment window
        _konto_eroeffnen(client, auth_headers_admin)
        # Two weeks of employment contain no full month, so the proportional claim is 0;
        # the quota check (#114) needs days on the account for the requests inside the window.
        gutschrift = client.post(
            "/api/v1/urlaubskonten/bewegungen",
            headers=auth_headers_admin,
            json={
                "user_id": str(USER_ID),
                "vorgangsart": "korrektur",
                "betrag": "10",
                "gueltig_am": "2031-12-17",
                "periode_jahr": 2031,
                "grund": "Testgutschrift",
            },
        )
        assert gutschrift.status_code == 201, gutschrift.text
        # The employment begins on a Wednesday: the two days before lie outside
        stammsatz_speichern(client, auth_headers_admin, USER_ID, eintrittsdatum="2031-12-17")
        zu_frueh = _antrag(client, auth_headers, "2031-12-15", "2031-12-16")
        assert (zu_frueh.status_code, zu_frueh.json()["detail"]) == (
            409,
            "Antragszeitraum (15.12.2031 – 16.12.2031) liegt vor dem Eintrittsdatum (17.12.2031).",
        )

        # From the entry day on it is possible
        ab_eintritt = _antrag(client, auth_headers, "2031-12-17", "2031-12-18")
        assert ab_eintritt.status_code == 201, ab_eintritt.text

        # The exit is planned for the Tuesday after: the week around it does not fit
        stammsatz_speichern(client, auth_headers_admin, USER_ID, austrittsdatum="2031-12-23")
        zu_spaet = _antrag(client, auth_headers, "2031-12-22", "2031-12-24")
        assert (zu_spaet.status_code, zu_spaet.json()["detail"]) == (
            409,
            "Antragszeitraum (22.12.2031 – 24.12.2031) reicht über das Austrittsdatum (23.12.2031) hinaus.",
        )

        # Up to and including the last day it stays possible
        bis_austritt = _antrag(client, auth_headers, "2031-12-21", "2031-12-23")
        assert bis_austritt.status_code == 201, bis_austritt.text

        # A planned exit is shown, the request inside the window is not blocked
        kontext = _kontext(client, auth_headers_admin, ab_eintritt.json()["id"])
        assert (kontext["beschaeftigungsstatus"], kontext["beschaeftigungs_sperre_grund"]) == (
            "austritt_geplant",
            None,
        )
        assert kontext["warnungen"] == ["Austritt geplant zum 23.12.2031."]
        assert _entscheiden(client, auth_headers_admin, ab_eintritt.json()["id"]).status_code == 200


class TestAltdaten:
    def test_deaktiviertes_konto_ohne_austrittstag(self, client, auth_headers_admin):
        """Before #117 a deactivated account carried no exit date: it is refused all the same."""
        _sql("UPDATE mitarbeiter SET is_active = false, austrittsdatum = NULL WHERE id = %s", (USER_ID,))
        _altantrag(OFFEN_ID, "offen", *URLAUB)

        stellvertretend = _antrag(client, auth_headers_admin, *URLAUB, mitarbeiter_id=str(USER_ID))
        assert (stellvertretend.status_code, stellvertretend.json()["detail"]) == (409, DEAKTIVIERT)

        kontext = _kontext(client, auth_headers_admin, OFFEN_ID)
        assert (kontext["beschaeftigungsstatus"], kontext["beschaeftigungs_sperre_grund"]) == (
            "inaktiv",
            DEAKTIVIERT,
        )
        verweigert = _entscheiden(client, auth_headers_admin, OFFEN_ID)
        assert (verweigert.status_code, verweigert.json()["detail"]) == (409, DEAKTIVIERT)

    def test_vor_dem_fix_genehmigt_bleibt_bestehen(self, client, auth_headers, auth_headers_admin):
        """What was approved beyond the exit before the fix is not touched: no data migration."""
        _konto_eroeffnen(client, auth_headers_admin)
        _altantrag(GENEHMIGT_ID, "genehmigt", "2031-12-15", "2031-12-19")
        stammsatz_speichern(client, auth_headers_admin, USER_ID, austrittsdatum=AUSTRITT.isoformat())

        kontext = _kontext(client, auth_headers_admin, GENEHMIGT_ID)

        assert kontext["verbraucht_tage"] == 5.0
        assert kontext["beschaeftigungs_sperre_grund"] == GESCHIEDEN
        assert _bestand() == [("genehmigt", *URLAUB)]


class TestGegenvorschlag:
    def test_annahme_nach_austritt_abgelehnt(self, client, auth_headers, auth_headers_admin):
        """Between proposal and acceptance the employment may have ended."""
        _konto_eroeffnen(client, auth_headers_admin)
        offen = _antrag(client, auth_headers, *OFFENE_TAGE)
        antrag_id = offen.json()["id"]
        vorschlag = _vorschlag(client, auth_headers_admin, antrag_id, "2031-11-24", "2031-11-25")
        assert (vorschlag.status_code, vorschlag.json()["status"]) == (200, "gegenvorschlag")

        stammsatz_speichern(client, auth_headers_admin, USER_ID, austrittsdatum=AUSTRITT.isoformat())

        annahme = client.post(f"{API}/{antrag_id}/gegenvorschlag-annehmen", headers=auth_headers, json={})
        assert (annahme.status_code, annahme.json()["detail"]) == (409, GESCHIEDEN)

        # The request waits as before; turning the proposal down stays possible
        assert _bestand() == [("gegenvorschlag", *OFFENE_TAGE)]
        ablehnen = client.post(
            f"{API}/{antrag_id}/gegenvorschlag-ablehnen", headers=auth_headers, json={"grund": "Nicht mehr dabei"}
        )
        assert (ablehnen.status_code, ablehnen.json()["status"]) == (200, "abgelehnt")


class TestNachbarn:
    def test_kollege_wird_nicht_ausgesperrt(self, client, auth_headers_admin):
        _konto_eroeffnen(client, auth_headers_admin, user_id=OTHER_USER_ID)
        _sql("UPDATE mitarbeiter SET austrittsdatum = %s, is_active = false WHERE id = %s", (AUSTRITT, USER_ID))

        kollege = _antrag(client, _kopf(OTHER_USER_ID), *URLAUB)
        assert kollege.status_code == 201, kollege.text
        assert _entscheiden(client, auth_headers_admin, kollege.json()["id"]).status_code == 200
