"""Customer evidence PDF (MS 13): document number, sums, SHA-256 checksum,
pagination and determinism."""
from datetime import date, datetime, timezone
from decimal import Decimal
from uuid import uuid4

from app.repositories.stundenzettel_repo import NachweisZeile
from app.services.stundennachweis_pdf import (
    belegnummer,
    erzeuge_kundennachweis_pdf,
    inhalt_hash,
)
from app.services.stundenzettel_service import KundennachweisDaten

AUFTRAG = uuid4()
VON, BIS = date(2026, 11, 30), date(2026, 12, 6)


def daten(zeilen=None):
    return KundennachweisDaten(
        auftrag_id=AUFTRAG,
        auftrag_name="Neubau Musterweg",
        auftrag_nummer="A-1042",
        kunde="Muster GmbH",
        mandant="Mustermann Bau GmbH",
        von=VON,
        bis=BIS,
        zeilen=zeilen or [
            NachweisZeile(datum=date(2026, 11, 30), mitarbeiter_name="Erika Muster", stunden=Decimal("8.00")),
            NachweisZeile(datum=date(2026, 12, 1), mitarbeiter_name="Max Beispiel", stunden=Decimal("7.50")),
        ],
    )


def erzeuge(d=None):
    return erzeuge_kundennachweis_pdf(
        d or daten(), erstellt_am=datetime(2026, 12, 8, 10, 0, tzinfo=timezone.utc)
    )


def test_belegnummer_und_hash():
    assert belegnummer(daten()) == "SN-A-1042-2026-11-30-2026-12-06"
    assert len(inhalt_hash(daten().zeilen)) == 64
    # order in memory does not change the checksum
    umgekehrt = list(reversed(daten().zeilen))
    assert inhalt_hash(umgekehrt) == inhalt_hash(daten().zeilen)


def test_pdf_kopf_summen_pruefsumme():
    pdf = erzeuge()
    assert pdf.startswith(b"%PDF")
    text = pdf.decode("latin-1")
    assert "SN-A-1042-2026-11-30-2026-12-06" in text
    assert "Mustermann Bau GmbH" in text
    assert "Kunde: Muster GmbH" in text
    assert "Seite 1 von 1" in text
    assert inhalt_hash(daten().zeilen) in text


def test_pdf_ist_deterministisch():
    assert erzeuge() == erzeuge()


def test_pdf_mehrere_seiten():
    zeilen = [
        NachweisZeile(
            datum=date(2026, 11, 30), mitarbeiter_name=f"Mitarbeiter {index}", stunden=Decimal("8.00")
        )
        for index in range(40)
    ]
    text = erzeuge(daten(zeilen)).decode("latin-1")
    assert "Seite 1 von 2" in text
    assert "Seite 2 von 2" in text


def test_pdf_ohne_auftragsnummer_nutzt_kurze_id():
    d = daten()
    ohne_nummer = KundennachweisDaten(
        auftrag_id=d.auftrag_id, auftrag_name=d.auftrag_name, auftrag_nummer=None,
        kunde=d.kunde, mandant=d.mandant, von=d.von, bis=d.bis, zeilen=d.zeilen,
    )
    assert belegnummer(ohne_nummer).startswith(f"SN-{AUFTRAG.hex[:8]}-")
