"""
Unit-Tests Wegezeit (Planer 2.0). Deterministische Fahrzeit-/Puffer-Rechnung
ohne DB und HTTP (wegezeit_service) und ihr Anschluss an die Tafel-Regel
(planungstafel_wegezeit): Luftlinie geteilt durch das Tempo, nie unter dem
Mindestpuffer.
"""
from datetime import date, time, timedelta
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.services import wegezeit_service as wz
from app.services.planungstafel_wegezeit import (
    pruefe_zeitkonflikt_fuer, pruefe_zeitkonflikte,
)
from app.services.wegezeit_service import erforderliche_luecke_minuten, fahrzeit_minuten

BERLIN = (52.52, 13.405)
MUENCHEN = (48.137, 11.575)
NACHBAR = (52.54, 13.43)
TAG = date(2026, 12, 7)


def einsatz(auftrag_id, start, ende, *, status="geplant", datum=TAG, slot="tag"):
    return SimpleNamespace(
        id=uuid4(), mitarbeiter_id=uuid4(), datum=datum, slot=slot,
        start_zeit=start, end_zeit=ende, status=status, auftrag_id=auftrag_id,
        is_storniert=False,
    )


def paar(a1, a2, luecke_min, *, zweiter_datum=TAG, zweiter_start=None):
    """Fruehschicht 07-15 Uhr an a1, danach a2 ab 15 Uhr + Luecke."""
    start = zweiter_start or time(15, luecke_min)
    return [
        einsatz(a1, time(7), time(15), slot="frueh"),
        einsatz(a2, start, time(23), slot="spaet", datum=zweiter_datum),
    ]


def typen(konflikte):
    return [typ for _, typ, _ in konflikte]


def test_fahrzeit_rundet_auf():
    assert fahrzeit_minuten(0) == 0
    assert fahrzeit_minuten(45_000) == 60  # 45 km bei 45 km/h
    assert fahrzeit_minuten(45_001) == 61
    assert fahrzeit_minuten(30_000, geschwindigkeit_kmh=30) == 60
    with pytest.raises(ValueError):
        fahrzeit_minuten(1000, geschwindigkeit_kmh=0)


def test_erforderliche_luecke_ist_mindestens_der_puffer():
    # 3 km Nachbarschaft: 4 Min. Fahrt, aber 30 Min. Ruest- und Umladezeit
    assert erforderliche_luecke_minuten(*BERLIN, *NACHBAR) == wz.STANDARD_MINDESTPUFFER_MIN
    # Berlin - Muenchen (rund 504 km): bei 45 km/h ca. 672 Min.
    assert erforderliche_luecke_minuten(*BERLIN, *MUENCHEN) in range(668, 676)
    # gleicher Punkt, anderer Auftrag: keine Fahrt, nur der Puffer
    assert erforderliche_luecke_minuten(*BERLIN, *BERLIN) == wz.STANDARD_MINDESTPUFFER_MIN
    with pytest.raises(ValueError):
        erforderliche_luecke_minuten(*BERLIN, *MUENCHEN, mindestpuffer_min=-1)


def test_tempo_und_puffer_sind_konfigurierbar():
    assert erforderliche_luecke_minuten(*BERLIN, *MUENCHEN, geschwindigkeit_kmh=90) in range(332, 340)
    assert erforderliche_luecke_minuten(*BERLIN, *NACHBAR, mindestpuffer_min=45) == 45


def test_regel_verlangt_die_fahrzeit_wenn_beide_einen_pin_haben():
    a1, a2 = uuid4(), uuid4()
    weit = {a1: BERLIN, a2: MUENCHEN}

    # 45 Min. reichen fuer den Puffer, nicht aber fuer die Fahrt
    konflikte = pruefe_zeitkonflikte(paar(a1, a2, 45), weit)
    assert typen(konflikte) == ["wegezeit"]
    assert "nur 45 min" in konflikte[0][2] and "Fahrt ca." in konflikte[0][2]
    # nur ein Pin bekannt: keine belastbare Fahrzeit, es gilt der Puffer
    assert pruefe_zeitkonflikte(paar(a1, a2, 45), {a1: BERLIN}) == []
    assert pruefe_zeitkonflikte(paar(a1, a2, 15), {a1: BERLIN})[0][1:] == (
        "wegezeit", "Wegezeit: nur 15 min Lücke zwischen zwei Aufträgen (Puffer 30 min)",
    )


def test_nahe_und_gleiche_standorte_brauchen_nur_den_puffer():
    a1, a2 = uuid4(), uuid4()
    nah = {a1: BERLIN, a2: NACHBAR}
    assert pruefe_zeitkonflikte(paar(a1, a2, 30), nah) == []
    assert typen(pruefe_zeitkonflikte(paar(a1, a2, 29), nah)) == ["wegezeit"]
    assert typen(pruefe_zeitkonflikte(paar(a1, a2, 29), {a1: BERLIN, a2: BERLIN})) == ["wegezeit"]
    # gleicher Auftrag = gleicher Standort
    assert pruefe_zeitkonflikte(paar(a1, a1, 15), nah) == []


def test_fahrt_wird_ueber_mitternacht_gezaehlt():
    """Letzter Einsatz am Tag D, erster am Tag D+1: die Fahrt Berlin ->
    Muenchen (672 Min.) muss in die Nacht passen."""
    a1, a2 = uuid4(), uuid4()
    weit = {a1: BERLIN, a2: MUENCHEN}
    erforderlich = erforderliche_luecke_minuten(*BERLIN, *MUENCHEN)
    folgetag = TAG + timedelta(days=1)

    def folge(minuten):
        start = time(*divmod(minuten, 60))
        return typen(pruefe_zeitkonflikte(
            paar(a1, a2, 0, zweiter_datum=folgetag, zweiter_start=start), weit,
        ))

    # 15:00 + Fahrt = 02:xx Uhr am Folgetag: genau die Fahrzeit liegt dazwischen
    passend = 15 * 60 + erforderlich - 24 * 60
    assert divmod(passend, 60)[0] == 2
    assert folge(passend) == []
    assert folge(passend - 1) == ["wegezeit"]


def test_kandidat_der_batch_zuweisung_bekommt_den_gleichen_hinweis():
    a1, a2 = uuid4(), uuid4()
    weit = {a1: BERLIN, a2: MUENCHEN}
    bestehend, kandidat = paar(a1, a2, 45)

    assert pruefe_zeitkonflikt_fuer(kandidat, [bestehend]) is None
    assert pruefe_zeitkonflikt_fuer(kandidat, [bestehend], weit)[0] == "wegezeit"
