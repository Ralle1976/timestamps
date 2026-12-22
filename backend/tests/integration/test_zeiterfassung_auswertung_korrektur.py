"""Arbeitsdauer, Korrektur, Mandantenisolation und Laufzeit der Zeiterfassung (#177).

Der Vertrag, den die Routen tatsaechlich leben: /kalender/matrix rechnet die
Nettodauer eines Tages, /korrekturen ersetzt einen Eintrag im Vier-Augen-Gang,
und kein Mandant sieht oder entscheidet etwas von einem anderen.
"""
import time
from datetime import date, timedelta

import pytest

from tests.integration import wave11_support as hilfe
from tests.integration.db_support import OTHER_TENANT_ID, USER_ID
from tests.integration.ms3_support import lokal
from tests.integration.stempel_support import (
    DIENSTGANG,
    FREIGEBEN,
    GEHEN,
    KOMMEN,
    KORREKTUREN,
    MATRIX,
    PAUSE_ENDE,
    PAUSE_START,
    antrag_stellen,
    audit_zeilen,
    eigenen_stempel_status,
    einfuegen,
    gespeichert,
    historie,
    rate_limiter_zurueck,  # noqa: F401 - fixture, autouse
    stempel,
    token,
    utc,
)

pytestmark = pytest.mark.integration

TAG = date(2026, 3, 2)
TAGESTAKT = (KOMMEN, PAUSE_START, PAUSE_ENDE, DIENSTGANG, GEHEN)


class TestArbeitsdauer:
    def _tag(self, client, headers, tag: date) -> dict:
        params = {"von_datum": tag.isoformat(), "bis_datum": tag.isoformat()}
        response = client.get(MATRIX, headers=headers, params=params)
        assert response.status_code == 200, response.text
        zeile = next(m for m in response.json()["mitarbeiter"] if m["id"] == str(USER_ID))
        return zeile["tage"][tag.isoformat()]

    def test_arbeitsdauer_calculation(self, client, auth_headers_admin):
        """A day without pause counts its full hours - and breaks the pause rule from six hours on."""
        einfuegen(typ=KOMMEN, timestamp=lokal(TAG, 8))
        einfuegen(typ=GEHEN, timestamp=lokal(TAG, 16))
        zelle = self._tag(client, auth_headers_admin, TAG)
        assert (zelle["netto_stunden"], zelle["pausen_minuten"]) == (8.0, 0)
        assert zelle["status"] == "arbzg"

    def test_arbeitsdauer_excludes_pause(self, client, auth_headers_admin):
        """Every pause of the day comes off the hours, and each one is counted."""
        for typ, stunde, minute in [
            (KOMMEN, 7, 30), (PAUSE_START, 9, 30), (PAUSE_ENDE, 9, 45),
            (PAUSE_START, 12, 0), (PAUSE_ENDE, 12, 30), (GEHEN, 16, 30),
        ]:
            einfuegen(typ=typ, timestamp=lokal(TAG, stunde, minute))
        zelle = self._tag(client, auth_headers_admin, TAG)
        assert (zelle["netto_stunden"], zelle["pausen_minuten"]) == (8.25, 45)
        assert zelle["status"] == "vollstaendig"


@pytest.mark.critical
class TestKorrektur:
    def test_admin_can_correct_entry(self, client, auth_headers, auth_headers_admin):
        """An admin does not write the entry: they approve the request of the employee."""
        original = einfuegen(typ=GEHEN, timestamp=lokal(TAG, 16, 10), notiz="Feierabend")
        antrag = antrag_stellen(client, auth_headers, original, "typ", DIENSTGANG, "Dienstgang, kein Feierabend")
        response = client.post(FREIGEBEN.format(antrag["id"]), headers=auth_headers_admin, json={})
        assert response.status_code == 200, response.text
        data = response.json()
        assert data["status"] == "freigegeben"

        alt, neu = gespeichert(original), gespeichert(data["korrigierter_eintrag_id"])
        assert (alt["is_storniert"], alt["typ"]) == (True, GEHEN)
        assert (neu["is_storniert"], neu["typ"]) == (False, DIENSTGANG)
        assert (neu["herkunft"], neu["herkunft_grund"]) == ("korrektur", "Dienstgang, kein Feierabend")
        assert [(e["id"], e["typ"]) for e in historie(client, auth_headers)] == [
            (data["korrigierter_eintrag_id"], DIENSTGANG),
        ]

    def test_correction_creates_audit_log(self, client, auth_headers, auth_headers_admin, admin_user_id):
        """Request and decision each leave their own audit row, the decision by the admin."""
        original = einfuegen(typ=PAUSE_START, timestamp=lokal(TAG, 12, 10))
        antrag = antrag_stellen(
            client, auth_headers, original, "timestamp", lokal(TAG, 12, 6).isoformat(), "Pause begann um 12:06"
        )
        response = client.post(
            FREIGEBEN.format(antrag["id"]), headers=auth_headers_admin, json={"notiz": "mit Lohn abgestimmt"}
        )
        assert response.status_code == 200, response.text
        neuer = response.json()["korrigierter_eintrag_id"]

        beantragt = audit_zeilen("korrektur_beantragt", antrag["id"])
        assert len(beantragt) == 1 and str(beantragt[0]["user_id"]) == str(USER_ID)
        entschieden = audit_zeilen("korrektur_entschieden", antrag["id"])
        assert len(entschieden) == 1 and str(entschieden[0]["user_id"]) == str(admin_user_id)
        assert entschieden[0]["alt_wert"] == {"status": "offen"}
        assert entschieden[0]["neuer_wert"] == {
            "status": "freigegeben",
            "wert": lokal(TAG, 12, 6).isoformat(),
            "korrigierter_eintrag_id": str(neuer),
            "entscheidung_notiz": "mit Lohn abgestimmt",
        }
        storno = audit_zeilen("storno", original)
        assert len(storno) == 1 and str(storno[0]["user_id"]) == str(admin_user_id)
        assert storno[0]["alt_wert"]["typ"] == PAUSE_START

    def test_patch_changes_only_the_note(self, client, auth_headers):
        """PATCH takes the note and nothing else: time and type in its body are ignored.

        A time or a type changes only through the request of /korrekturen; that the employee
        cannot approve their own request is test_korrektur_workflow.py::test_mitarbeiter_darf_nicht_freigeben.
        """
        entry_id = einfuegen(typ=PAUSE_START, timestamp=lokal(TAG, 12, 10), notiz="Pause")
        url = f"/api/v1/zeiterfassung/entries/{entry_id}"
        fremdes = {"timestamp": lokal(TAG, 11).isoformat(), "typ": GEHEN}
        response = client.patch(url, headers=auth_headers, params={"notiz": "Pause begann frueher"}, json=fremdes)
        assert response.status_code == 200, response.text
        zeile = gespeichert(entry_id)
        assert zeile["typ"] == PAUSE_START and utc(zeile["timestamp"]) == lokal(TAG, 12, 10)
        assert zeile["notiz"] == "Pause begann frueher"
        assert [(z["alt_wert"], z["neuer_wert"]) for z in audit_zeilen("edit", entry_id)] == [
            ({"notiz": "Pause"}, {"notiz": "Pause begann frueher"}),
        ]

    def test_storno_laesst_zeit_und_typ_stehen(self, client, auth_headers):
        """DELETE marks the entry and keeps what it recorded (GoBD): time, type, note."""
        entry_id = einfuegen(typ=GEHEN, timestamp=lokal(TAG, 16, 10), notiz="Feierabend")
        vorher = gespeichert(entry_id)
        url = f"/api/v1/zeiterfassung/entries/{entry_id}"
        response = client.delete(url, headers=auth_headers, params={"grund": "Doppelt gebucht"})
        assert response.status_code == 200, response.text
        assert (response.json()["id"], response.json()["storniert"], response.json()["grund"]) == (
            entry_id, True, "Doppelt gebucht",
        )
        nachher = gespeichert(entry_id)
        assert nachher["is_storniert"] is True
        assert (utc(nachher["timestamp"]), nachher["typ"], nachher["notiz"]) == (
            utc(vorher["timestamp"]), GEHEN, "Feierabend",
        )
        assert utc(nachher["timestamp_gerundet"]) == utc(vorher["timestamp_gerundet"])
        # The entry is gone from the history, and a second storno is refused
        assert historie(client, auth_headers) == []
        assert client.delete(url, headers=auth_headers, params={"grund": "Doppelt gebucht"}).status_code == 409
        storno = audit_zeilen("storno", entry_id)
        assert len(storno) == 1 and str(storno[0]["user_id"]) == str(USER_ID)
        assert (storno[0]["alt_wert"]["typ"], storno[0]["alt_wert"]["is_storniert"]) == (GEHEN, False)


@pytest.mark.multi_tenant
class TestMandantenisolation:
    FREMD = "test.fremd@example.com"

    def test_user_cannot_see_other_tenant_entries(self, client, auth_headers):
        """The history holds the own entries of the own tenant - whoever the other rows belong to."""
        hilfe.fremde_person_anlegen()
        fremde_person = einfuegen(user_id=hilfe.FREMD_PERSON_ID, tenant_id=OTHER_TENANT_ID, timestamp=lokal(TAG, 7))
        # the own account, but a row of another tenant: only the tenant filter keeps it out
        einfuegen(user_id=USER_ID, tenant_id=OTHER_TENANT_ID, timestamp=lokal(TAG, 7, 30))
        eigen = einfuegen(typ=GEHEN, timestamp=lokal(TAG, 9))
        assert [e["id"] for e in historie(client, auth_headers)] == [eigen]
        fremde_sicht = token(hilfe.FREMD_PERSON_ID, OTHER_TENANT_ID, self.FREMD)
        assert [e["id"] for e in historie(client, fremde_sicht)] == [fremde_person]

    def test_admin_cannot_correct_other_tenant_entries(self, client, auth_headers_admin):
        """A request of another tenant does not exist for this tenant's admin."""
        hilfe.fremde_person_anlegen()
        fremd = einfuegen(user_id=hilfe.FREMD_PERSON_ID, tenant_id=OTHER_TENANT_ID, timestamp=lokal(TAG, 8))
        fremde = token(hilfe.FREMD_PERSON_ID, OTHER_TENANT_ID, self.FREMD)
        antrag = antrag_stellen(client, fremde, fremd, "timestamp", lokal(TAG, 7, 55).isoformat(), "Uhr hing")
        response = client.post(FREIGEBEN.format(antrag["id"]), headers=auth_headers_admin, json={})
        assert response.status_code == 404
        assert client.get(f"{KORREKTUREN}/inbox", headers=auth_headers_admin).json()["gesamt"] == 0
        assert gespeichert(fremd)["is_storniert"] is False
        eigene = client.get(KORREKTUREN, headers=fremde).json()["items"]
        assert [(a["id"], a["status"]) for a in eigene] == [(antrag["id"], "offen")]


@pytest.mark.performance
class TestPerformance:
    def test_clock_in_performance(self, client, auth_headers):
        """Each of the five stamp types of a day answers in under 200 ms."""
        eigenen_stempel_status(client, auth_headers)
        dauer = []
        for typ in TAGESTAKT:
            start = time.perf_counter()
            response = stempel(client, auth_headers, typ)
            dauer.append(time.perf_counter() - start)
            assert response.status_code == 200, response.text
        print("clockin ms:", [round(d * 1000, 1) for d in dauer])
        assert max(dauer) < 0.2, f"Clock-In too slow: {dauer}"

    def test_history_query_performance(self, client, auth_headers):
        """Each of five reads of a hundred entries answers in under 500 ms."""
        hilfe.stempel(*[{"stempel": lokal(TAG, 8) + timedelta(minutes=i)} for i in range(100)])
        historie(client, auth_headers, limit=100)
        dauer = []
        for _ in range(5):
            start = time.perf_counter()
            eintraege = historie(client, auth_headers, limit=100)
            dauer.append(time.perf_counter() - start)
            assert len(eintraege) == 100
        print("history ms:", [round(d * 1000, 1) for d in dauer])
        assert max(dauer) < 0.5, f"History query too slow: {dauer}"
