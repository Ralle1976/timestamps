"""Verpflegungsmehraufwand (VMA) & Auslands-/Uebernachtungspauschalen (BMF-Stand 2026).

Inland (R 9.11 LStR):
- 14,00 EUR ab 8 h Abwesenheit bzw. An-/Abreisetag
- 28,00 EUR ab 24 h voller Kalendertag

Ausland (BMF-Schreiben vom 05.12.2025, gueltig ab 01.01.2026):
- Laender-/Staedtespezifische Pauschalen fuer Verpflegung (24h, 8h/An-/Abreise)
  sowie steuerfreie Uebernachtungspauschalen pro Land/Stadt.
- Mahlzeitenkuerzung (20 % Fruehstueck, 40 % Mittag, 40 % Abend bezogen auf
  den vollen 24h-Satz).
- Wichtig: Geschriebene Betraege (``vma_eur``, ``uebernachtung_pauschale_eur``)
  werden bei Erfassung fixiert; vor Abrechnung/Auswertung warnt
  ``pruefe_bmf_aktualitaet()``, falls das Bezugsjahr ueber dem Tabellenstand liegt.
"""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, List, Optional, Tuple

BMF_STAND_JAHR = 2026
BMF_SCHREIBEN_DATUM = "2025-12-05"
BMF_GUELTIG_AB = "2026-01-01"
BMF_QUELLE_URL = (
    "https://www.bundesfinanzministerium.de/Web/DE/Themen/Steuern/"
    "Steuerarten/Lohnsteuer/BMF_Schreiben_Allgemeines/bmf_schreiben_allgemeines.html"
)

VMA_8H_EUR = Decimal("14.00")
VMA_24H_EUR = Decimal("28.00")

SCHWELLE_8H_MINUTEN = 8 * 60
SCHWELLE_24H_MINUTEN = 24 * 60

VMA_BETRAEGE = {
    "kein": Decimal("0.00"),
    "8h": VMA_8H_EUR,
    "24h": VMA_24H_EUR,
}


@dataclass(frozen=True)
class AuslandsPauschale:
    code: str
    land: str
    stadt: Optional[str]
    vma_24h_eur: Decimal
    vma_8h_eur: Decimal
    uebernachtung_eur: Decimal
    waehrung: str = "EUR"


AUSLANDS_PAUSCHALEN_BMF: Tuple[AuslandsPauschale, ...] = (
    AuslandsPauschale("DE", "Deutschland (Inland)", None, Decimal("28.00"), Decimal("14.00"), Decimal("20.00")),
    AuslandsPauschale("AT", "Österreich", None, Decimal("50.00"), Decimal("33.00"), Decimal("117.00")),
    AuslandsPauschale("CH", "Schweiz", "Im Übrigen", Decimal("70.00"), Decimal("47.00"), Decimal("195.00")),
    AuslandsPauschale("CH-BERN", "Schweiz", "Bern", Decimal("82.00"), Decimal("55.00"), Decimal("195.00")),
    AuslandsPauschale("CH-GENF", "Schweiz", "Genf", Decimal("70.00"), Decimal("47.00"), Decimal("197.00")),
    AuslandsPauschale("FR", "Frankreich", "Im Übrigen", Decimal("53.00"), Decimal("36.00"), Decimal("105.00")),
    AuslandsPauschale("FR-PARIS", "Frankreich", "Paris & Dép. 77, 78, 91–95", Decimal("58.00"), Decimal("39.00"), Decimal("159.00")),
    AuslandsPauschale("IT", "Italien", "Im Übrigen", Decimal("42.00"), Decimal("28.00"), Decimal("150.00")),
    AuslandsPauschale("IT-ROM", "Italien", "Rom", Decimal("48.00"), Decimal("32.00"), Decimal("150.00")),
    AuslandsPauschale("IT-MAILAND", "Italien", "Mailand", Decimal("42.00"), Decimal("28.00"), Decimal("191.00")),
    AuslandsPauschale("NL", "Niederlande", None, Decimal("47.00"), Decimal("32.00"), Decimal("144.00")),
    AuslandsPauschale("BE", "Belgien", None, Decimal("59.00"), Decimal("40.00"), Decimal("142.00")),
    AuslandsPauschale("LU", "Luxemburg", None, Decimal("63.00"), Decimal("42.00"), Decimal("139.00")),
    AuslandsPauschale("DK", "Dänemark", None, Decimal("75.00"), Decimal("50.00"), Decimal("183.00")),
    AuslandsPauschale("PL", "Polen", "Im Übrigen", Decimal("34.00"), Decimal("23.00"), Decimal("94.00")),
    AuslandsPauschale("CZ", "Tschechien", None, Decimal("32.00"), Decimal("21.00"), Decimal("115.00")),
    AuslandsPauschale("ES", "Spanien", "Im Übrigen", Decimal("34.00"), Decimal("23.00"), Decimal("123.00")),
    AuslandsPauschale("GB", "Großbritannien", "Im Übrigen", Decimal("52.00"), Decimal("35.00"), Decimal("155.00")),
    AuslandsPauschale("GB-LONDON", "Großbritannien", "London", Decimal("66.00"), Decimal("44.00"), Decimal("224.00")),
    AuslandsPauschale("US", "USA", "Im Übrigen", Decimal("59.00"), Decimal("40.00"), Decimal("201.00")),
)

_BY_CODE: Dict[str, AuslandsPauschale] = {p.code: p for p in AUSLANDS_PAUSCHALEN_BMF}


def vma_fuer_dauer(minuten: int) -> Tuple[str, Decimal]:
    """VMA-Typ und fixierter Inlandsbetrag fuer eine Abwesenheitsdauer in Minuten."""
    if minuten < SCHWELLE_8H_MINUTEN:
        return "kein", VMA_BETRAEGE["kein"]
    if minuten < SCHWELLE_24H_MINUTEN:
        return "8h", VMA_8H_EUR
    return "24h", VMA_24H_EUR


def pauschale_fuer_land(land_code: str, minuten: int = 1440) -> Dict[str, object]:
    """Ermittelt VMA & Uebernachtungspauschale fuer Inland/Ausland."""
    eintrag = _BY_CODE.get((land_code or "DE").upper(), _BY_CODE["DE"])
    if minuten < SCHWELLE_8H_MINUTEN and eintrag.code == "DE":
        vma_eur = Decimal("0.00")
        vma_typ = "kein"
    elif minuten < SCHWELLE_24H_MINUTEN:
        vma_eur = eintrag.vma_8h_eur
        vma_typ = "8h"
    else:
        vma_eur = eintrag.vma_24h_eur
        vma_typ = "24h"
    return {
        "code": eintrag.code,
        "land": eintrag.land,
        "stadt": eintrag.stadt,
        "vma_typ": vma_typ,
        "vma_eur": f"{vma_eur:.2f}",
        "vma_8h_eur": f"{eintrag.vma_8h_eur:.2f}",
        "vma_24h_eur": f"{eintrag.vma_24h_eur:.2f}",
        "uebernachtung_eur": f"{eintrag.uebernachtung_eur:.2f}",
    }


def kuerze_verpflegung(
    vma_grund_eur: Decimal,
    vma_24h_eur: Decimal,
    *,
    fruehstueck: bool = False,
    mittag: bool = False,
    abend: bool = False,
) -> Decimal:
    """BMF-Kuerzung bei gestellten Mahlzeiten: 20 % Fruehstueck, je 40 % Mittag/Abend vom 24h-Satz."""
    abzug = Decimal("0.00")
    if fruehstueck:
        abzug += vma_24h_eur * Decimal("0.20")
    if mittag:
        abzug += vma_24h_eur * Decimal("0.40")
    if abend:
        abzug += vma_24h_eur * Decimal("0.40")
    ergebnis = max(Decimal("0.00"), vma_grund_eur - abzug)
    return ergebnis.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def pruefe_bmf_aktualitaet(bezugsdatum: Optional[date] = None) -> Dict[str, object]:
    """Prueft, ob der hinterlegte BMF-Tabellenstand fuer das Bezugsjahr aktuell ist."""
    stichtag = bezugsdatum or date.today()
    veraltet = stichtag.year > BMF_STAND_JAHR
    warnung = (
        f"Achtung: Das Auswertungsjahr {stichtag.year} liegt nach dem hinterlegten "
        f"BMF-Stand {BMF_STAND_JAHR} (Schreiben vom {BMF_SCHREIBEN_DATUM}). Bitte aktuelle "
        f"BMF-Auslandspauschalen pruefen, bevor die Reisekosten-Auswertung final abgerechnet wird."
        if veraltet
        else (
            f"Tabellenstand BMF {BMF_STAND_JAHR} (Schreiben vom {BMF_SCHREIBEN_DATUM}, gültig ab "
            f"{BMF_GUELTIG_AB}). Vor verbindlicher Lohnabrechnung bitte stets auf eventuelle "
            f"unterjaehrige BMF-Aktualisierungen gegenpruefen — ohne Pruefung keine steuerliche Gewaehr."
        )
    )
    return {
        "stand_jahr": BMF_STAND_JAHR,
        "bmf_schreiben_datum": BMF_SCHREIBEN_DATUM,
        "gueltig_ab": BMF_GUELTIG_AB,
        "quelle_url": BMF_QUELLE_URL,
        "veraltet": veraltet,
        "warnung": warnung,
        "mahlzeiten_kuerzung": {"fruehstueck_prozent": 20, "mittag_prozent": 40, "abend_prozent": 40},
    }
