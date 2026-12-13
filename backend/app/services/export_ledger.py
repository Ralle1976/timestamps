"""
TimeStamps Backend - Export-Ledger-Planung (pure)

Vergleicht die aktuell berechneten Lohnarten-Positionen mit dem festge-
schriebenen Bestand und entscheidet, was exportiert werden muss:

  NEU          Schluessel wurde noch nie exportiert -> Vollwert
  KORREKTUR    Wert/Zuordnung weicht ab -> DIFFERENZ (neu - alt)
  STORNO       Schluessel verschwindet (z.B. Austritt, Mapping aus) -> -alt
  UNVERAENDERT identischer Quell-Hash -> wird nicht exportiert

Der exportierte Betrag ist bei KORREKTUR bewusst die Differenz, nicht der
Vollwert: ein erneuter Import derselben Periode kann so nicht doppelt
zahlen. Nur die Summe aller festgeschriebenen Zeilen eines Schluessels ist
der beim Empfaenger angekommene Stand.

Reine Funktionen ohne DB - die Festschreibung macht der Repo/Service.
"""
import hashlib
from dataclasses import dataclass
from decimal import Decimal
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from app.services.lohn_positionen import LohnartPosition, quantisiere

MODI = ("ERSTLAUF", "DELTA")

KORREKTUR_NEU = "NEU"
KORREKTUR_ABWEICHUNG = "KORREKTUR"
KORREKTUR_STORNO = "STORNO"


def quell_hash(position: LohnartPosition) -> str:
    """Stabiler Fingerabdruck einer Position (Schluessel + Wert + Zuordnung).

    Kostenstelle/Bezeichnung gehoeren dazu: eine reine Umkontierung ohne
    Wertaenderung muss beim Empfaenger ankommen (Differenz dann 0,00).
    """
    teile = [
        position.personalnummer,
        position.lohnart,
        position.zeitraum_von.isoformat(),
        position.zeitraum_bis.isoformat(),
        f"{quantisiere(position.wert):.2f}",
        position.kostenstelle or "",
        position.bezeichnung,
    ]
    return hashlib.sha256("\x1f".join(teile).encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class BestandZeile:
    """Letzte festgeschriebene Zeile eines Schluessels."""

    personalnummer: str
    mitarbeiter_name: str
    lohnart: str
    bezeichnung: str
    kostenstelle: Optional[str]
    einheit: str
    zeitraum_von: object
    zeitraum_bis: object
    voll_wert: Decimal
    quell_hash: str
    item_id: Optional[object] = None


@dataclass(frozen=True)
class DeltaZeile:
    """Eine zu exportierende Zeile samt Buchungsart.

    `position` ist die Transportzeile (bei KORREKTUR/STORNO die Differenz),
    `quell_position` traegt den vollen berechneten Wert. Der Hash des
    Bestands wird immer ueber den Vollwert gebildet - sonst wuerde der
    naechste Lauf die Differenz mit dem Vollwert vergleichen.
    """

    position: LohnartPosition
    quell_position: LohnartPosition
    korrektur_typ: str
    vorgaenger_wert: Optional[Decimal] = None
    vorgaenger_item_id: Optional[object] = None

    @property
    def wert(self) -> Decimal:
        return self.position.wert

    @property
    def voll_wert(self) -> Decimal:
        return self.quell_position.wert


@dataclass(frozen=True)
class DeltaPlan:
    """Ergebnis der Planung; `zu_exportieren` geht in die Datei."""

    neue: Tuple[DeltaZeile, ...] = ()
    korrekturen: Tuple[DeltaZeile, ...] = ()
    stornos: Tuple[DeltaZeile, ...] = ()
    unveraendert: Tuple[LohnartPosition, ...] = ()
    konflikte: Tuple[str, ...] = ()
    modus: str = "DELTA"

    @property
    def zu_exportieren(self) -> Tuple[DeltaZeile, ...]:
        return self.neue + self.korrekturen + self.stornos

    @property
    def positionen(self) -> Tuple[LohnartPosition, ...]:
        return tuple(zeile.position for zeile in self.zu_exportieren)

    @property
    def summe_wert(self) -> Decimal:
        return sum((zeile.wert for zeile in self.zu_exportieren), Decimal("0.00"))

    @property
    def leer(self) -> bool:
        return not self.zu_exportieren

    @property
    def lauf_typ(self) -> str:
        if self.modus == "ERSTLAUF" and not self.korrekturen and not self.stornos:
            return "ERSTLAUF"
        if self.korrekturen or self.stornos:
            return "NACHBERECHNUNG"
        return "ERSTLAUF"


def _storno_zeile(bestand: BestandZeile) -> DeltaZeile:
    position = LohnartPosition(
        mitarbeiter_id=None,
        personalnummer=bestand.personalnummer,
        mitarbeiter_name=bestand.mitarbeiter_name,
        lohnart=bestand.lohnart,
        bezeichnung=bestand.bezeichnung,
        wert=quantisiere(-bestand.voll_wert),
        einheit=bestand.einheit or "STD",
        kostenstelle=bestand.kostenstelle,
        zeitraum_von=bestand.zeitraum_von,
        zeitraum_bis=bestand.zeitraum_bis,
        korrektur_typ=KORREKTUR_STORNO,
        vorgaenger_wert=bestand.voll_wert,
    )
    # Vollwert 0: taucht der Schluessel spaeter wieder auf, ist die
    # Differenz der volle neue Wert (und der Hash passt nie auf 0).
    quell_position = LohnartPosition(
        mitarbeiter_id=None,
        personalnummer=bestand.personalnummer,
        mitarbeiter_name=bestand.mitarbeiter_name,
        lohnart=bestand.lohnart,
        bezeichnung=bestand.bezeichnung,
        wert=Decimal("0.00"),
        einheit=bestand.einheit or "STD",
        kostenstelle=bestand.kostenstelle,
        zeitraum_von=bestand.zeitraum_von,
        zeitraum_bis=bestand.zeitraum_bis,
    )
    return DeltaZeile(
        position=position,
        quell_position=quell_position,
        korrektur_typ=KORREKTUR_STORNO,
        vorgaenger_wert=bestand.voll_wert,
        vorgaenger_item_id=bestand.item_id,
    )


def _korrektur_zeile(position: LohnartPosition, bestand: BestandZeile) -> DeltaZeile:
    differenz = quantisiere(position.wert - bestand.voll_wert)
    neue_position = LohnartPosition(
        mitarbeiter_id=position.mitarbeiter_id,
        personalnummer=position.personalnummer,
        mitarbeiter_name=position.mitarbeiter_name,
        lohnart=position.lohnart,
        bezeichnung=position.bezeichnung,
        wert=differenz,
        einheit=position.einheit,
        kostenstelle=position.kostenstelle,
        zeitraum_von=position.zeitraum_von,
        zeitraum_bis=position.zeitraum_bis,
        korrektur_typ=KORREKTUR_ABWEICHUNG,
        vorgaenger_wert=bestand.voll_wert,
    )
    return DeltaZeile(
        position=neue_position,
        quell_position=position,
        korrektur_typ=KORREKTUR_ABWEICHUNG,
        vorgaenger_wert=bestand.voll_wert,
        vorgaenger_item_id=bestand.item_id,
    )


def plane_lauf(
    positionen: Iterable[LohnartPosition],
    bestand: Dict[Tuple, BestandZeile],
    *,
    modus: str = "DELTA",
) -> DeltaPlan:
    """Plant einen Lauf gegen den festgeschriebenen Bestand.

    Doppelte Schluessel in `positionen` sind ein Programmfehler (die
    Positionsbildung ist je Schluessel eindeutig) und werden laut abgelehnt,
    statt eine Zeile still zu verlieren.
    """
    if modus not in MODI:
        raise ValueError(f"Modus muss einer von {MODI} sein, nicht {modus!r}")

    neue: List[DeltaZeile] = []
    korrekturen: List[DeltaZeile] = []
    unveraendert: List[LohnartPosition] = []
    konflikte: List[str] = []
    gesehen = set()

    for position in positionen:
        if position.schluessel in gesehen:
            raise ValueError(f"Doppelter Schluessel in den Positionen: {position.schluessel}")
        gesehen.add(position.schluessel)

        bestand_zeile = bestand.get(position.schluessel)
        if bestand_zeile is None:
            neue.append(
                DeltaZeile(
                    position=position,
                    quell_position=position,
                    korrektur_typ=KORREKTUR_NEU,
                )
            )
            continue

        if bestand_zeile.quell_hash == quell_hash(position):
            unveraendert.append(position)
            continue

        if modus == "ERSTLAUF":
            # Ein Erstlauf fasst festgeschriebene Schluessel nicht an; die
            # Abweichung muss als Nachberechnung laufen.
            konflikte.append(_beschreibe(position))
            continue

        korrekturen.append(_korrektur_zeile(position, bestand_zeile))

    stornos: List[DeltaZeile] = []
    if modus == "DELTA":
        for schluessel, bestand_zeile in bestand.items():
            if schluessel in gesehen:
                continue
            stornos.append(_storno_zeile(bestand_zeile))

    return DeltaPlan(
        neue=tuple(neue),
        korrekturen=tuple(korrekturen),
        stornos=tuple(stornos),
        unveraendert=tuple(unveraendert),
        konflikte=tuple(konflikte),
        modus=modus,
    )


def _beschreibe(position: LohnartPosition) -> str:
    return (
        f"{position.personalnummer} / Lohnart {position.lohnart} "
        f"({position.zeitraum_von} bis {position.zeitraum_bis}) ist bereits "
        "festgeschrieben und weicht ab - bitte als Nachberechnung exportieren."
    )


def naechster_lauf_typ(bestand: Dict[Tuple, BestandZeile], plan: DeltaPlan) -> str:
    """Erstlauf nur, wenn fuer den Zeitraum noch nichts festgeschrieben ist."""
    if not bestand:
        return "ERSTLAUF"
    return plan.lauf_typ
