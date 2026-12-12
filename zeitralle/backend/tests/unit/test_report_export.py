"""CSV-/PDF-Monatsbericht und Download-Header: Offline, deterministisch,
formula-injection-frei, ohne kaputte negative Zahlen.
"""
from datetime import date, datetime, timezone
from decimal import Decimal
from uuid import uuid4

import pytest

from app.services.analytics_auswertung import MitarbeiterKennzahlen, SummenKennzahlen
from app.services.report_csv import monatsbericht_csv
from app.services.report_pdf import monatsbericht_pdf
from app.utils.download_headers import content_disposition, dezimal_de


def kennzahlen(**overrides) -> MitarbeiterKennzahlen:
    basis = dict(
        user_id=uuid4(),
        name="Max Mustermann",
        personalnummer="0042",
        kolonne_id=None,
        soll_stunden=Decimal("160.00"),
        ist_stunden=Decimal("156.00"),
        saldo_stunden=Decimal("-4.00"),
        kumulativ_saldo_stunden=Decimal("6.00"),
        urlaub_stunden=Decimal("8.00"),
        krank_stunden=Decimal("0.00"),
        nacht_stunden=Decimal("2.50"),
        sonntag_stunden=Decimal("1.00"),
        feiertag_stunden=Decimal("0.00"),
        pausen_verstoesse=1,
        tages_verstoesse=0,
        ruhezeit_verstoesse=0,
        tage=20,
        compliance_status="rot",
        warnungen=("ArbZG §4: Testhinweis",),
    )
    basis.update(overrides)
    return MitarbeiterKennzahlen(**basis)


def summe(rows) -> SummenKennzahlen:
    return SummenKennzahlen(
        soll_stunden=sum((k.soll_stunden for k in rows), Decimal("0")),
        ist_stunden=sum((k.ist_stunden for k in rows), Decimal("0")),
        saldo_stunden=sum((k.saldo_stunden for k in rows), Decimal("0")),
        kumulativ_saldo_stunden=sum((k.kumulativ_saldo_stunden for k in rows), Decimal("0")),
        urlaub_stunden=sum((k.urlaub_stunden for k in rows), Decimal("0")),
        krank_stunden=sum((k.krank_stunden for k in rows), Decimal("0")),
        nacht_stunden=sum((k.nacht_stunden for k in rows), Decimal("0")),
        sonntag_stunden=sum((k.sonntag_stunden for k in rows), Decimal("0")),
        feiertag_stunden=sum((k.feiertag_stunden for k in rows), Decimal("0")),
        pausen_verstoesse=sum(k.pausen_verstoesse for k in rows),
        tages_verstoesse=sum(k.tages_verstoesse for k in rows),
        ruhezeit_verstoesse=sum(k.ruhezeit_verstoesse for k in rows),
        mitarbeiter=len(rows),
        compliance_status="rot",
    )


# =============================================================================
# CSV
# =============================================================================


def test_csv_kopf_bom_semikolon_und_crlf():
    inhalt = monatsbericht_csv([kennzahlen()], "11/2026")

    assert inhalt.startswith(b"\xef\xbb\xbf")
    text = inhalt.decode("utf-8-sig")
    assert text.split("\r\n")[0].startswith("Personalnummer;Mitarbeiter;Zeitraum;")
    assert "\r\n" in text


def test_csv_dezimalkomma_und_negative_zahlen():
    text = monatsbericht_csv([kennzahlen()], "11/2026").decode("utf-8-sig")
    zeile = text.split("\r\n")[1]

    assert ";160,00;156,00;-4,00;6,00;" in zeile
    assert "';-4,00" not in zeile


def test_csv_name_mit_formel_wird_entschaerft():
    text = monatsbericht_csv(
        [kennzahlen(name="=HYPERLINK(\"http://evil\")")], "11/2026"
    ).decode("utf-8-sig")

    assert "'=HYPERLINK" in text
    assert "\r\n=HYPERLINK" not in text


def test_csv_compliance_text_ist_lesbar():
    text = monatsbericht_csv([kennzahlen()], "11/2026").decode("utf-8-sig")

    assert "rot (ArbZG-Verstoss)" in text


# =============================================================================
# PDF
# =============================================================================

def _pdf(rows=None, erstellt=None, titel="TimeStamps Monatsbericht"):
    rows = rows if rows is not None else [kennzahlen()]
    return monatsbericht_pdf(
        titel=titel,
        zeitraum_label="11/2026",
        von=date(2026, 11, 1),
        bis=date(2026, 11, 30),
        mandant="Muster GmbH",
        kennzahlen=rows,
        summe=summe(rows),
        erstellt_am=erstellt or datetime(2026, 11, 26, 22, 0, tzinfo=timezone.utc),
    )


def test_pdf_ist_ein_gueltiges_dokument():
    inhalt = _pdf()

    assert inhalt.startswith(b"%PDF-")
    assert b"%%EOF" in inhalt[-1024:]


def test_pdf_enthaelt_titel_mandant_und_mitarbeiter():
    inhalt = _pdf()

    assert b"TimeStamps Monatsbericht" in inhalt
    assert b"Muster GmbH" in inhalt
    assert b"Max Mustermann" in inhalt


def test_pdf_ist_deterministisch_bei_gleichem_zeitstempel():
    assert _pdf() == _pdf()


def test_pdf_umlaut_als_latin1_byte():
    inhalt = _pdf([kennzahlen(name="Jürgen Müller")])

    # reportlab schreibt Latin-1-Bytes im PDF-String als Oktal-Escape
    assert b"J\\374rgen M\\374ller" in inhalt


def test_pdf_paginiert_bei_vielen_mitarbeitern():
    rows = [kennzahlen(name=f"Mitarbeiter {i:02d}", personalnummer=f"{i:03d}") for i in range(80)]
    inhalt = _pdf(rows)

    assert b"Seite 2" in inhalt


def test_pdf_zeigt_arbzg_hinweis_bei_verstoessen():
    inhalt = _pdf()

    assert b"ArbZG-Auffaelligkeiten" in inhalt


# =============================================================================
# Header + Dezimalformat
# =============================================================================


def test_content_disposition_ist_injektionsfrei():
    header = content_disposition('Bericht\r\nX-Evil: 1 "quote".pdf')

    assert "\r" not in header
    assert "\n" not in header
    assert header.startswith("attachment; filename=")
    assert "filename*=UTF-8''" in header
    assert '\\"' not in header.split("filename*=")[0]


def test_content_disposition_kodiert_umlaute():
    header = content_disposition("Monatsbericht_Müller.pdf")

    assert 'filename="Monatsbericht_M_ller.pdf"' in header
    assert "M%C3%BCller.pdf" in header


@pytest.mark.parametrize(
    "wert,erwartet",
    [("12.5", "12,50"), (Decimal("-2.5"), "-2,50"), (0, "0,00")],
)
def test_dezimal_de(wert, erwartet):
    assert dezimal_de(wert) == erwartet
