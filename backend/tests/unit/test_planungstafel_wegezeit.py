"""
Unit-Tests fuer die Wegezeit-/Ueberlappungsregel (Planer 2.0). Reine
Funktion, nur SimpleNamespace-Stubs: Luecke unter 30 min -> wegezeit weich,
Luecke < 0 -> doppelbelegung hart, gleicher Auftrag/Slot -> keine Regel.
"""
from datetime import date, time
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.services.planungstafel_wegezeit import (
    pruefe_zeitkonflikt_fuer, pruefe_zeitkonflikte, ruhezeit_verletzt,
)

TAG = date(2026, 12, 8)
VORTAG = date(2026, 12, 7)


def einsatz(auftrag_id, *, datum=TAG, slot="tag", start=None, end=None,
            status="geplant", is_storniert=False):
    return SimpleNamespace(
        id=uuid4(), auftrag_id=auftrag_id, datum=datum, slot=slot,
        start_zeit=start, end_zeit=end, status=status,
        is_storniert=is_storniert,
    )


def typen(konflikte):
    return {typ for _, typ, _ in konflikte}


def test_luecke_null_ist_wegezeit_weich():
    a = einsatz(uuid4(), slot="frueh", start=time(6, 0), end=time(14, 0))
    b = einsatz(uuid4(), slot="spaet", start=time(14, 0), end=time(22, 0))
    konflikte = pruefe_zeitkonflikte([a, b])
    assert typen(konflikte) == {"wegezeit"}
    einsatz_fuer, typ, _ = konflikte[0]
    assert einsatz_fuer is b
    assert typ == "wegezeit"


def test_luecke_29_ist_wegezeit():
    a = einsatz(uuid4(), slot="frueh", start=time(6, 0), end=time(14, 0))
    b = einsatz(uuid4(), slot="spaet", start=time(14, 29))
    assert typen(pruefe_zeitkonflikte([a, b])) == {"wegezeit"}


def test_luecke_30_ist_kein_konflikt():
    a = einsatz(uuid4(), slot="frueh", start=time(6, 0), end=time(14, 0))
    b = einsatz(uuid4(), slot="spaet", start=time(14, 30))
    assert pruefe_zeitkonflikte([a, b]) == []


def test_gleicher_auftrag_kein_konflikt():
    auftrag = uuid4()
    a = einsatz(auftrag, slot="frueh", start=time(6, 0), end=time(14, 0))
    b = einsatz(auftrag, slot="spaet", start=time(14, 15))
    assert pruefe_zeitkonflikte([a, b]) == []


def test_gleicher_slot_bleibt_doppelbelegungs_regel():
    # gleicher Slot ohne Zeiten: identisches Standardfenster -> Ueberlappung,
    # das ist Doppelbelegung der slot-basierten Regel, nicht Wegezeit
    a = einsatz(uuid4(), slot="tag")
    b = einsatz(uuid4(), slot="tag")
    assert pruefe_zeitkonflikte([a, b]) == []


def test_ueber_mitternacht_nacht_dann_frueh():
    # nacht am Vortag endet 06:00 am Folgetag, frueh startet 06:00 -> Luecke 0
    nacht = einsatz(uuid4(), datum=VORTAG, slot="nacht")
    frueh = einsatz(uuid4(), datum=TAG, slot="frueh")
    konflikte = pruefe_zeitkonflikte([nacht, frueh])
    assert typen(konflikte) == {"wegezeit"}
    assert konflikte[0][0] is frueh


def test_ueberlappung_verschiedener_slots_ist_harte_doppelbelegung():
    a = einsatz(uuid4(), slot="frueh", start=time(6, 0), end=time(14, 0))
    b = einsatz(uuid4(), slot="tag", start=time(8, 0), end=time(17, 0))
    konflikte = pruefe_zeitkonflikte([a, b])
    assert typen(konflikte) == {"doppelbelegung"}
    assert konflikte[0][0] is b


def test_gleicher_auftrag_frueh_plus_tag_kein_konflikt():
    auftrag = uuid4()
    a = einsatz(auftrag, slot="frueh")
    b = einsatz(auftrag, slot="tag")
    assert pruefe_zeitkonflikte([a, b]) == []


def test_nacht_und_tag_am_selben_tag_kein_konflikt():
    # tag endet 17:00, nacht startet 22:00 -> Luecke 300
    a = einsatz(uuid4(), slot="tag")
    b = einsatz(uuid4(), slot="nacht")
    assert pruefe_zeitkonflikte([a, b]) == []


def test_nacht_vortag_und_tag_heute_luecke_120_kein_konflikt():
    # nacht endet 06:00, tag startet 08:00 -> Luecke 120
    nacht = einsatz(uuid4(), datum=VORTAG, slot="nacht")
    tag = einsatz(uuid4(), datum=TAG, slot="tag")
    assert pruefe_zeitkonflikte([nacht, tag]) == []


def test_abgesagte_und_stornierte_zaehlen_nicht():
    a = einsatz(uuid4(), slot="frueh", start=time(6, 0), end=time(14, 0),
                status="abgesagt")
    b = einsatz(uuid4(), slot="spaet", start=time(14, 10))
    assert pruefe_zeitkonflikte([a, b]) == []
    c = einsatz(uuid4(), slot="frueh", start=time(6, 0), end=time(14, 0),
                is_storniert=True)
    assert pruefe_zeitkonflikte([c, b]) == []


def test_ohne_auftrag_keine_wegezeit():
    a = einsatz(None, slot="frueh", start=time(6, 0), end=time(14, 0))
    b = einsatz(None, slot="spaet", start=time(14, 10))
    assert pruefe_zeitkonflikte([a, b]) == []


def test_zeitkonflikt_fuer_kandidat_als_frueherer():
    # Kandidat endet 14:00, bestehender spaeterer startet 14:15 -> wegezeit
    kandidat = einsatz(uuid4(), slot="frueh", start=time(6, 0), end=time(14, 0))
    bestehend = einsatz(uuid4(), slot="spaet", start=time(14, 15))
    paar = pruefe_zeitkonflikt_fuer(kandidat, [bestehend])
    assert paar is not None and paar[0] == "wegezeit"


def test_zeitkonflikt_fuer_kandidat_als_spaeterer():
    kandidat = einsatz(uuid4(), slot="spaet", start=time(14, 15))
    bestehend = einsatz(uuid4(), slot="frueh", start=time(6, 0), end=time(14, 0))
    paar = pruefe_zeitkonflikt_fuer(kandidat, [bestehend])
    assert paar is not None and paar[0] == "wegezeit"


@pytest.mark.parametrize("slot_vortag, start, ende, slot, verletzt", [
    # echte Zeiten zaehlen vom Vortag, der neue Slot-Start vom Zieltag
    ("frueh", time(6, 0), time(14, 0), "tag", False),     # 18 h
    ("spaet", time(14, 0), time(22, 0), "tag", True),     # 10 h
    ("spaet", time(14, 0), time(22, 0), "spaet", False),  # 16 h
    ("nacht", time(22, 0), time(6, 0), "frueh", True),    # 0 h
    ("nacht", time(22, 0), time(6, 0), "tag", True),      # 2 h
    ("nacht", time(22, 0), time(6, 0), "nacht", False),   # 16 h
    ("tag", time(22, 0), time(22, 0), "nacht", False),    # 0 h lang, kein 24-h-Einsatz
    # ohne echte Zeiten gelten die Slot-Standardzeiten — dieselbe Rechnung
    ("nacht", None, None, "frueh", True),
    ("nacht", None, None, "tag", True),
    ("spaet", None, None, "tag", True),
    ("spaet", None, None, "frueh", True),
    ("frueh", None, None, "tag", False),
    ("tag", None, None, "frueh", False),
])
def test_ruhezeit_11_stunden_ab_vortagsende(slot_vortag, start, ende, slot, verletzt):
    vortag = einsatz(uuid4(), datum=VORTAG, slot=slot_vortag, start=start, end=ende)
    assert ruhezeit_verletzt(TAG, slot, [vortag]) is verletzt


def test_ruhezeit_ignoriert_abgesagte_stornierte_und_fremde_tage():
    assert not ruhezeit_verletzt(TAG, "frueh", [
        einsatz(uuid4(), datum=VORTAG, slot="nacht", status="abgesagt"),
        einsatz(uuid4(), datum=VORTAG, slot="nacht", is_storniert=True),
        einsatz(uuid4(), datum=TAG, slot="nacht"),
    ])
