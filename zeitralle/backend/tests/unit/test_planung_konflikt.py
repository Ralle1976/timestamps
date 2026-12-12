"""Conflict guard of the planning board (MS 9)."""
from datetime import date, datetime, timedelta, timezone
from uuid import uuid4

import pytest

from app.services.planung_konflikt import (
    ABWESENHEIT, BEDIENER_FEHLT, BLOCKIERT, DOPPELT_GEBUCHT, FREIER_TAG, SPERRZEIT, WARNUNG,
    Belegung, Nachweis, RessourcePruefung, Sperrung, blockiert, konflikt_meldung,
    lokale_tage, pruefe_eintrag,
)

# Monday 02.03.2026 07:00-11:00 local (CET, UTC+1)
START = datetime(2026, 3, 2, 7, 0, tzinfo=timezone(timedelta(hours=1)))
ENDE = START + timedelta(hours=4)
SCHEIN = uuid4()
WOCHENTAGS = ("mo", "di", "mi", "do", "fr")


def pruefung(typ="mitarbeiter", **werte):
    basis = {"ressource_id": uuid4(), "name": "Max Mustermann", "typ": typ}
    basis.update(werte)
    return RessourcePruefung(**basis)


def typen(konflikte):
    return [k.typ for k in konflikte]


def test_ohne_hindernis_kein_konflikt():
    assert pruefe_eintrag(START, ENDE, [pruefung()]) == []


def test_doppelbuchung_blockiert():
    andere = Belegung(uuid4(), "Baustelle Nord", START + timedelta(hours=1), START + timedelta(hours=5))
    konflikte = pruefe_eintrag(START, ENDE, [pruefung(belegungen=(andere,))])
    assert typen(konflikte) == [DOPPELT_GEBUCHT]
    assert konflikte[0].grad == BLOCKIERT
    assert konflikte[0].eintrag_id == andere.eintrag_id
    assert "02.03.2026 08:00 bis 02.03.2026 12:00 Uhr" in konflikte[0].meldung


def test_angrenzend_ist_keine_ueberlappung():
    vorher = Belegung(uuid4(), "Frühschicht", START - timedelta(hours=2), START)
    assert pruefe_eintrag(START, ENDE, [pruefung(belegungen=(vorher,))]) == []


def test_zeitangaben_werden_lokal_angezeigt():
    # 06:00 UTC is 07:00 local on the same day
    andere = Belegung(uuid4(), "B", START, ENDE)
    konflikt = pruefe_eintrag(
        datetime(2026, 3, 2, 6, 0, tzinfo=timezone.utc),
        datetime(2026, 3, 2, 10, 0, tzinfo=timezone.utc),
        [pruefung(belegungen=(andere,))],
    )[0]
    assert "02.03.2026 07:00 bis 02.03.2026 11:00 Uhr" in konflikt.meldung
    assert konflikt.datum == date(2026, 3, 2)


@pytest.mark.parametrize("typ,label", [
    ("wartung", "Wartung"), ("tuev_uvv", "TÜV/UVV-Prüfung"), ("sonstiges", "Sperrzeit"),
])
def test_sperrzeit_blockiert(typ, label):
    sperrung = Sperrung(typ, date(2026, 3, 1), date(2026, 3, 3), "Service")
    konflikte = pruefe_eintrag(START, ENDE, [pruefung(sperrungen=(sperrung,))])
    assert typen(konflikte) == [SPERRZEIT]
    assert konflikte[0].grad == BLOCKIERT
    assert konflikte[0].meldung == f"Max Mustermann: {label} vom 01.03.2026 bis 03.03.2026 (Service)"


def test_sperrzeit_daneben_ist_ok():
    sperrung = Sperrung("wartung", date(2026, 3, 3), date(2026, 3, 4))
    assert pruefe_eintrag(START, ENDE, [pruefung(sperrungen=(sperrung,))]) == []


def test_abwesenheit_ohne_art_und_grund():
    konflikte = pruefe_eintrag(START, ENDE, [pruefung(abwesenheiten=((date(2026, 3, 2), date(2026, 3, 4)),))])
    assert typen(konflikte) == [ABWESENHEIT]
    assert konflikte[0].grad == BLOCKIERT
    meldung = konflikte[0].meldung.lower()
    assert "abwesend" in meldung
    # the guard only ever learns dates: neither kind nor reason of the absence
    for geheim in ("krank", "urlaub", "grund", "gleitzeit", "unbezahlt", "sonderurlaub"):
        assert geheim not in meldung


def test_abwesenheit_nur_bei_mitarbeitern():
    maschine = pruefung("maschine", abwesenheiten=((date(2026, 3, 2), date(2026, 3, 4)),))
    assert pruefe_eintrag(START, ENDE, [maschine]) == []


def test_bedienpflicht_ohne_bediener():
    maschine = pruefung("maschine", name="Kran 1", benoetigte_qualifikation=(SCHEIN, "KRF-B"))
    konflikte = pruefe_eintrag(START, ENDE, [maschine, pruefung()])
    assert typen(konflikte) == [BEDIENER_FEHLT]
    assert konflikte[0].grad == BLOCKIERT
    assert "Kran 1" in konflikte[0].meldung and "KRF-B" in konflikte[0].meldung


def test_bedienpflicht_mit_schein_erfuellt():
    maschine = pruefung("maschine", benoetigte_qualifikation=(SCHEIN, "KRF-B"))
    bediener = pruefung(qualifikationen=(Nachweis(SCHEIN, "KRF-B", date(2028, 12, 31)),))
    assert pruefe_eintrag(START, ENDE, [maschine, bediener]) == []


def test_externe_als_bediener():
    maschine = pruefung("maschine", benoetigte_qualifikation=(SCHEIN, "KRF-B"))
    externe = pruefung("extern", qualifikationen=(Nachweis(SCHEIN, "KRF-B", None),))
    assert pruefe_eintrag(START, ENDE, [maschine, externe]) == []


def test_abgelaufener_schein_zaehlt_nicht():
    maschine = pruefung("maschine", benoetigte_qualifikation=(SCHEIN, "KRF-B"))
    bediener = pruefung(qualifikationen=(Nachweis(SCHEIN, "KRF-B", date(2026, 3, 1)),))
    assert typen(pruefe_eintrag(START, ENDE, [maschine, bediener])) == [BEDIENER_FEHLT]


def test_schein_bis_beginn_gueltig():
    maschine = pruefung("maschine", benoetigte_qualifikation=(SCHEIN, "KRF-B"))
    bediener = pruefung(qualifikationen=(Nachweis(SCHEIN, "KRF-B", date(2026, 3, 2)),))
    assert pruefe_eintrag(START, ENDE, [maschine, bediener]) == []


def test_falscher_schein_zaehlt_nicht():
    maschine = pruefung("maschine", benoetigte_qualifikation=(SCHEIN, "KRF-B"))
    bediener = pruefung(qualifikationen=(Nachweis(uuid4(), "HDR-F", None),))
    assert typen(pruefe_eintrag(START, ENDE, [maschine, bediener])) == [BEDIENER_FEHLT]


def test_maschine_ohne_bedienpflicht():
    assert pruefe_eintrag(START, ENDE, [pruefung("maschine", name="Bagger")]) == []


def test_wochenende_warnt_nur():
    sonnabend = datetime(2026, 3, 7, 7, 0, tzinfo=START.tzinfo)
    konflikte = pruefe_eintrag(sonnabend, sonnabend + timedelta(hours=4), [pruefung(arbeitstage=WOCHENTAGS)])
    assert typen(konflikte) == [FREIER_TAG]
    assert konflikte[0].grad == WARNUNG
    assert konflikte[0].meldung == "Max Mustermann: kein Arbeitstag am 07.03.2026 (Samstag)"


def test_feiertag_warnt_nur():
    konflikte = pruefe_eintrag(START, ENDE, [pruefung(arbeitstage=WOCHENTAGS)], freie_tage={date(2026, 3, 2): "Fastnacht"})
    assert typen(konflikte) == [FREIER_TAG]
    assert konflikte[0].meldung == "Max Mustermann: Feiertag am 02.03.2026 (Fastnacht)"


def test_ohne_arbeitstage_kein_freier_tag():
    assert pruefe_eintrag(START, ENDE, [pruefung(arbeitstage=None)]) == []


def test_blockierende_vor_warnungen():
    andere = Belegung(uuid4(), "B", START, ENDE)
    konflikte = pruefe_eintrag(START, ENDE, [pruefung(belegungen=(andere,), arbeitstage=())])
    assert [k.grad for k in konflikte] == [BLOCKIERT, WARNUNG]


def test_blockiert_und_meldung():
    warnung = pruefe_eintrag(START, ENDE, [pruefung(arbeitstage=())])
    assert not blockiert(warnung)
    assert konflikt_meldung(warnung) == "0 blockierende Konflikte, 1 Warnungen"
    blocker = pruefe_eintrag(
        START, ENDE,
        [pruefung(belegungen=(Belegung(uuid4(), "B", START, ENDE),), arbeitstage=())],
    )
    assert blockiert(blocker)
    assert konflikt_meldung(blocker) == "1 blockierende Konflikte, 1 Warnungen"


def test_lokale_tage():
    assert lokale_tage(START, ENDE) == [date(2026, 3, 2)]
    assert lokale_tage(START, START + timedelta(days=1)) == [date(2026, 3, 2), date(2026, 3, 3)]
    # an end exactly at local midnight belongs to the previous day
    mitternacht = datetime(2026, 3, 3, 0, 0, tzinfo=START.tzinfo)
    assert lokale_tage(START, mitternacht) == [date(2026, 3, 2)]
    # 23:30 UTC is already the next local day
    assert lokale_tage(
        datetime(2026, 3, 2, 23, 30, tzinfo=timezone.utc),
        datetime(2026, 3, 2, 23, 45, tzinfo=timezone.utc),
    ) == [date(2026, 3, 3)]
