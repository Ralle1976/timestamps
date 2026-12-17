"""Gemeinsame Beispiele der BMF-Tests: ein gueltiges Import-Dokument und der daraus entstandene Stand."""
from datetime import date, datetime, timezone

from app.services.bmf_registry import (
    Bestaetigung,
    BmfVersion,
    dokument_pruefen,
    pruefsumme_berechnen,
    standard_version,
)

STANDARD = standard_version()


def dokument(**aenderungen):
    """Ein gueltiges Import-Dokument ohne Inland-Zeile (AT, Paris)."""
    eintraege = {
        "kennung": "bmf-ausland-2027",
        "gueltig_ab": "2027-01-01",
        "stand_datum": "2026-12-04",
        "quelle_hinweis": "BMF-Schreiben vom 04.12.2026",
        "pauschalen": [
            {
                "code": "AT",
                "land": "Österreich",
                "vma_24h_eur": "52.00",
                "vma_8h_eur": "34.00",
                "uebernachtung_eur": "120.00",
            },
            {
                "code": "FR-PARIS",
                "land": "Frankreich",
                "stadt": "Paris",
                "vma_24h_eur": 60,
                "vma_8h_eur": "40,50",
                "uebernachtung_eur": 165,
            },
        ],
    }
    eintraege.update(aenderungen)
    return eintraege


def version(**aenderungen):
    """Tabellenstand aus `dokument()`, Quelle `url`."""
    _, saetze = dokument_pruefen(dokument())
    felder = {
        "kennung": "bmf-ausland-2027",
        "gueltig_ab": date(2027, 1, 1),
        "stand_datum": date(2026, 12, 4),
        "quelle_hinweis": "BMF-Schreiben vom 04.12.2026",
        "quelle_url": None,
        "quelle_typ": "url",
        "pauschalen": tuple(saetze),
        "pruefsumme": pruefsumme_berechnen(saetze),
    }
    felder.update(aenderungen)
    return BmfVersion(**felder)


def bestaetigt(jahr, stand):
    """Jaehrige Bestaetigung genau dieses Standes (Kennung und Pruefsumme)."""
    return Bestaetigung(
        jahr=jahr,
        kennung=stand.kennung,
        pruefsumme=stand.pruefsumme,
        bestaetigt_am=datetime(2026, 12, 10, 9, 30, tzinfo=timezone.utc),
        bestaetigt_von=None,
    )
