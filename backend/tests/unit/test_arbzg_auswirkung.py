"""ArbZG-Auswirkung einer Nachkorrektur (§3/§4/§5)."""
from datetime import date, datetime
from types import SimpleNamespace
from zoneinfo import ZoneInfo

from app.services.arbzg_auswirkung import arbzg_auswirkung, tagessummen

BERLIN = ZoneInfo("Europe/Berlin")
TAG = date(2026, 1, 5)


def eintrag(typ: str, stunde: int, minute: int = 0):
    return SimpleNamespace(
        typ=typ,
        timestamp=datetime(TAG.year, TAG.month, TAG.day, stunde, minute, tzinfo=BERLIN),
    )


def schicht(start=8, ende=16, pause_minuten=30):
    """Kommen, Pause, Pause-Ende, Gehen."""
    pause_start = start + 4
    return [
        eintrag("kommen", start),
        eintrag("pause_start", pause_start),
        eintrag("pause_ende", pause_start, pause_minuten),
        eintrag("gehen", ende),
    ]


def test_tagessummen_zieht_pausen_ab():
    wert = tagessummen(schicht(8, 16, 30), TAG)
    assert wert.netto_sekunden == 7 * 3600 + 30 * 60
    assert wert.pausen_sekunden == 30 * 60


def test_verkuerzte_pause_erzeugt_verstoss_nachher():
    vorher = schicht(8, 16, 30)
    nachher = schicht(8, 16, 25)
    ergebnis = arbzg_auswirkung(tag=TAG, vorher=vorher, nachher=nachher)
    assert ergebnis["vorher_schweregrad"] == "ok"
    assert ergebnis["schweregrad"] == "verstoss"
    assert "ArbZG_4_Pausenpflicht" in ergebnis["regeln"]
    assert ergebnis["nachher"]["pausen_fehlbetrag_minuten"] == 5


def test_korrektur_behebt_pausenverstoss():
    vorher = schicht(8, 16, 20)
    nachher = schicht(8, 16, 30)
    ergebnis = arbzg_auswirkung(tag=TAG, vorher=vorher, nachher=nachher)
    assert ergebnis["vorher_schweregrad"] == "verstoss"
    assert ergebnis["schweregrad"] == "ok"


def test_ueber_zehn_stunden_ist_verstoss():
    vorher = schicht(8, 19, 45)  # 11h brutto - 45 Min Pause = 10.25h netto
    nachher = schicht(8, 19, 45)
    ergebnis = arbzg_auswirkung(tag=TAG, vorher=vorher, nachher=nachher)
    assert ergebnis["schweregrad"] == "verstoss"
    assert "ArbZG_3_Hoechstarbeitszeit" in ergebnis["regeln"]


def test_acht_bis_zehn_stunden_ist_hinweis():
    vorher = schicht(8, 17, 30)  # 8.5h netto
    nachher = schicht(8, 17, 30)
    ergebnis = arbzg_auswirkung(tag=TAG, vorher=vorher, nachher=nachher)
    assert ergebnis["schweregrad"] == "hinweis"
    assert "ArbZG_3_Ausgleichspflicht" in ergebnis["regeln"]


def test_ruhezeit_unterschreitung_ist_verstoss():
    vorher = schicht(8, 16, 30)
    # Neuer Arbeitsbeginn 06:00, letzte Schicht endete am Vortag um 22:00
    # -> nur 8 Stunden Ruhezeit statt 11.
    nachher = [eintrag("kommen", 6), eintrag("gehen", 9)]
    vortag_ende = datetime(2026, 1, 4, 22, 0, tzinfo=BERLIN)
    ergebnis = arbzg_auswirkung(
        tag=TAG,
        vorher=vorher,
        nachher=nachher,
        letztes_schichtende_vortag=vortag_ende,
        neuer_arbeitsbeginn=nachher[0].timestamp,
    )
    assert ergebnis["schweregrad"] == "verstoss"
    assert "ArbZG_5_Ruhezeit" in ergebnis["regeln"]
