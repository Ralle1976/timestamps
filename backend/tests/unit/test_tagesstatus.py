"""Tagesstatus der Team-Matrix: Prioritaet, Fehlbuchungen, Export-Sperre."""
from datetime import date, datetime
from types import SimpleNamespace
from zoneinfo import ZoneInfo

from app.services.tagesstatus import abwesenheit_fuer_tag, bewerte_tag

BERLIN = ZoneInfo("Europe/Berlin")
TAG = date(2026, 1, 5)  # Montag
JETZT = datetime(2026, 1, 5, 20, 0, tzinfo=BERLIN)


def eintrag(typ: str, stunde: int, minute: int = 0, tag: date = TAG):
    return SimpleNamespace(
        typ=typ,
        timestamp=datetime(tag.year, tag.month, tag.day, stunde, minute, tzinfo=BERLIN),
    )


def bewerte(entries, *, tag=TAG, **kwargs):
    return bewerte_tag(
        tag=tag,
        heute=TAG,
        eintraege_des_tages=list(entries),
        eintraege_fuer_pairing=list(entries),
        jetzt=JETZT,
        **kwargs,
    )


def test_wochenende_ohne_stempel_ist_frei():
    ergebnis = bewerte([], tag=date(2026, 1, 3))  # Samstag
    assert ergebnis["status"] == "frei"
    assert ergebnis["fehlbuchungen"] == []


def test_zukunft_ist_keine_fehlbuchung():
    ergebnis = bewerte_tag(
        tag=date(2026, 1, 6),
        heute=TAG,
        eintraege_des_tages=[],
        eintraege_fuer_pairing=[],
        jetzt=JETZT,
    )
    assert ergebnis["status"] == "zukunft"
    assert ergebnis["fehlbuchungen"] == []


def test_arbeitstag_ohne_stempel_ist_fehlbuchung():
    ergebnis = bewerte([])
    assert ergebnis["status"] == "fehlt"
    assert any("ohne Stempel" in text for text in ergebnis["fehlbuchungen"])


def test_genehmigte_abwesenheit_ueberstimmt_fehlbuchung():
    antrag = SimpleNamespace(typ="urlaub", status="genehmigt", von_datum=TAG, bis_datum=TAG)
    ergebnis = bewerte([], abwesenheit=abwesenheit_fuer_tag([antrag], TAG))
    assert ergebnis["status"] == "abwesend"
    assert ergebnis["fehlbuchungen"] == []


def test_vollstaendige_schicht_mit_pause():
    ergebnis = bewerte(
        [
            eintrag("kommen", 8),
            eintrag("pause_start", 12),
            eintrag("pause_ende", 12, 30),
            eintrag("gehen", 16, 30),
        ]
    )
    assert ergebnis["status"] == "vollstaendig"
    assert ergebnis["netto_sekunden"] == 8 * 3600
    assert ergebnis["fehlbuchungen"] == []
    assert ergebnis["export_gesperrt"] is False


def test_offene_schicht_wird_als_offen_markiert():
    ergebnis = bewerte([eintrag("kommen", 8)])
    assert ergebnis["status"] == "offen"
    assert any("Offene Schicht" in text for text in ergebnis["fehlbuchungen"])


def test_gehen_ohne_kommen_ist_unvollstaendig():
    ergebnis = bewerte([eintrag("gehen", 17)])
    assert ergebnis["status"] == "unvollstaendig"
    assert any("Gehen ohne Kommen" in text for text in ergebnis["fehlbuchungen"])


def test_mehr_als_zehn_stunden_ist_arbzg_verstoss():
    ergebnis = bewerte([eintrag("kommen", 6), eintrag("gehen", 17)])
    assert ergebnis["status"] == "arbzg"
    assert any("10-Stunden-Grenze" in text for text in ergebnis["hinweise"])


def test_fehlende_pause_ist_arbzg_verstoss():
    ergebnis = bewerte([eintrag("kommen", 8), eintrag("gehen", 15)])
    assert ergebnis["status"] == "arbzg"
    assert any("Pause" in text and "vorgeschrieben" in text for text in ergebnis["hinweise"])


def test_offener_korrekturantrag_sperrt_export():
    ergebnis = bewerte(
        [eintrag("kommen", 8), eintrag("gehen", 16)],
        offene_korrekturen=1,
    )
    assert ergebnis["export_gesperrt"] is True
    assert "Korrekturantrag" in ergebnis["export_sperre_grund"]
