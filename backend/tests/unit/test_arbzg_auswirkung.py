"""ArbZG-Auswirkung einer Nachkorrektur (§3/§4/§5)."""
from datetime import date, datetime, timedelta
from types import SimpleNamespace
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest

from app.services import korrektur_service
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


@pytest.mark.asyncio
async def test_vorschau_pause_ende_in_ruhezeit(monkeypatch):
    """Korrektur auf 'pause_ende' innerhalb der Ruhezeit: Vorschau = Gate (#38)."""
    entry = SimpleNamespace(
        id=uuid4(), user_id=uuid4(), typ="gehen",
        timestamp=datetime(2026, 1, 5, 6, 0, tzinfo=BERLIN),
    )
    antrag = SimpleNamespace(feld="typ", neu_wert={"wert": "pause_ende"}, tenant_id=uuid4())

    async def keine_eintraege(*args, **kwargs):
        return []

    async def vortag_ende(*args, **kwargs):
        return datetime(2026, 1, 4, 22, 0, tzinfo=BERLIN)

    monkeypatch.setattr(korrektur_service, "_eintraege_des_tages", keine_eintraege)
    monkeypatch.setattr(korrektur_service, "_letztes_schichtende_vortag", vortag_ende)

    wirkung = await korrektur_service.arbzg_fuer_antrag(None, antrag=antrag, entry=entry)

    assert wirkung.schweregrad == "verstoss"
    assert "ArbZG_5_Ruhezeit" in wirkung.regeln


@pytest.mark.asyncio
async def test_vortag_schichtende_liest_nur_schichtgrenzen(monkeypatch):
    """Wie das Gate: Pausen-Stempel vor Tagesbeginn verdraengen das Gehen nicht
    aus dem Abfragefenster, eine offen uebernachtete Schicht hat kein Ende."""
    gehen = datetime(2026, 1, 4, 22, 0, tzinfo=BERLIN)
    # neueste zuerst, wie list_for_user
    eintraege = [
        SimpleNamespace(typ="pause_start", timestamp=gehen + timedelta(minutes=i))
        for i in range(101, 0, -1)
    ] + [SimpleNamespace(typ="gehen", timestamp=gehen)]

    async def list_for_user(*, bis_datum=None, typen=None, limit=50, **kwargs):
        return [
            e
            for e in eintraege
            if (bis_datum is None or e.timestamp <= bis_datum)
            and (typen is None or e.typ in typen)
        ][:limit]

    monkeypatch.setattr(
        korrektur_service,
        "ZeiteintragRepo",
        lambda db: SimpleNamespace(list_for_user=list_for_user),
    )

    args = {"tenant_id": uuid4(), "user_id": uuid4(), "tag": TAG}
    assert await korrektur_service._letztes_schichtende_vortag(None, **args) == gehen

    # Schichtbeginn noch am Vortag: offen uebernachtet, hat kein Ende
    eintraege.insert(
        0, SimpleNamespace(typ="kommen", timestamp=gehen + timedelta(minutes=30))
    )
    assert await korrektur_service._letztes_schichtende_vortag(None, **args) is None
