"""
SOKA-BAU / Winterbeschäftigung Rechenkern (Wave 8B - Pure Domain / No DB DDL)

Berechnet Umlage-Vorbereitung und Wintergeld-Komponenten gemaess §§ 101, 102, 354 SGB III:
- Schlechtwetterzeit: 01.12. bis 31.03.
- Mehraufwands-Wintergeld (MWG): 1,00 EUR/h fuer geleistete Arbeit vom 15.12. bis
  letztem Tag im Februar (monatl. Deckel: Dez 90 h, Jan 180 h, Feb 180 h gemaess § 102 Abs. 3 SGB III).
- Zuschuss-Wintergeld (ZWG): bis zu 2,50 EUR/h bei Vorwegausgleich / Aufloesung
  von Arbeitszeitguthaben zur Vermeidung von S-Kug in der Schlechtwetterzeit (§ 102 Abs. 2 SGB III).
- Winterbeschaeftigungsumlage: befristet abgesenkt auf 1,0 % (0,6 % AG + 0,4 % AN)
  fuer 2026 und 2027 (regulaerer Satz ohne Absenkung: 2,0 % = 1,2 % AG + 0,8 % AN);
  Urlaubskassenquote wird explizit vom Mandanten uebergeben (BRTV-/Tarif-abhaengig).

Offene Zertifizierungsgrenze: Keine offizielle SOKA-BAU-/DATEV-Baulohn-Uebermittlung.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional

from pydantic import BaseModel, Field

ZERTIFIZIERUNGSSTATUS = "rechenkern_lokal_nicht_soka_zertifiziert"
ZERTIFIZIERUNGSHINWEIS = (
    "Lokaler Vorbereitungs-Rechenkern nach §§ 102, 354 SGB III. Keine offizielle "
    "SOKA-BAU-Meldung (GSL/BRTV) und keine zertifizierte DATEV-Baulohn-Uebermittlung; "
    "Urlaubskassen- und Tarifsaetze muessen mandantenbezogen konfiguriert und durch "
    "Steuerberatung/Lohnbuero geprueft werden."
)

# Gesetzliche Eckwerte SGB III / SOKA-BAU Winterbeschaeftigungsumlage
WINTERGELD_UMLAGE_ABGESENKT_2026_2027 = Decimal("0.010")
WINTERGELD_UMLAGE_AG_ABGESENKT = Decimal("0.006")
WINTERGELD_UMLAGE_AN_ABGESENKT = Decimal("0.004")

WINTERGELD_UMLAGE_REGULAER = Decimal("0.020")
WINTERGELD_UMLAGE_AG_REGULAER = Decimal("0.012")
WINTERGELD_UMLAGE_AN_REGULAER = Decimal("0.008")

MWG_SATZ_EUR_PRO_H = Decimal("1.00")
ZWG_SATZ_EUR_PRO_H = Decimal("2.50")

MWG_MAX_STUNDEN_MONAT = {
    12: Decimal("90"),
    1: Decimal("180"),
    2: Decimal("180"),
}


def _round_cent(val: Decimal) -> Decimal:
    return val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def ist_schlechtwetterzeit(datum: date) -> bool:
    """Schlechtwetterzeit nach § 101 Abs. 2 SGB III: 01.12. bis 31.03."""
    return datum.month in (12, 1, 2, 3)


def ist_mwg_anspruchszeitraum(datum: date) -> bool:
    """Foerderzeitraum Mehraufwands-Wintergeld (§ 102 Abs. 3 SGB III): 15.12. bis Monatsende Feb."""
    if datum.month == 12:
        return datum.day >= 15
    return datum.month in (1, 2)


def winterumlage_saetze_fuer_jahr(
    jahr: int,
    override_gesamtquote: Optional[Decimal] = None,
) -> tuple[Decimal, Decimal, Decimal]:
    """Liefert (gesamt, ag_anteil, an_anteil) je Jahr bzw. expliziter Vorgabe."""
    if override_gesamtquote is not None:
        ag = _round_cent(override_gesamtquote * Decimal("0.60") * Decimal("100")) / Decimal("100")
        an = override_gesamtquote - ag
        return override_gesamtquote, ag, an
    if jahr in (2026, 2027):
        return (
            WINTERGELD_UMLAGE_ABGESENKT_2026_2027,
            WINTERGELD_UMLAGE_AG_ABGESENKT,
            WINTERGELD_UMLAGE_AN_ABGESENKT,
        )
    return (
        WINTERGELD_UMLAGE_REGULAER,
        WINTERGELD_UMLAGE_AG_REGULAER,
        WINTERGELD_UMLAGE_AN_REGULAER,
    )


class SokaWinterbauMonatEingabe(BaseModel):
    jahr: int = Field(..., ge=2020, le=2050)
    monat: int = Field(..., ge=1, le=12)
    bruttolohn_eur: Decimal = Field(..., ge=Decimal("0"))
    geleistete_winterstunden_mwg: Decimal = Field(Decimal("0"), ge=Decimal("0"))
    vorwegausgleich_stunden_zwg: Decimal = Field(Decimal("0"), ge=Decimal("0"))
    ausfallstunden_s_kug: Decimal = Field(Decimal("0"), ge=Decimal("0"))
    urlaubskassen_quote: Decimal = Field(
        ...,
        ge=Decimal("0"),
        le=Decimal("0.30"),
        description="BRTV-/tarifabhaengige Urlaubskassenquote (z. B. 0.1520 = 15,2 %), vom Mandanten anzugeben.",
    )
    winterumlage_quote_override: Optional[Decimal] = Field(
        None, ge=Decimal("0"), le=Decimal("0.05")
    )


class SokaWinterbauMonatErgebnis(BaseModel):
    jahr: int
    monat: int
    schlechtwetterzeit_aktiv: bool
    bruttolohn_eur: Decimal
    winterumlage_gesamt_quote: Decimal
    winterumlage_ag_eur: Decimal
    winterumlage_an_eur: Decimal
    winterumlage_gesamt_eur: Decimal
    urlaubskassen_beitrag_eur: Decimal
    mwg_anerkannte_stunden: Decimal
    mwg_betrag_eur: Decimal
    zwg_anerkannte_stunden: Decimal
    zwg_betrag_eur: Decimal
    ausfallstunden_s_kug: Decimal
    zertifizierungsstatus: str = ZERTIFIZIERUNGSSTATUS
    hinweis_recht: str = ZERTIFIZIERUNGSHINWEIS


def berechne_soka_winterbau_monat(
    eingabe: SokaWinterbauMonatEingabe,
) -> SokaWinterbauMonatErgebnis:
    """Berechnet Winterbeschaeftigungsumlage, Urlaubskasse und Wintergeld-Werte."""
    in_schlechtwetter = eingabe.monat in (12, 1, 2, 3)
    quote_ges, quote_ag, quote_an = winterumlage_saetze_fuer_jahr(
        eingabe.jahr,
        override_gesamtquote=eingabe.winterumlage_quote_override,
    )

    ag_eur = _round_cent(eingabe.bruttolohn_eur * quote_ag)
    an_eur = _round_cent(eingabe.bruttolohn_eur * quote_an)
    ges_eur = _round_cent(ag_eur + an_eur)
    uk_eur = _round_cent(eingabe.bruttolohn_eur * eingabe.urlaubskassen_quote)

    mwg_cap = MWG_MAX_STUNDEN_MONAT.get(eingabe.monat, Decimal("0"))
    mwg_stunden = min(eingabe.geleistete_winterstunden_mwg, mwg_cap)
    mwg_eur = _round_cent(mwg_stunden * MWG_SATZ_EUR_PRO_H)

    zwg_stunden = (
        eingabe.vorwegausgleich_stunden_zwg if in_schlechtwetter else Decimal("0")
    )
    zwg_eur = _round_cent(zwg_stunden * ZWG_SATZ_EUR_PRO_H)

    return SokaWinterbauMonatErgebnis(
        jahr=eingabe.jahr,
        monat=eingabe.monat,
        schlechtwetterzeit_aktiv=in_schlechtwetter,
        bruttolohn_eur=_round_cent(eingabe.bruttolohn_eur),
        winterumlage_gesamt_quote=quote_ges,
        winterumlage_ag_eur=ag_eur,
        winterumlage_an_eur=an_eur,
        winterumlage_gesamt_eur=ges_eur,
        urlaubskassen_beitrag_eur=uk_eur,
        mwg_anerkannte_stunden=mwg_stunden,
        mwg_betrag_eur=mwg_eur,
        zwg_anerkannte_stunden=zwg_stunden,
        zwg_betrag_eur=zwg_eur,
        ausfallstunden_s_kug=eingabe.ausfallstunden_s_kug,
    )
