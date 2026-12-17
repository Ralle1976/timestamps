"""Integrationstests des Wunschberichts: SQL des Katalogs, Filter, Export, Rollen."""
import io
from datetime import date

import openpyxl
import pytest

from app.core.limiter import limiter
from tests.integration.ms3_support import count_audit, lokal
from tests.integration.wave11_buchungen_support import WUNSCHBERICHT, bericht, buchungen_anlegen
from tests.integration.wave11_support import PRUEFER_ID, pruefer_anlegen, pruefer_headers, stempel

ZEILEN = ["wochentag", "tag", "start", "ende", "dauer_stunden", "storniert", "kolonne"]


@pytest.fixture(autouse=True)
def _rate_limits_zuruecksetzen():
    limiter.reset()
    yield
    limiter.reset()


@pytest.mark.integration
def test_gruppiert_und_gefiltert_nur_eigener_mandant(client, auth_headers_admin):
    buchungen_anlegen()

    antwort = bericht(
        client,
        auth_headers_admin,
        spalten=["mitarbeiter", "auftrag", "summe_stunden", "anzahl"],
        gruppiere_nach=["mitarbeiter", "auftrag"],
        filter=[
            {"spalte": "auftrag", "operator": "contains", "wert": "Brücke"},
            {"spalte": "storniert", "operator": "eq", "wert": "nein"},
        ],
    )

    assert antwort["spalten"] == ["Mitarbeiter", "Auftrag", "Summe Stunden", "Anzahl"]
    assert antwort["zeilen"] == [["Testperson", "Brücke Mitte", "19,00", "3"]]
    assert antwort["gruppiert_nach"] == ["Mitarbeiter", "Auftrag"]
    assert antwort["zeitraum"] == "01.03.2026 – 31.03.2026"

    mit_storno = bericht(
        client, auth_headers_admin, spalten=["mitarbeiter", "summe_stunden", "anzahl"], gruppiere_nach=["mitarbeiter"]
    )
    assert mit_storno["zeilen"] == [["Testperson", "28,00", "4"]]


@pytest.mark.integration
def test_zeitfilter_und_kalender_spalten(client, auth_headers_admin):
    buchungen_anlegen()

    zeitraum = bericht(
        client,
        auth_headers_admin,
        spalten=ZEILEN,
        filter=[{"spalte": "tag", "operator": "between", "wert": "2026-03-12", "wert_2": "2026-03-14"}],
    )
    assert zeitraum["zeilen"] == [
        ["Donnerstag", "12.03.2026", "08:00", "16:30", "8,50", "nein", None],
        ["Freitag", "13.03.2026", "08:00", "10:00", "2,00", "nein", None],
        ["Samstag", "14.03.2026", "08:00", "17:00", "9,00", "ja", None],
    ]

    freitag = bericht(
        client,
        auth_headers_admin,
        spalten=ZEILEN,
        filter=[
            {"spalte": "wochentag", "operator": "in", "wert": ["Freitag"]},
            {"spalte": "kolonne", "operator": "ist_null"},
        ],
    )
    assert freitag["zeilen_anzahl"] == 1
    assert freitag["zeilen"][0][0] == "Freitag"

    kolonne = bericht(
        client,
        auth_headers_admin,
        spalten=["tag", "kolonne"],
        filter=[{"spalte": "kolonne", "operator": "nicht_null"}],
    )
    assert kolonne["zeilen"] == [["10.03.2026", "Kolonne Nord"]]

    kalender = bericht(
        client,
        auth_headers_admin,
        spalten=["monat", "woche", "jahr", "anzahl"],
        gruppiere_nach=["monat", "woche", "jahr"],
    )
    assert kalender["zeilen"] == [["März 2026", "KW 11", "2026", "4"]]


@pytest.mark.integration
def test_stempelungen_als_quelle(client, auth_headers_admin):
    stempel(
        {"stempel": lokal(date(2026, 3, 20), 23, 30), "herkunft": "manuell", "grund": "Nachtrag", "drift": 400},
        {"stempel": lokal(date(2026, 3, 20), 10, 0), "typ": "gehen"},
    )
    spalten = ["mitarbeiter", "typ", "zeit", "herkunft", "manuell", "drift_sekunden"]

    alles = bericht(client, auth_headers_admin, quelle="stempelungen", spalten=spalten)
    assert alles["zeilen"] == [
        ["Testperson", "Gehen", "10:00", "Gestempelt", "nein", None],
        ["Testperson", "Kommen", "23:30", "Manuell erfasst", "ja", "400"],
    ]

    kommen = bericht(
        client,
        auth_headers_admin,
        quelle="stempelungen",
        spalten=spalten,
        filter=[{"spalte": "typ", "operator": "eq", "wert": "Kommen"}],
    )
    assert kommen["zeilen_anzahl"] == 1
    assert kommen["zeilen"][0][1] == "Kommen"

    abends = bericht(
        client,
        auth_headers_admin,
        quelle="stempelungen",
        spalten=["zeit"],
        filter=[{"spalte": "zeit", "operator": "ge", "wert": "22:00"}],
    )
    assert abends["zeilen"] == [["23:30"]]


@pytest.mark.integration
def test_ungueltige_spezifikation_wird_422(client, auth_headers_admin):
    def post(**abweichung):
        return client.post(
            WUNSCHBERICHT,
            json={"spalten": ["mitarbeiter", "tag"], "von": "2026-03-01", "bis": "2026-03-31", **abweichung},
            headers=auth_headers_admin,
        )

    zu_lang = post(von="2025-03-01")
    assert zu_lang.status_code == 422
    assert "höchstens 366 Tage" in zu_lang.json()["detail"]

    unbekannt = post(spalten=["mitarbeiter", "lohnsatz"])
    assert unbekannt.status_code == 422
    assert unbekannt.json()["detail"] == "Unbekannte Spalte 'lohnsatz' (Spalten)."

    falsche_quelle = post(quelle="stempelungen", spalten=["leistung"])
    assert falsche_quelle.json()["detail"] == "Spalte 'Leistung' gibt es nicht bei Stempelungen (Spalten)."

    assert post(spalten=["tag; DROP TABLE zeiteintrag_leistungen"]).status_code == 422
    assert post(order_by="mitarbeiter; DROP TABLE mitarbeiter").status_code == 422
    assert "brauchen eine Gruppierung" in post(spalten=["mitarbeiter", "anzahl"]).json()["detail"]


@pytest.mark.integration
def test_export_als_pruefer_wird_auditiert(client, auth_headers):
    pruefer_anlegen()
    buchungen_anlegen()
    pruefer = pruefer_headers()
    spec = {"spalten": ["mitarbeiter", "tag", "dauer_stunden"], "von": "2026-03-01", "bis": "2026-03-31"}

    # Ohne Pruefrolle gibt es weder Katalog noch Bericht
    assert client.get(f"{WUNSCHBERICHT}/spalten", headers=auth_headers).status_code == 403
    assert client.post(WUNSCHBERICHT, json=spec, headers=auth_headers).status_code == 403

    katalog = client.get(f"{WUNSCHBERICHT}/spalten", headers=pruefer)
    assert katalog.status_code == 200
    assert len(katalog.json()["spalten"]) == 32

    csv_res = client.post(f"{WUNSCHBERICHT}/export", json={**spec, "format": "csv"}, headers=pruefer)
    assert csv_res.status_code == 200, csv_res.text
    assert csv_res.headers["content-type"] == "text/csv; charset=utf-8"
    assert "TimeStamps_Wunschbericht_20260301_20260331.csv" in csv_res.headers["content-disposition"]
    assert csv_res.headers["x-content-type-options"] == "nosniff"
    zeilen = csv_res.content.decode("utf-8-sig").splitlines()
    assert zeilen[0] == "# TimeStamps Wunschbericht - Auswertung, kein Beleg"
    assert zeilen[1] == "# Mandant: Testbetrieb"
    assert zeilen[2] == "# Zeitraum: 01.03.2026 bis 31.03.2026 (Kalendertage in Ortszeit)"
    assert zeilen[3].startswith("# Erstellt am ") and zeilen[3].endswith(" von Paula Prüfer")
    assert zeilen[7] == "# Zeilen: 4"
    assert zeilen[8:10] == ["Mitarbeiter;Tag;Stunden", "Testperson;10.03.2026;8,50"]
    assert zeilen[-1].startswith('"GoBD-Hinweis: Auswertung ohne Belegcharakter')

    xlsx = client.post(f"{WUNSCHBERICHT}/export", json={**spec, "format": "xlsx"}, headers=pruefer)
    assert xlsx.status_code == 200 and xlsx.content.startswith(b"PK\x03\x04")
    blatt = openpyxl.load_workbook(io.BytesIO(xlsx.content)).active
    assert [blatt.cell(9, spalte).value for spalte in (1, 2, 3)] == ["Mitarbeiter", "Tag", "Stunden"]
    assert [blatt.cell(10, spalte).value for spalte in (1, 2, 3)] == ["Testperson", "10.03.2026", 8.5]

    pdf = client.post(f"{WUNSCHBERICHT}/export", json={**spec, "format": "pdf"}, headers=pruefer)
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    assert pdf.headers["content-type"] == "application/pdf"

    assert count_audit("analytics_export", PRUEFER_ID) == 3
    # Die Ausnahme gilt nur der Auswertung; sonstiges Schreiben bleibt gesperrt
    assert client.post("/api/v1/korrekturen", json={}, headers=pruefer).status_code == 403
