"""Unit-Tests fuer den SOKA-BAU / Winterbau Rechenkern (Wave 8B)."""

from datetime import date
from decimal import Decimal

from app.services.soka_bau_service import (
    ZERTIFIZIERUNGSSTATUS,
    SokaWinterbauMonatEingabe,
    berechne_soka_winterbau_monat,
    ist_mwg_anspruchszeitraum,
    ist_schlechtwetterzeit,
)


def test_schlechtwetterzeit_und_mwg_zeitraum_grenzen():
    assert ist_schlechtwetterzeit(date(2026, 11, 30)) is False
    assert ist_schlechtwetterzeit(date(2026, 12, 1)) is True
    assert ist_schlechtwetterzeit(date(2027, 3, 31)) is True
    assert ist_schlechtwetterzeit(date(2027, 4, 1)) is False

    assert ist_mwg_anspruchszeitraum(date(2026, 12, 14)) is False
    assert ist_mwg_anspruchszeitraum(date(2026, 12, 15)) is True
    assert ist_mwg_anspruchszeitraum(date(2027, 2, 28)) is True
    assert ist_mwg_anspruchszeitraum(date(2027, 3, 1)) is False


def test_winterbau_berechnung_2026_und_2027_abgesenkte_umlage_und_deckel():
    for jahr in (2026, 2027):
        res = berechne_soka_winterbau_monat(
            SokaWinterbauMonatEingabe(
                jahr=jahr,
                monat=12,
                bruttolohn_eur=Decimal("4000.00"),
                geleistete_winterstunden_mwg=Decimal("120"),  # Deckel Dez = 90 h
                vorwegausgleich_stunden_zwg=Decimal("16"),
                ausfallstunden_s_kug=Decimal("8"),
                urlaubskassen_quote=Decimal("0.1520"),
            )
        )
        assert res.schlechtwetterzeit_aktiv is True
        assert res.winterumlage_gesamt_quote == Decimal("0.010")
        assert res.winterumlage_ag_eur == Decimal("24.00")
        assert res.winterumlage_an_eur == Decimal("16.00")
        assert res.winterumlage_gesamt_eur == Decimal("40.00")
        assert res.urlaubskassen_beitrag_eur == Decimal("608.00")
        assert res.mwg_anerkannte_stunden == Decimal("90")
        assert res.mwg_betrag_eur == Decimal("90.00")
        assert res.zwg_anerkannte_stunden == Decimal("16")
        assert res.zwg_betrag_eur == Decimal("40.00")
        assert res.zertifizierungsstatus == ZERTIFIZIERUNGSSTATUS


def test_winterbau_sommermonat_kein_mwg_oder_zwg_und_regulaere_umlage_nach_absenkung():
    res = berechne_soka_winterbau_monat(
        SokaWinterbauMonatEingabe(
            jahr=2028,
            monat=7,
            bruttolohn_eur=Decimal("3500.00"),
            geleistete_winterstunden_mwg=Decimal("100"),
            vorwegausgleich_stunden_zwg=Decimal("10"),
            urlaubskassen_quote=Decimal("0.1520"),
        )
    )
    assert res.schlechtwetterzeit_aktiv is False
    assert res.winterumlage_gesamt_quote == Decimal("0.020")
    assert res.winterumlage_ag_eur == Decimal("42.00")
    assert res.winterumlage_an_eur == Decimal("28.00")
    assert res.mwg_betrag_eur == Decimal("0.00")
    assert res.zwg_betrag_eur == Decimal("0.00")
