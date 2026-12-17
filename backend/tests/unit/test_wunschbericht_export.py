"""Unit-Tests fuer den Wunschbericht-Export: Hinweiskopf, Formate, Audit-Eintrag."""
import io
from datetime import date, datetime
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

import openpyxl
import pytest

from app.schemas.wunschbericht import WunschberichtExport, WunschberichtFilter
from app.services import wunschbericht_export as export_mod
from app.services.wunschbericht_export import export_wunschbericht, filter_text, hinweiskopf
from app.services.wunschbericht_service import pruefen

TENANT, AKTEUR = uuid4(), uuid4()
VON, BIS = date(2026, 3, 1), date(2026, 3, 31)
ZEILEN = [
    ("Ana Archer", "Brücke", Decimal("7.5"), None),
    ("Bo Bauer", None, Decimal("2.25"), True),
]
KOPF_TITEL = "TimeStamps Wunschbericht - Auswertung, kein Beleg"


def _spec(**kwargs):
    return WunschberichtExport(
        **{"spalten": ["mitarbeiter", "auftrag", "dauer_stunden", "storniert"], "von": VON, "bis": BIS, **kwargs}
    )


class _Db:
    def __init__(self):
        self.commits = 0

    async def commit(self):
        self.commits += 1


class _AuditRepo:
    """Protokolliert die Argumente, statt in die Datenbank zu schreiben."""

    eintraege = []

    def __init__(self, db):
        self.db = db

    async def log(self, **kwargs):
        self.eintraege.append(kwargs)


@pytest.fixture
def aufgesetzt(monkeypatch):
    async def _laden(db, *, tenant_id, spec):
        return pruefen(spec), list(ZEILEN)

    async def _mandant(db, tenant_id):
        return "Bau GmbH"

    monkeypatch.setattr(export_mod, "lade_zeilen", _laden)
    monkeypatch.setattr(export_mod, "_mandant", _mandant)
    monkeypatch.setattr(export_mod, "AuditRepo", _AuditRepo)
    _AuditRepo.eintraege = []
    request = SimpleNamespace(client=SimpleNamespace(host="203.0.113.9"), headers={"User-Agent": "pytest"})
    konto = SimpleNamespace(
        user_id=AKTEUR,
        mitarbeiter=SimpleNamespace(vorname="Prüf", nachname="In", name="pruefer"),
    )
    return _Db(), request, konto


async def test_csv_hat_hinweiskopf_und_gobd_fuss(aufgesetzt):
    db, request, konto = aufgesetzt

    inhalt, name, typ = await export_wunschbericht(
        db, request=request, current_user=konto, tenant_id=TENANT, spec=_spec()
    )

    zeilen = inhalt.decode("utf-8-sig").splitlines()
    assert (name, typ) == ("TimeStamps_Wunschbericht_20260301_20260331.csv", "text/csv; charset=utf-8")
    assert zeilen[0] == f"# {KOPF_TITEL}"
    assert "# Mandant: Bau GmbH" in zeilen
    assert "# Zeitraum: 01.03.2026 bis 31.03.2026 (Kalendertage in Ortszeit)" in zeilen
    assert zeilen[3].startswith("# Erstellt am ") and zeilen[3].endswith(" von Prüf In")
    # ein Semikolon im Kopf ist ein CSV-Trenner; die Zeile steht darum in Anfuehrungszeichen
    assert zeilen[4] == '"# Quelle: Buchungen; Spalten: Mitarbeiter, Auftrag, Stunden, Storniert"'
    assert zeilen[5:8] == ["# Gruppierung: keine", "# Filter: keine", "# Zeilen: 2"]
    assert zeilen[8] == "Mitarbeiter;Auftrag;Stunden;Storniert"
    assert zeilen[9:11] == ["Ana Archer;Brücke;7,50;", "Bo Bauer;;2,25;ja"]
    assert zeilen[-1].startswith('"GoBD-Hinweis: Auswertung ohne Belegcharakter')


async def test_export_wird_auditiert_und_committet(aufgesetzt):
    db, request, konto = aufgesetzt

    await export_wunschbericht(db, request=request, current_user=konto, tenant_id=TENANT, spec=_spec())

    assert db.commits == 1
    eintrag = _AuditRepo.eintraege[0]
    assert eintrag["aktion"] == "analytics_export"
    assert eintrag["entitaet_typ"] == "wunschbericht"
    assert (eintrag["user_id"], eintrag["entitaet_id"], eintrag["tenant_id"]) == (AKTEUR, AKTEUR, TENANT)
    assert eintrag["ip_adresse"] == "203.0.113.9"
    assert eintrag["user_agent"] == "pytest"
    assert eintrag["neuer_wert"] == {
        "format": "csv",
        "quelle": "buchungen",
        "von": "2026-03-01",
        "bis": "2026-03-31",
        "spalten": ["mitarbeiter", "auftrag", "dauer_stunden", "storniert"],
        "gruppiere_nach": [],
        "filter_anzahl": 0,
        "zeilen": 2,
    }


async def test_xlsx_haelt_zahlen_numerisch(aufgesetzt):
    db, request, konto = aufgesetzt

    inhalt, name, typ = await export_wunschbericht(
        db, request=request, current_user=konto, tenant_id=TENANT, spec=_spec(format="xlsx")
    )

    assert (name, typ) == (
        "TimeStamps_Wunschbericht_20260301_20260331.xlsx",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    ws = openpyxl.load_workbook(io.BytesIO(inhalt)).active
    assert ws.title == "Wunschbericht"
    assert ws.cell(1, 1).value == KOPF_TITEL
    assert ws.cell(8, 1).value == "Zeilen: 2"
    assert ws.cell(9, 1).value == "Mitarbeiter"
    assert (ws.cell(10, 1).value, ws.cell(10, 3).value) == ("Ana Archer", 7.5)
    assert (ws.cell(11, 2).value, ws.cell(11, 4).value) == (None, "ja")
    assert str(ws.cell(12, 1).value).startswith("GoBD-Hinweis")


async def test_pdf_beginnt_mit_kopf(aufgesetzt):
    db, request, konto = aufgesetzt

    inhalt, name, typ = await export_wunschbericht(
        db, request=request, current_user=konto, tenant_id=TENANT, spec=_spec(format="pdf")
    )

    assert (name, typ) == ("TimeStamps_Wunschbericht_20260301_20260331.pdf", "application/pdf")
    assert inhalt.startswith(b"%PDF")
    assert db.commits == 1


def test_hinweiskopf_beschreibt_die_spezifikation():
    spec = _spec(
        spalten=["mitarbeiter", "auftrag", "summe_stunden", "storniert"],
        gruppiere_nach=["mitarbeiter", "auftrag", "storniert"],
        filter=[
            WunschberichtFilter(spalte="auftrag", operator="contains", wert="Brücke"),
            WunschberichtFilter(spalte="dauer_stunden", operator="between", wert=1, wert_2=8),
        ],
    )

    kopf = hinweiskopf(
        mandant="Bau GmbH",
        akteur="Prüf In",
        erstellt=datetime(2026, 4, 1, 9, 5),
        spec=spec,
        spalten=pruefen(spec).spalten,
        zeilen=12,
        zusatz="Zusatz",
    )

    assert kopf[0] == KOPF_TITEL
    assert kopf[1:4] == [
        "Mandant: Bau GmbH",
        "Zeitraum: 01.03.2026 bis 31.03.2026 (Kalendertage in Ortszeit)",
        "Erstellt am 01.04.2026 um 09:05 Uhr von Prüf In",
    ]
    assert kopf[4] == "Quelle: Buchungen; Spalten: Mitarbeiter, Auftrag, Summe Stunden, Storniert"
    assert kopf[5:8] == [
        "Gruppierung: Mitarbeiter, Auftrag, Storniert",
        "Filter: Auftrag enthält Brücke; Stunden zwischen 1 und 8",
        "Zeilen: 12",
    ]
    assert kopf[8:] == ["Zusatz"]
    assert hinweiskopf(
        mandant="Bau GmbH",
        akteur=None,
        erstellt=datetime(2026, 4, 1, 9, 5),
        spec=_spec(),
        spalten=pruefen(_spec()).spalten,
        zeilen=0,
    )[3].endswith(" von unbekannt")


def test_filter_text_je_wertform():
    def _text(operator, wert=None, wert_2=None):
        return filter_text(WunschberichtFilter(spalte="wochentag", operator=operator, wert=wert, wert_2=wert_2))

    assert _text("ist_null") == "Wochentag ist leer"
    assert _text("nicht_null") == "Wochentag ist nicht leer"
    assert _text("eq", "Montag") == "Wochentag ist Montag"
    assert _text("in", ["Montag", "Freitag"]) == "Wochentag ist eines von Montag, Freitag"
    assert filter_text(
        WunschberichtFilter(spalte="tag", operator="between", wert="2026-03-10", wert_2="2026-03-20")
    ) == "Tag zwischen 2026-03-10 und 2026-03-20"


def test_filter_text_im_kopf_ist_begrenzt():
    """Der Kopf des Exports hat endlich Platz: lange Listen und Werte werden abgekuerzt."""
    def _text(operator, **werte):
        return filter_text(WunschberichtFilter(spalte="wochentag", operator=operator, **werte))

    assert _text("in", wert=[f"Tag {n}" for n in range(100)]) == (
        "Wochentag ist eines von Tag 0, Tag 1, Tag 2, Tag 3, Tag 4, Tag 5, Tag 6, Tag 7, "
        "Tag 8, Tag 9, … (90 weitere)"
    )
    assert _text("eq", wert="T" * 200) == "Wochentag ist " + "T" * 60 + "…"
