"""Die Rundung der Zeiterfassung (#177): die Regel des Mandanten in der Antwort der API.

Der Vertrag, den die Route tatsaechlich lebt: POST /zeiterfassung/clockin nennt in
timestamp_gerundet und differenz_sekunden, wohin der Moment gerundet wurde. Der Trigger
der Datenbank rundet die Zeile ein zweites Mal, mit einer eigenen Regel (#315).
"""
from datetime import datetime, timedelta, timezone

import pytest

from tests.integration.stempel_support import (
    KOMMEN,
    datenbank_rundung,
    gespeichert,
    moment,
    rate_limiter_zurueck,  # noqa: F401 - fixture, autouse
    rundung_setzen,
    stempel,
    uhr_einfrieren,
    utc,
)

pytestmark = pytest.mark.integration


@pytest.mark.rundung
class TestRundung:
    UHRZEIT = datetime(2026, 3, 2, 7, 37, 23, tzinfo=timezone.utc)

    @pytest.mark.parametrize(
        ("rundung", "gerundet", "differenz"),
        [
            ("keine", "07:37:23", 0.0),
            ("5_min", "07:35:00", -143.0),
            ("15_min", "07:30:00", -443.0),
            ("30_min", "07:30:00", -443.0),
        ],
    )
    def test_different_rounding_types(self, client, auth_headers, monkeypatch, rundung, gerundet, differenz):
        """The rounding of the tenant moves the answer of the API; the database rounds the
        row over its own moment with its own rule."""
        rundung_setzen(rundung)
        uhr_einfrieren(monkeypatch, self.UHRZEIT)
        data = stempel(client, auth_headers, KOMMEN).json()
        assert moment(data["timestamp_gerundet"]).strftime("%H:%M:%S") == gerundet
        assert data["differenz_sekunden"] == differenz
        # The rule of the database, named with the literal: the same moment, the same grid
        assert datenbank_rundung(self.UHRZEIT).strftime("%H:%M:%S") == gerundet
        zeile = gespeichert(data["id"])
        # Consistency of the row: the trigger applied the rule of the database to the moment of
        # the row. That answer and database agree is claimed only outside the band (next test)
        assert utc(zeile["timestamp_gerundet"]) == datenbank_rundung(utc(zeile["timestamp"]))

    @pytest.mark.parametrize(("sekunden", "gerundet"), [(149, "07:00:00"), (180, "07:05:00")])
    def test_outside_the_band_both_rules_agree(self, client, auth_headers, monkeypatch, sekunden, gerundet):
        """Right below and right above the band of #315 both rules name the same time.

        At 5_min the band is [07:02:30, 07:03:00): the API counts the seconds of the
        moment, the database only its minute. 07:02:29 lies below it, 07:03:00 above.
        """
        rundung_setzen("5_min")
        zeitpunkt = datetime(2026, 3, 2, 7, 0, tzinfo=timezone.utc) + timedelta(seconds=sekunden)
        uhr_einfrieren(monkeypatch, zeitpunkt)
        antwort = moment(stempel(client, auth_headers, KOMMEN).json()["timestamp_gerundet"])
        assert antwort.strftime("%H:%M:%S") == gerundet
        assert datenbank_rundung(zeitpunkt) == antwort

    @pytest.mark.xfail(
        strict=True,
        reason="#315: the API rounds with the seconds, the database on the minute grid "
        "(needs the tenant_settings row, without it the row stays unrounded)",
    )
    def test_antwort_und_datenbank_runden_gleich(self, client, auth_headers, monkeypatch):
        """For one moment inside the band the answer and the database do not agree.

        07:02:45 at 5_min: the answer says 07:05, the database 07:00 (#315). Outside the
        band both agree - test_outside_the_band_both_rules_agree.
        """
        rundung_setzen("5_min")
        im_band = datetime(2026, 3, 2, 7, 2, 45, tzinfo=timezone.utc)
        uhr_einfrieren(monkeypatch, im_band)
        antwort = moment(stempel(client, auth_headers, KOMMEN).json()["timestamp_gerundet"])
        assert antwort == datenbank_rundung(im_band)

    def test_rounding_edge_case_midnight(self, client, auth_headers, monkeypatch):
        rundung_setzen("15_min")
        uhr_einfrieren(monkeypatch, datetime(2026, 3, 2, 23, 58, tzinfo=timezone.utc))
        data = stempel(client, auth_headers, KOMMEN).json()
        assert moment(data["timestamp"]) == datetime(2026, 3, 2, 23, 58, tzinfo=timezone.utc)
        assert moment(data["timestamp_gerundet"]) == datetime(2026, 3, 3, 0, 0, tzinfo=timezone.utc)
        assert data["differenz_sekunden"] == 120.0
