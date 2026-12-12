"""Capacity and traffic light of the planning board (MS 9)."""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pytest

from app.services.planung_kapazitaet import (
    GELB, GRAU, GRUEN, ROT, UNVOLLSTAENDIG, VOLLSTAENDIG,
    KapazitaetsRessource, ampel, rechne_kapazitaet, verteilte_stunden,
)

# Monday to Sunday
WOCHE = (date(2026, 3, 2), date(2026, 3, 8))
ERSTE_HAELFTE = ("mo", "di", "mi", "do", "fr")
ACHT = Decimal("8.00")


def mitarbeiter(gesperrt=(), tages_soll=ACHT):
    return KapazitaetsRessource("mitarbeiter", tages_soll, ERSTE_HAELFTE, frozenset(gesperrt))


@pytest.mark.parametrize("auslastung,geplant,erwartet", [
    (Decimal("84.9"), Decimal(1), GRUEN),
    (Decimal("85.0"), Decimal(1), GELB),
    (Decimal("100.0"), Decimal(1), GELB),
    (Decimal("100.1"), Decimal(1), ROT),
    (None, Decimal(0), GRAU),
    (None, Decimal(1), ROT),
])
def test_ampel_grenzen(auslastung, geplant, erwartet):
    assert ampel(auslastung, geplant) == erwartet


def test_woche_mit_abwesenheit_und_feiertag():
    # Thursday is blocked for employee 1, Friday is a holiday for everyone
    feiertag = date(2026, 3, 6)
    ressourcen = [mitarbeiter(gesperrt={date(2026, 3, 5)}), mitarbeiter()]
    ergebnis = rechne_kapazitaet(
        WOCHE[0], WOCHE[1], ressourcen,
        geplant={date(2026, 3, 2): Decimal("12.5"), date(2026, 3, 3): Decimal("14")},
        feiertage={feiertag: "Fastnacht"},
    )
    tage = {t.datum: t for t in ergebnis.tage}

    assert tage[date(2026, 3, 2)].brutto_stunden == Decimal("16.00")
    # 12.5 / 16 = 78.125 -> 78.1
    assert tage[date(2026, 3, 2)].auslastung_prozent == Decimal("78.1")
    assert tage[date(2026, 3, 2)].ampel == GRUEN
    assert tage[date(2026, 3, 3)].auslastung_prozent == Decimal("87.5")
    assert tage[date(2026, 3, 3)].ampel == GELB

    donnerstag = tage[date(2026, 3, 5)]
    assert (donnerstag.brutto_stunden, donnerstag.abwesenheit_stunden, donnerstag.netto_stunden) == (
        Decimal("16.00"), Decimal("8.00"), Decimal("8.00"),
    )

    freitag = tage[feiertag]
    assert (freitag.brutto_stunden, freitag.netto_stunden, freitag.ampel) == (Decimal("0.00"), Decimal("0.00"), GRAU)
    assert freitag.ist_feiertag and freitag.feiertag == "Fastnacht" and not freitag.ist_arbeitstag

    samstag = tage[date(2026, 3, 7)]
    assert samstag.brutto_stunden == Decimal("0.00") and not samstag.ist_arbeitstag

    assert ergebnis.summe.netto_stunden == Decimal("56.00")
    assert ergebnis.summe.geplant_stunden == Decimal("26.50")
    assert ergebnis.summe.auslastung_prozent == Decimal("47.3")
    assert ergebnis.summe.ampel == GRUEN
    assert ergebnis.datenbasis == VOLLSTAENDIG and ergebnis.hinweise == ()


def test_ueberlast_ohne_netto_ist_rot():
    sonntag = date(2026, 3, 8)
    ergebnis = rechne_kapazitaet(
        sonntag, sonntag, [mitarbeiter()], geplant={sonntag: Decimal("4")}, feiertage={},
    )
    assert ergebnis.tage[0].auslastung_prozent is None
    assert ergebnis.tage[0].ampel == ROT


def test_ohne_datenbasis_unvollstaendig():
    ergebnis = rechne_kapazitaet(
        WOCHE[0], WOCHE[1],
        [mitarbeiter(), KapazitaetsRessource("maschine", None, ERSTE_HAELFTE, frozenset())],
        geplant={}, feiertage={},
    )
    assert ergebnis.datenbasis == UNVOLLSTAENDIG
    assert ergebnis.hinweise == (
        "1 Ressource(n) ohne Tages-Soll-Stunden – für sie wird keine Kapazität gerechnet",
    )


def test_ohne_ressourcen_grau_mit_hinweis():
    ergebnis = rechne_kapazitaet(WOCHE[0], WOCHE[1], [], geplant={}, feiertage={})
    assert ergebnis.datenbasis == UNVOLLSTAENDIG
    assert ergebnis.hinweise == ("Keine Ressourcen im gewählten Bereich",)
    assert ergebnis.summe.ampel == GRAU


def test_what_if_skaliert_nur_die_kapazitaet():
    basis = rechne_kapazitaet(
        WOCHE[0], WOCHE[1], [mitarbeiter(), mitarbeiter()],
        geplant={date(2026, 3, 2): Decimal("40")}, feiertage={},
    )
    was_wenn = rechne_kapazitaet(
        WOCHE[0], WOCHE[1], [mitarbeiter(), mitarbeiter()],
        geplant={date(2026, 3, 2): Decimal("40")}, feiertage={},
        faktoren={"mitarbeiter": Decimal("1.5")}, hinweise=("What-if: 3 statt 2 Mitarbeiter",),
    )
    assert was_wenn.summe.brutto_stunden == basis.summe.brutto_stunden * Decimal("1.5")
    assert was_wenn.summe.geplant_stunden == basis.summe.geplant_stunden
    assert basis.summe.auslastung_prozent == Decimal("50.0")
    assert was_wenn.summe.auslastung_prozent == Decimal("33.3")
    assert was_wenn.hinweise == ("What-if: 3 statt 2 Mitarbeiter",)


def test_umgekehrtes_fenster_lehnt_ab():
    with pytest.raises(ValueError):
        rechne_kapazitaet(WOCHE[1], WOCHE[0], [mitarbeiter()], geplant={}, feiertage={})


def test_mehrtaegiger_termin_wird_aufgeteilt():
    start = datetime(2026, 3, 2, 22, 0, tzinfo=timezone(timedelta(hours=1)))
    assert verteilte_stunden(start, start + timedelta(hours=4)) == (
        (date(2026, 3, 2), Decimal("2.00")), (date(2026, 3, 3), Decimal("2.00")),
    )
    stunden = dict(verteilte_stunden(start, start + timedelta(hours=5)))
    assert stunden == {date(2026, 3, 2): Decimal("2.50"), date(2026, 3, 3): Decimal("2.50")}
