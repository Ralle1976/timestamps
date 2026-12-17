"""Integrationstests der Audit-Forensik: SQL der Lader, Zeitachse, Mandant, Rollen."""
from datetime import date, datetime, timezone

import pytest

from app.core.limiter import limiter
from tests.integration.db_support import ADMIN_ID, OTHER_TENANT_ID, USER_ID
from tests.integration.ms3_support import lokal
from tests.integration.wave11_historie_support import kontobewegung, stammdaten, vier_augen
from tests.integration.wave11_support import (
    FORENSIK,
    FREMD_PERSON_ID,
    MAERZ,
    abschluss,
    forensik,
    fremde_person_anlegen,
    korrektur,
    pruefer_anlegen,
    pruefer_headers,
    satz_aenderung,
    stempel,
)


@pytest.fixture(autouse=True)
def _rate_limits_zuruecksetzen():
    limiter.reset()
    yield
    limiter.reset()


@pytest.mark.integration
def test_satz_nach_festschreibung_und_abschluss_auf_einer_achse(client, auth_headers_admin):
    abschluss(festgeschrieben=datetime(2026, 4, 5, 10, 0, tzinfo=timezone.utc))
    satz_aenderung(geaendert=datetime(2026, 4, 10, 9, 0, tzinfo=timezone.utc), wirksam=date(2026, 3, 1))

    antwort = forensik(client, auth_headers_admin, von="2026-04-01", bis="2026-04-30")

    satz, monat = antwort["ereignisse"]
    assert [e["typ"] for e in antwort["ereignisse"]] == ["satz", "abschluss"]
    assert satz["titel"] == "Stundensatz geändert"
    assert satz["mitarbeiter_id"] == str(USER_ID)
    assert satz["mitarbeiter_name"] == "Testperson"
    assert satz["akteur_name"] == "Testperson"
    assert satz["wirksam_ab"] == "2026-03-01"
    assert satz["details"] == {"Lohnsatz": "– → 12,50 €"}
    assert [(a["code"], a["grad"]) for a in satz["anomalien"]] == [
        ("NACH_FESTSCHREIBUNG", "hoch"),
        ("RUECKWIRKEND", "mittel"),
    ]
    assert satz["anomalien"][0]["text"] == (
        "Wirksam ab 01.03.2026, der Monat wurde am 05.04.2026 12:00 festgeschrieben - danach erfasst."
    )
    assert monat["titel"] == "Monatsabschluss festgeschrieben: März 2026"
    assert monat["details"] == {"Monat": "März 2026", "Stufe": "lohn"}
    assert antwort["anzahl_nach_anomalie"] == {"NACH_FESTSCHREIBUNG": 1, "RUECKWIRKEND": 1}

    # Zeitachse ist die Erfassungszeit: im Maerz steht der Satz nicht, er wurde erst im April erfasst
    assert forensik(client, auth_headers_admin)["ereignisse"] == []


@pytest.mark.integration
def test_nachtstempel_grenzen_und_vorselektion(client, auth_headers_admin):
    tag = date(2026, 3, 20)
    stempel(
        {"stempel": lokal(tag, 23, 30)},
        {"stempel": lokal(tag, 3, 59)},
        {"stempel": lokal(tag, 4, 0)},
        {"stempel": lokal(tag, 22, 59)},
        {"stempel": lokal(tag, 10, 0), "drift": 400},
        {"stempel": lokal(tag, 9, 0), "drift": -120},
    )
    zeitraum = {"von": "2026-03-20", "bis": "2026-03-20"}

    alles = forensik(client, auth_headers_admin, **zeitraum)
    nur_hinweise = forensik(client, auth_headers_admin, nur_anomalien="true", **zeitraum)

    assert alles["gesamt"] == 6
    assert alles["limit_erreicht"] is False
    funde = {e["details"]["Stempelzeit"]: [a["code"] for a in e["anomalien"]] for e in alles["ereignisse"]}
    assert funde == {
        "20.03.2026 23:30": ["NACHTSTEMPEL"],
        "20.03.2026 03:59": ["NACHTSTEMPEL"],
        "20.03.2026 04:00": [],
        "20.03.2026 22:59": [],
        "20.03.2026 10:00": ["DRIFT_SPITZE"],
        "20.03.2026 09:00": [],
    }
    drift = next(e for e in alles["ereignisse"] if e["details"]["Stempelzeit"] == "20.03.2026 10:00")
    assert drift["anomalien"][0]["text"] == "Geraete-Uhr +400 Sekunden neben der Serverzeit (Schwelle 300 s)."

    # Die Vorselektion in SQL muss am Rand (3:59 ja, 4:00 nein, Ortszeit statt UTC) dieselben Stempel treffen
    assert nur_hinweise["gesamt"] == 3
    assert nur_hinweise["anzahl_nach_anomalie"] == alles["anzahl_nach_anomalie"] == {
        "DRIFT_SPITZE": 1,
        "NACHTSTEMPEL": 2,
    }
    assert nur_hinweise["schwellen"]["drift_sec"] == 300


@pytest.mark.integration
def test_nachtrag_stornoserie_und_eigenentscheid(client, auth_headers_admin):
    ids = stempel(
        {
            "stempel": lokal(date(2026, 3, 2), 8, 0),
            "erstellt": lokal(date(2026, 3, 6), 8, 0),
            "herkunft": "manuell",
            "grund": "Nachtrag Kran",
        },
        *[
            {
                "stempel": lokal(date(2026, 3, 15), 8, 0),
                "storniert": True,
                "storniert_am": lokal(date(2026, 3, 16), 9, 10 * nummer),
                "storniert_von": ADMIN_ID,
                "storno_grund": "Doppelt",
            }
            for nummer in range(3)
        ],
    )
    korrektur(
        ids[0], gestellt=lokal(date(2026, 3, 17), 10, 0), entschieden=lokal(date(2026, 3, 18), 10, 0)
    )

    antwort = forensik(client, auth_headers_admin)

    ereignisse = antwort["ereignisse"]
    assert [e["typ"] for e in ereignisse] == [
        "entscheidung", "korrektur", "storno", "storno", "storno", "stempel", "stempel", "stempel", "stempel",
    ]
    entscheidung, antrag, stornos = ereignisse[0], ereignisse[1], ereignisse[2:5]
    assert entscheidung["titel"] == "Korrekturantrag freigegeben: Zeitstempel"
    assert entscheidung["details"] == {
        "Feld": "Zeitstempel",
        "Antrag": "17.03.2026 10:00",
        "Entscheidung": "freigegeben",
    }
    assert [a["code"] for a in entscheidung["anomalien"]] == ["EIGENENTSCHEID"]
    assert antrag["titel"] == "Korrekturantrag gestellt: Zeitstempel"
    assert antrag["details"] == {
        "Feld": "Zeitstempel",
        "Alt": "02.03.2026 08:00",
        "Neu": "02.03.2026 07:45",
        "Grund": "Uhr verrutscht",
    }
    assert {a["text"] for e in stornos for a in e["anomalien"]} == {
        "3 Stornos desselben Akteurs innerhalb von 20 Minuten."
    }
    nachgetragen = ereignisse[-1]
    assert nachgetragen["titel"] == "Stempel Kommen nachgetragen"
    assert [a["text"] for a in nachgetragen["anomalien"]] == [
        "Stempelzeit 02.03.2026 08:00, erst 4 Tage spaeter erfasst."
    ]
    assert nachgetragen["details"] == {
        "Stempelart": "Kommen",
        "Stempelzeit": "02.03.2026 08:00",
        "Herkunft": "Manuell erfasst",
        "Grund": "Nachtrag Kran",
    }
    assert antwort["anzahl_nach_anomalie"] == {
        "EIGENENTSCHEID": 1,
        "HAEUFUNG_STORNO": 3,
        "SPAET_ERFASST": 1,
    }

    gefiltert = forensik(client, auth_headers_admin, typen="storno,entscheidung")
    assert gefiltert["anzahl_nach_typ"] == {"entscheidung": 1, "storno": 3}


@pytest.mark.integration
def test_mandantentrennung_und_rollen(client, auth_headers, auth_headers_admin):
    pruefer_anlegen()
    fremde_person_anlegen()
    stempel(
        {"stempel": lokal(date(2026, 3, 20), 8, 0)},
        {"stempel": lokal(date(2026, 3, 20), 8, 0), "user": FREMD_PERSON_ID, "tenant": OTHER_TENANT_ID},
    )
    satz_aenderung(
        geaendert=datetime(2026, 3, 20, 9, 0, tzinfo=timezone.utc),
        wirksam=date(2026, 3, 1),
        user=FREMD_PERSON_ID,
        tenant=OTHER_TENANT_ID,
        akteur=FREMD_PERSON_ID,
    )
    abschluss(
        festgeschrieben=datetime(2026, 3, 20, 9, 0, tzinfo=timezone.utc),
        user=FREMD_PERSON_ID,
        tenant=OTHER_TENANT_ID,
        von=FREMD_PERSON_ID,
    )
    # dieselben Zeitraeume in den uebrigen Quellen des Fremdmandanten
    fremd = {"user": FREMD_PERSON_ID, "tenant": OTHER_TENANT_ID}
    fremder_stempel = stempel({"stempel": lokal(date(2026, 3, 2), 8, 0), **fremd})[0]
    stempel(
        {
            "stempel": lokal(date(2026, 3, 3), 8, 0),
            "storniert": True,
            "storniert_am": lokal(date(2026, 3, 20), 9, 0),
            "storniert_von": FREMD_PERSON_ID,
            "storno_grund": "Doppelt",
            **fremd,
        }
    )
    korrektur(
        fremder_stempel,
        gestellt=lokal(date(2026, 3, 20), 9, 30),
        entschieden=lokal(date(2026, 3, 20), 9, 45),
        **fremd,
    )
    vier_augen(ziel=FREMD_PERSON_ID, tenant=OTHER_TENANT_ID, angefordert_am=lokal(date(2026, 3, 20), 10, 0))
    stammdaten(geaendert=lokal(date(2026, 3, 20), 10, 30), **fremd)
    kontobewegung(erfasst=lokal(date(2026, 3, 20), 11, 0), **fremd)

    assert client.get(FORENSIK, params=MAERZ, headers=auth_headers).status_code == 403
    for headers in (auth_headers_admin, pruefer_headers()):
        antwort = forensik(client, headers)
        assert antwort["gesamt"] == 1
        assert antwort["ereignisse"][0]["mitarbeiter_name"] == "Testperson"

    zu_lang = client.get(
        FORENSIK, params={"von": "2025-03-01", "bis": "2026-03-31"}, headers=auth_headers_admin
    )
    assert zu_lang.status_code == 422
    assert "366 Tage" in zu_lang.json()["detail"]
    unbekannt = client.get(FORENSIK, params={**MAERZ, "typen": "stempel,hack"}, headers=auth_headers_admin)
    assert unbekannt.status_code == 422
    assert unbekannt.json()["detail"] == "Unbekannte Ereignistypen: hack"
