"""Stempel, Historie und Validierung der Zeiterfassung gegen die echte API (#177).

Der Vertrag, den die Routen tatsaechlich leben: POST /zeiterfassung/clockin
stempelt mit Serverzeit innerhalb der Stempelfolge, /history listet die
eigenen Eintraege, was kein Stempel ist, wird mit 422 abgelehnt, und ohne das
Modul Stempeluhr nimmt der Mandant keinen Stempel an.
"""
import uuid
from datetime import date, datetime, timedelta, timezone

import pytest

from tests.integration.db_support import USER_ID
from tests.integration.ms3_support import lokal
from tests.integration.stempel_support import (
    GEHEN,
    HISTORY,
    KOMMEN,
    PAUSE_ENDE,
    PAUSE_START,
    STEMPEL,
    audit_zeilen,
    eigenen_stempel_status,
    einfuegen,
    eintraege_von,
    historie,
    kolonne_und_auftrag,
    moment,
    rate_limiter_zurueck,  # noqa: F401 - fixture, autouse
    regel,
    rundung_setzen,
    stempel,
    stempeluhr_modul,
    token,
    uhr_einfrieren,
)

pytestmark = pytest.mark.integration

TAG = date(2026, 3, 2)


@pytest.mark.critical
class TestStempel:
    def test_clock_in_success(self, client, auth_headers):
        kolonne, auftrag = kolonne_und_auftrag()
        response = stempel(
            client, auth_headers, KOMMEN, kolonne_id=str(kolonne), auftrag_id=str(auftrag), notiz="Start Arbeit"
        )
        assert response.status_code == 200, response.text
        data = response.json()
        assert data["typ"] == KOMMEN
        assert (data["auftrag_id"], data["kolonne_id"], data["notiz"]) == (
            str(auftrag), str(kolonne), "Start Arbeit",
        )
        # The stamp carries the server clock
        assert abs(moment(data["timestamp"]) - datetime.now(timezone.utc)) < timedelta(seconds=5)

        # Persisted: read back over the API, and audited
        gelesen = next((e for e in historie(client, auth_headers) if e["id"] == data["id"]), None)
        assert gelesen is not None, "the stamp is not in the history"
        assert (gelesen["auftrag_id"], gelesen["kolonne_id"], gelesen["notiz"]) == (
            str(auftrag), str(kolonne), "Start Arbeit",
        )
        # The row keeps the moment of the answer: the trigger stamps with the clock of the
        # database, the answer with the clock of the application
        assert abs(moment(gelesen["timestamp"]) - moment(data["timestamp"])) < timedelta(seconds=2)
        # Audited by the application with the fields of its contract. The trigger
        # audit_zeiteintrag_changes adds a second clockin row that holds the whole row.
        audit = [z for z in audit_zeilen("clockin", data["id"]) if "differenz_sekunden" in z["neuer_wert"]]
        assert len(audit) == 1
        assert str(audit[0]["user_id"]) == str(USER_ID)
        assert (audit[0]["neuer_wert"]["typ"], audit[0]["neuer_wert"]["kolonne_id"]) == (KOMMEN, str(kolonne))

    def test_clock_in_applies_rounding(self, client, auth_headers, monkeypatch):
        rundung_setzen("15_min")
        uhr_einfrieren(monkeypatch, datetime(2026, 3, 2, 7, 47, 23, tzinfo=timezone.utc))
        data = stempel(client, auth_headers, KOMMEN).json()
        assert moment(data["timestamp"]).strftime("%H:%M:%S") == "07:47:23"
        assert moment(data["timestamp_gerundet"]).strftime("%H:%M:%S") == "07:45:00"
        assert data["differenz_sekunden"] == -143.0

    def test_clock_out_success(self, client, auth_headers):
        assert stempel(client, auth_headers, KOMMEN).status_code == 200
        response = stempel(client, auth_headers, GEHEN, notiz="Feierabend")
        assert response.status_code == 200, response.text
        assert response.json()["typ"] == GEHEN
        status = eigenen_stempel_status(client, auth_headers)
        assert status["status"] == "ruht"
        assert status["letzter_eintrag_typ"] == GEHEN
        assert status["heute_eintraege"] == 2

    def test_clock_out_without_clock_in_fails(self, client, auth_headers):
        assert regel(stempel(client, auth_headers, GEHEN)) == "Stempelfolge_Bereits_Ausgestempelt"
        assert historie(client, auth_headers) == []

    def test_cannot_clock_in_twice(self, client, auth_headers):
        assert stempel(client, auth_headers, KOMMEN).status_code == 200
        assert regel(stempel(client, auth_headers, KOMMEN)) == "Stempelfolge_Bereits_Eingestempelt"
        assert len(historie(client, auth_headers)) == 1

    def test_admin_konto_stempelt_nicht(self, client, auth_headers_admin, admin_user_id):
        """An admin account manages and never stamps; the table stays without its row."""
        response = stempel(client, auth_headers_admin, KOMMEN)
        assert response.status_code == 403, response.text
        assert response.json()["detail"]["fehler_code"] == "ADMIN_KEIN_STEMPEL"
        assert eintraege_von(admin_user_id) == []

    def test_modul_stempeluhr_aus(self, client, auth_headers):
        """A tenant that switched the module off gets no stamp, whatever the type."""
        stempeluhr_modul(False)
        for typ in (KOMMEN, GEHEN, PAUSE_START):
            response = stempel(client, auth_headers, typ)
            assert response.status_code == 403, response.text
            assert response.json()["detail"]["fehler_code"] == "MODUL_STEMPELUHR_AUS"
        assert historie(client, auth_headers) == []


class TestPause:
    def test_add_pause(self, client, auth_headers):
        stempel(client, auth_headers, KOMMEN)
        pause = stempel(client, auth_headers, PAUSE_START)
        assert pause.status_code == 200, pause.text
        assert pause.json()["typ"] == PAUSE_START
        assert eigenen_stempel_status(client, auth_headers)["status"] == "pause"
        # While the pause runs, the working time cannot be opened a second time
        assert regel(stempel(client, auth_headers, KOMMEN)) == "Stempelfolge_Bereits_Eingestempelt"
        assert stempel(client, auth_headers, PAUSE_ENDE).status_code == 200
        assert eigenen_stempel_status(client, auth_headers)["status"] == "laeuft"
        assert [e["typ"] for e in historie(client, auth_headers)] == [PAUSE_ENDE, PAUSE_START, KOMMEN]


class TestHistorie:
    def test_get_my_zeiterfassung_history(self, client, auth_headers):
        ids = [
            einfuegen(typ=KOMMEN, timestamp=lokal(TAG, 8), notiz="Beginn"),
            einfuegen(typ=PAUSE_START, timestamp=lokal(TAG, 12)),
            einfuegen(typ=GEHEN, timestamp=lokal(TAG, 16)),
        ]
        eintraege = historie(client, auth_headers)
        assert [e["id"] for e in eintraege] == ids[::-1]
        assert [e["typ"] for e in eintraege] == [GEHEN, PAUSE_START, KOMMEN]
        assert all(e["user_id"] == str(USER_ID) for e in eintraege)
        assert moment(eintraege[-1]["timestamp"]) == lokal(TAG, 8)
        assert eintraege[-1]["notiz"] == "Beginn"

    def test_filter_by_date_range(self, client, auth_headers):
        """The window counts in local days: half past midnight belongs to the next day."""
        einfuegen(typ=KOMMEN, timestamp=lokal(TAG, 23, 30))
        nachts = einfuegen(typ=GEHEN, timestamp=lokal(TAG + timedelta(days=1), 0, 30))
        mittwoch = einfuegen(typ=KOMMEN, timestamp=lokal(TAG + timedelta(days=2), 10))
        einfuegen(typ=GEHEN, timestamp=lokal(TAG + timedelta(days=3), 10))
        fenster = {"von_datum": "2026-03-03", "bis_datum": "2026-03-04"}
        assert [e["id"] for e in historie(client, auth_headers, **fenster)] == [mittwoch, nachts]

    def test_filter_by_date_range_reversed(self, client, auth_headers):
        """A window that ends before it starts is refused and names the field (#314)."""
        verkehrt = {"von_datum": "2026-03-04", "bis_datum": "2026-03-03"}
        response = client.get(HISTORY, headers=auth_headers, params=verkehrt)
        assert response.status_code == 422, response.text
        assert [fehler["loc"][-1] for fehler in response.json()["detail"]] == ["bis_datum"]

    def test_window_checked_after_the_account(self, client):
        """The window is judged for an account that exists only (#314).

        The token is signed correctly and names the tenant, but an account that does not
        exist: the 401 can only come from the account, whatever the window says. Behind
        Depends() the validator of the window ran before the account, and a reversed window
        escaped as a 500.
        """
        for fenster in ({"von_datum": "2026-03-04", "bis_datum": "2026-03-03"}, {"von_datum": "2026-03-03", "bis_datum": "2026-03-04"}):
            response = client.get(HISTORY, headers=token(uuid.uuid4()), params=fenster)
            assert response.status_code == 401, response.text
            # The 401 names the account, not the window: the window was not the reason
            assert response.json()["detail"] == "No employee profile found for the authenticated user"

    def test_filter_by_typ(self, client, auth_headers):
        einfuegen(typ=KOMMEN, timestamp=lokal(TAG, 8))
        pause = einfuegen(typ=PAUSE_START, timestamp=lokal(TAG, 12))
        assert [e["id"] for e in historie(client, auth_headers, typ=PAUSE_START)] == [pause]
        # A type the contract does not know is refused with 422, before any query runs
        response = client.get(HISTORY, headers=auth_headers, params={"typ": "raucherpause"})
        assert response.status_code == 422, response.text
        assert [fehler["loc"][-1] for fehler in response.json()["detail"]] == ["typ"]

    def test_pagination(self, client, auth_headers):
        ids = [einfuegen(typ=KOMMEN, timestamp=lokal(TAG, 8) + timedelta(minutes=i)) for i in range(12)]

        def seite(**params):
            return [e["id"] for e in historie(client, auth_headers, **params)]

        assert seite(limit=5) == ids[::-1][:5]
        assert seite(limit=5, offset=5) == ids[::-1][5:10]
        assert seite(limit=5, offset=10) == ids[::-1][10:]
        # limit is a constraint of the field: FastAPI refuses it before the validator of the
        # window runs (that one is test_filter_by_date_range_reversed). The upper bound counts
        for limit in (0, 1001):
            response = client.get(HISTORY, headers=auth_headers, params={"limit": limit})
            assert response.status_code == 422, response.text
            assert [fehler["loc"][-1] for fehler in response.json()["detail"]] == ["limit"]


class TestValidierung:
    def test_typ_is_required(self, client, auth_headers):
        """A stamp without a type names the missing field."""
        response = client.post(STEMPEL, headers=auth_headers, json={"ort": "Baustelle"})
        assert response.status_code == 422, response.text
        assert [fehler["loc"][-1] for fehler in response.json()["detail"]] == ["typ"]

    @pytest.mark.parametrize(
        ("feld", "wert"), [("occurred_at_utc", "invalid-date"), ("event_timezone", "Mars/Olymp")]
    )
    def test_invalid_timestamp_rejected(self, client, auth_headers, feld, wert):
        response = stempel(client, auth_headers, KOMMEN, **{feld: wert})
        assert response.status_code == 422, response.text
        assert feld in [fehler["loc"][-1] for fehler in response.json()["detail"]]
        assert historie(client, auth_headers) == []

    def test_future_timestamp_rejected(self, client, auth_headers):
        """A device clock a day ahead is blocked and leaves an audit row instead of an entry."""
        zukunft = datetime.now(timezone.utc).replace(microsecond=0) + timedelta(days=1)
        response = stempel(client, auth_headers, KOMMEN, occurred_at_utc=zukunft.isoformat())
        assert regel(response) == "Clock_Drift_Block"
        assert historie(client, auth_headers) == []
        block = audit_zeilen("clock_drift_block", USER_ID)
        assert len(block) == 1
        assert abs(block[0]["neuer_wert"]["client_clock_drift_sec"] - 86400) <= 1
