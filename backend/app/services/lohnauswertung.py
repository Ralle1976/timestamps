"""
TimeStamps Backend - Lohnarten aus der Auswertung ableiten

Reine Abbildung: Mitarbeiter-Kennzahlen der Analytics-Auswertung plus
aufgeloestes Lohnart-Mapping -> LohnartPositionen fuer den Export.

Die Rechnung entspricht dem bestehenden DATEV-Export (datev_export.py):
Normalstunden = Ist - Urlaub - Krank, Ueberstunden = Saldo. Urlaub/Krank
werden nur dann zusaetzlich als eigene Lohnart exportiert, wenn das Profil
das ausdruecklich will (`mit_abwesenheiten`) - sonst waeren sie doppelt.
"""
from datetime import date
from decimal import Decimal
from typing import Any, Dict, Iterable, List, Optional, Sequence

from app.services.lohn_positionen import (
    LohnartPosition,
    ersatz_personalnummer,
    quantisiere,
)
from app.services.lohnart_mapping import MappingZeile

# Interne Quelle -> Kennzahl-Attribut. `normalstunden` ist die Ausnahme:
# sie wird unten aus Ist/Urlaub/Krank gerechnet.
_KENNZAHL = {
    "ueberstunden": "saldo_stunden",
    "nachtstunden": "nacht_stunden",
    "sonntagsstunden": "sonntag_stunden",
    "feiertagsstunden": "feiertag_stunden",
    "urlaub": "urlaub_stunden",
    "krank": "krank_stunden",
}

REIHENFOLGE = (
    "normalstunden",
    "ueberstunden",
    "nachtstunden",
    "sonntagsstunden",
    "feiertagsstunden",
    "urlaub",
    "krank",
)


def ist_festgehalt_kennzahl(kennzahl: Any) -> bool:
    """True fuer Festgehalt-Empfaenger (kein Stundenlohn-Export fuer Regel-/Abwesenheitsstunden)."""
    if bool(getattr(kennzahl, "ist_festgehalt", False) or getattr(kennzahl, "festgehalt", False)):
        return True
    art = str(getattr(kennzahl, "verguetungsart", "") or "").strip().lower()
    return art in ("festgehalt", "monatsgehalt", "pauschale")


def _wert(kennzahl: Any, quelle: str) -> Decimal:
    """Berechnet den exportfaehigen Lohnartwert je Quelle.

    - Festgehalt-Schutz: normalstunden, urlaub und krank werden fuer
      Festgehalt-Empfaenger auf 0.00 gesetzt (keine Doppelzahlung neben Festgehalt).
    - Ueberstunden-Doppelzaehlung verhindern: positive saldo_stunden werden bereits
      ueber 'ueberstunden' (Lohnart 1001) verguetet und duerfen NICHT noch einmal
      in 'normalstunden' (Lohnart 1000) enthalten sein.
    """
    if ist_festgehalt_kennzahl(kennzahl) and quelle in (
        "normalstunden",
        "urlaub",
        "krank",
    ):
        return Decimal("0.00")
    if quelle == "normalstunden":
        ist = quantisiere(getattr(kennzahl, "ist_stunden", 0))
        abwesenheit = quantisiere(getattr(kennzahl, "urlaub_stunden", 0)) + quantisiere(
            getattr(kennzahl, "krank_stunden", 0)
        )
        ueberstunden_positiv = max(
            quantisiere(getattr(kennzahl, "saldo_stunden", 0)),
            Decimal("0.00"),
        )
        regulaer = ist - abwesenheit - ueberstunden_positiv
        return quantisiere(max(regulaer, Decimal("0.00")))
    return quantisiere(getattr(kennzahl, _KENNZAHL[quelle], 0))


def lohnart_wert(kennzahl: Any, quelle: str) -> Decimal:
    """Oeffentliche kanonische Berechnung eines Lohnartwerts (genutzt von Export & DATEV)."""
    return _wert(kennzahl, quelle)


def positionen_aus_kennzahlen(
    kennzahlen: Iterable[Any],
    *,
    von: date,
    bis: date,
    mapping: Dict[str, MappingZeile],
    mit_abwesenheiten: bool = False,
) -> List[LohnartPosition]:
    """Positionen in stabiler Reihenfolge (Mitarbeiter, Lohnart).

    Nullwerte werden ausgelassen (Rauschen im Lohnlauf). Fehlt eine
    Mapping-Regel, entfaellt die Lohnart - der Aufrufer weist im
    Dry-Run-Bericht darauf hin.
    """
    quellen = REIHENFOLGE if mit_abwesenheiten else tuple(
        q for q in REIHENFOLGE if q not in ("urlaub", "krank")
    )

    zeilen: List[LohnartPosition] = []
    for kennzahl in sorted(
        kennzahlen,
        key=lambda k: (
            (getattr(k, "personalnummer", None) or ""),
            getattr(k, "name", "") or "",
            str(getattr(k, "user_id", "")),
        ),
    ):
        personalnummer = getattr(kennzahl, "personalnummer", None) or ersatz_personalnummer(
            kennzahl.user_id
        )
        for quelle in quellen:
            regel = mapping.get(quelle)
            if regel is None:
                continue
            wert = _wert(kennzahl, quelle)
            if wert == 0:
                continue
            zeilen.append(
                LohnartPosition(
                    mitarbeiter_id=kennzahl.user_id,
                    personalnummer=personalnummer,
                    mitarbeiter_name=getattr(kennzahl, "name", "") or "",
                    lohnart=regel.ziel_schluessel,
                    bezeichnung=regel.ziel_bezeichnung,
                    wert=wert,
                    einheit="STD",
                    kostenstelle=regel.kostenstelle,
                    zeitraum_von=von,
                    zeitraum_bis=bis,
                )
            )
    return zeilen


def fehlende_mappings(
    mapping: Dict[str, MappingZeile], *, mit_abwesenheiten: bool = False
) -> List[str]:
    """Quellen ohne aufloesbare Regel - Grund fuer einen Dry-Run-Hinweis."""
    quellen = REIHENFOLGE if mit_abwesenheiten else tuple(
        q for q in REIHENFOLGE if q not in ("urlaub", "krank")
    )
    return [quelle for quelle in quellen if quelle not in mapping]


def mapping_zeilen_aus_orm(rows: Sequence[Any]) -> List[MappingZeile]:
    """ORM-Zeilen in reine MappingZeilen uebersetzen (Testbarkeit)."""
    return [
        MappingZeile(
            quelle=row.quelle,
            ziel_schluessel=row.ziel_schluessel,
            ziel_bezeichnung=row.ziel_bezeichnung,
            kostenstelle=row.kostenstelle,
            gueltig_ab=row.gueltig_ab,
            gueltig_bis=row.gueltig_bis,
            aktiv=bool(row.aktiv),
        )
        for row in rows
    ]


def optionale_kostenstelle(wert: Optional[str]) -> str:
    """Leere Kostenstellen als leerer String (DATEV will kein 'None')."""
    return (wert or "").strip()
