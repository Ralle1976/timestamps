"""
TimeStamps Backend - Stundensaetze (MS 9, ohne DB)

Rates of one resource must not overlap; between two rates there may be
gaps, which mean "no rate" for that time.
"""
from datetime import date
from decimal import Decimal
from typing import Optional, Sequence


def satz_zum_zeitpunkt(saetze: Sequence, stichtag: date) -> Optional[Decimal]:
    """Rate valid on stichtag (gueltig_von <= stichtag <= gueltig_bis), else None.

    gueltig_bis None means open-ended. Should legacy data contain several
    valid rates, the most recently started one wins.
    """
    treffer = [
        satz for satz in saetze
        if satz.gueltig_von <= stichtag
        and (satz.gueltig_bis is None or satz.gueltig_bis >= stichtag)
    ]
    if not treffer:
        return None
    return max(treffer, key=lambda satz: satz.gueltig_von).satz_eur


def ueberlappt_satz(vorhandene: Sequence, von: date, bis: Optional[date]) -> bool:
    """Whether [von, bis] touches any existing rate period (bis None = open)."""
    for satz in vorhandene:
        endet_vor_neuem = satz.gueltig_bis is not None and satz.gueltig_bis < von
        beginnt_nach_neuem = bis is not None and satz.gueltig_von > bis
        if not (endet_vor_neuem or beginnt_nach_neuem):
            return True
    return False
