"""Unit-Tests Arbeitsunfall-Regeln (MS 15): serverseitige Meldepflicht
nach SGB VII §193 Abs. 1 (Tod immer, Ausfall > 3 Kalendertage), Frist-
Berechnung nach Abs. 5 (Kenntnisnahme + 3 Kalendertage) und alle
Frist-Status-Zweige."""
from datetime import date
from types import SimpleNamespace

from app.services.arbeitsunfall_regeln import (
    AUSFALLSCHWELLE,
    MELDEFRIST_TAGE,
    frist_status,
    ist_meldepflichtig,
    meldefrist_berechnen,
)


def unfall(**kw):
    basis = {
        "toedlich": False,
        "arbeitsunfaehig_tage": None,
        "status": "erfasst",
        "meldefrist_bis": date(2026, 3, 5),
    }
    basis.update(kw)
    return SimpleNamespace(**basis)


def test_schwellenwerte_gesetz():
    assert AUSFALLSCHWELLE == 3
    assert MELDEFRIST_TAGE == 3


def test_meldepflicht_grenzfaelle():
    # 3 Tage Ausfall = gerade NICHT meldepflichtig (§193 Abs. 1: "mehr als")
    assert ist_meldepflichtig(unfall(arbeitsunfaehig_tage=3)) is False
    # 4 Tage = meldepflichtig
    assert ist_meldepflichtig(unfall(arbeitsunfaehig_tage=4)) is True
    # Ausfalldauer unbekannt = (noch) nicht meldepflichtig
    assert ist_meldepflichtig(unfall(arbeitsunfaehig_tage=None)) is False
    # Todesfall immer meldepflichtig, unabhaengig von Ausfalltagen
    assert ist_meldepflichtig(unfall(toedlich=True)) is True
    assert ist_meldepflichtig(unfall(toedlich=True, arbeitsunfaehig_tage=1)) is True
    # 0 Tage (Erste-Hilfe-Fall ohne Ausfall) = nicht meldepflichtig
    assert ist_meldepflichtig(unfall(arbeitsunfaehig_tage=0)) is False


def test_meldefrist_kenntnisnahme_plus_3():
    assert meldefrist_berechnen(date(2026, 3, 2)) == date(2026, 3, 5)
    # Monats-/Jahresuebergang: 30.12. + 3 = 02.01. (Kalendertage, WE-Zaehlt)
    assert meldefrist_berechnen(date(2026, 12, 30)) == date(2027, 1, 2)


def test_frist_status_alle_zweige():
    heute = date(2026, 3, 5)
    # Nicht-meldepflichtig: keine Frist-Optik
    assert frist_status(unfall(arbeitsunfaehig_tage=1), heute) == "nicht_meldepflichtig"
    # Offen: heute vor Frist-Ende
    assert frist_status(unfall(arbeitsunfaehig_tage=5), date(2026, 3, 3)) == "offen"
    # Heute: Frist laeuft heute ab
    assert frist_status(unfall(arbeitsunfaehig_tage=5), heute) == "heute"
    # Verspaetet: Frist-Ende verstrichen
    assert frist_status(unfall(arbeitsunfaehig_tage=5), date(2026, 3, 6)) == "verspaetet"
    # Gemeldet: hat Vorrang, auch wenn Frist verstrichen war
    verspaetet = unfall(arbeitsunfaehig_tage=5)
    assert frist_status(verspaetet, date(2026, 4, 1)) == "verspaetet"
    verspaetet.status = "gemeldet"
    assert frist_status(verspaetet, date(2026, 4, 1)) == "gemeldet"
    # Abschluss/Storno erben den 'gemeldet'-Status in der Optik
    assert frist_status(unfall(status="storniert", arbeitsunfaehig_tage=5), heute) == "gemeldet"
