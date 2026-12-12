"""Zeitmodell-Engine: Wochen-/Monats-/Jahres-/Saison-/Gleitzeit-Soll, Feiertage, Ampel."""
from datetime import date, timedelta
from decimal import Decimal

from app.services import zeitmodell_service as z
from app.services.feiertagskalender import feiertage_bundesland

D = Decimal
MO_FR = ["mo", "di", "mi", "do", "fr"]


def test_kurzer_freitag():
    konfig = {
        "soll_wochenstunden": "40",
        "arbeitstage": MO_FR,
        "tagesstunden": {"fr": "4"},
    }
    # 2026-06-15 ist Montag -> 9.00 h, Freitag -> 4.00 h, Samstag -> 0
    assert z.tages_soll("woche", konfig, date(2026, 6, 15)) == D("9.00")
    assert z.tages_soll("woche", konfig, date(2026, 6, 19)) == D("4.00")
    assert z.tages_soll("woche", konfig, date(2026, 6, 20)) == D("0.00")
    assert z.soll_zeitraum_fuer_modell("woche", konfig,
                                       date(2026, 6, 15), date(2026, 6, 21)) == D("40.00")


def test_vier_tage_woche():
    konfig = {"soll_wochenstunden": "38", "arbeitstage": ["mo", "di", "mi", "do"]}
    assert z.tages_soll("woche", konfig, date(2026, 6, 15)) == D("9.50")
    assert z.tages_soll("woche", konfig, date(2026, 6, 19)) == D("0.00")


def test_teilzeit_rundung():
    konfig = {"soll_wochenstunden": "20", "arbeitstage": ["mo", "mi", "fr"]}
    assert z.tages_soll("woche", konfig, date(2026, 6, 15)) == D("6.67")


def test_wochenmodell_feiertag_null():
    konfig = {"soll_wochenstunden": "40", "arbeitstage": MO_FR, "bundesland": "NI"}
    assert z.tages_soll("woche", konfig, date(2026, 4, 3)) == D("0.00")  # Karfreitag
    assert z.tages_soll("woche", konfig, date(2026, 4, 2)) == D("8.00")


def test_monatsmodell_dezember_sondertage():
    basis = {"soll_monatsstunden": "160", "bundesland": "NI"}
    mit = {**basis, "dezember_sondertage": True}
    assert z.tages_soll("monat", mit, date(2026, 12, 24)) == D("0.00")
    assert z.tages_soll("monat", mit, date(2026, 12, 31)) == D("0.00")
    assert z.tages_soll("monat", basis, date(2026, 12, 24)) > D("0.00")
    assert z._monat_arbeitstage(2026, 12, mit) == z._monat_arbeitstage(2026, 12, basis) - 2


def test_jahresmodell_konstant_und_summe():
    konfig = {"soll_jahresstunden": "1904", "arbeitstage": MO_FR, "bundesland": "NI"}
    feiertage = feiertage_bundesland(2026, "NI")
    netto = sum(
        1
        for i in range(365)
        if (d := date(2026, 1, 1) + timedelta(days=i)).weekday() < 5
        and d not in feiertage
    )
    erwartet = (D("1904") / netto).quantize(D("0.01"), rounding="ROUND_HALF_UP")
    assert z.tages_soll("jahr", konfig, date(2026, 1, 5)) == erwartet
    assert z.tages_soll("jahr", konfig, date(2026, 8, 10)) == erwartet
    # Feiertag entfaelt
    assert z.tages_soll("jahr", konfig, date(2026, 4, 3)) == D("0.00")


def test_saison_brtv_wechselsoll():
    konfig = {
        "sommer_wochenstunden": "41",
        "winter_wochenstunden": "38",
        "sommer_von": "04-01",
        "sommer_bis": "10-31",
        "arbeitstage": MO_FR,
        "bundesland": "NI",
    }
    assert z.saison_wochen_soll(konfig, date(2026, 6, 15)) == D("41")
    assert z.saison_wochen_soll(konfig, date(2026, 1, 15)) == D("38")
    # Grenztag-Effekte
    assert z.saison_wochen_soll(konfig, date(2026, 4, 1)) == D("41")
    assert z.saison_wochen_soll(konfig, date(2026, 10, 31)) == D("41")
    assert z.saison_wochen_soll(konfig, date(2026, 11, 1)) == D("38")
    assert z.tages_soll("saison", konfig, date(2026, 6, 15)) == D("8.20")
    assert z.tages_soll("saison", konfig, date(2026, 1, 15)) == D("7.60")
    assert z.tages_soll("saison", konfig, date(2026, 5, 1)) == D("0.00")  # 1. Mai


def test_ampelkonto_schwellen():
    assert z.ampel_status(D("30"), None) == "gruen"
    assert z.ampel_status(D("45"), None) == "gelb"
    assert z.ampel_status(D("120"), None) == "rot"
    assert z.ampel_status(D("-120"), None) == "rot"  # Betrag, Minus = ebenso
    custom = {"gruen": "20", "gelb": "50"}
    assert z.ampel_status(D("30"), custom) == "gelb"


def test_gleitzeit_tages_soll():
    konfig = {
        "soll_wochenstunden": "40",
        "arbeitstage": MO_FR,
        "rahmenzeit_von": "06:00",
        "rahmenzeit_bis": "19:00",
        "kernzeit_von": "09:30",
        "kernzeit_bis": "14:30",
        "kernzeit_tage": ["mo", "di", "mi", "do"],
    }
    assert z.tages_soll("gleitzeit", konfig, date(2026, 6, 15)) == D("8.00")
    assert z.tages_soll("gleitzeit", konfig, date(2026, 6, 20)) == D("0.00")
    assert z.pruefe_konfiguration("gleitzeit", konfig) == []


def test_pruefe_konfiguration_fehler():
    assert z.pruefe_konfiguration("woche", {"soll_wochenstunden": "40"}) != []
    assert z.pruefe_konfiguration(
        "woche", {"soll_wochenstunden": "40", "arbeitstage": MO_FR, "tagesstunden": {"so": "8"}}
    ) != []  # Override auf Nicht-Arbeitstag
    assert z.pruefe_konfiguration("woche", {"soll_wochenstunden": "80", "arbeitstage": MO_FR}) != []
    assert z.pruefe_konfiguration("unbekannt", {}) != []
    saison = {
        "sommer_wochenstunden": "41", "winter_wochenstunden": "38",
        "sommer_von": "04-01", "sommer_bis": "10-31", "arbeitstage": MO_FR,
    }
    assert z.pruefe_konfiguration("saison", saison) == []


def test_arbeitstage_normalisieren():
    assert z.arbeitstage_normalisieren(["fr", "mo", "mo", "di"]) == ["mo", "di", "fr"]


def test_monat_fallback_tages_soll_konsistent():
    # Monats-Soll verteilt sich auf netto-Arbeitstage (Feiertage/Sonntage = 0)
    konfig = {"soll_monatsstunden": "160", "bundesland": "NI"}
    Juni = z._monat_arbeitstage(2026, 6, konfig)
    assert z.tages_soll("monat", konfig, date(2026, 6, 4)) == (
        D("160") / Juni
    ).quantize(D("0.01"), rounding="ROUND_HALF_UP")
    assert z.tages_soll("monat", konfig, date(2026, 6, 7)) == D("0.00")  # Sonntag
    # 2026-06-03 ist ein Mittwoch: normaler Arbeitstag
    assert z.tages_soll("monat", konfig, date(2026, 6, 3)) == (
        D("160") / Juni
    ).quantize(D("0.01"), rounding="ROUND_HALF_UP")
