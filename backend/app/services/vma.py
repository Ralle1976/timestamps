"""Verpflegungsmehraufwand (VMA) nach R 9.11 LStR (MS 14 Aussendienst Pro).

Vereinfachte Nachweisfuehrung: 14 EUR ab 8 h Abwesenheit, 28 EUR ab 24 h.
Mahlzeiten-Anrechnung (R 9.11 Abs. 3 LStR) wird bewusst nicht implementiert -
der Mandant entscheidet selbst, ob der Vorschlag angesetzt wird.

Wichtig: Der Betrag wird beim Schreiben FIXIERT (``vma_eur``), damit spaetere
Gesetzes-Aenderungen bestaetigte Buchungen nicht rueckwirkend veraendern.
"""
from decimal import Decimal
from typing import Tuple

VMA_8H_EUR = Decimal("14.00")
VMA_24H_EUR = Decimal("28.00")

SCHWELLE_8H_MINUTEN = 8 * 60
SCHWELLE_24H_MINUTEN = 24 * 60

VMA_BETRAEGE = {
    "kein": Decimal("0.00"),
    "8h": VMA_8H_EUR,
    "24h": VMA_24H_EUR,
}


def vma_fuer_dauer(minuten: int) -> Tuple[str, Decimal]:
    """VMA-Typ und fixierter Betrag fuer eine Abwesenheitsdauer in Minuten."""
    if minuten < SCHWELLE_8H_MINUTEN:
        return "kein", VMA_BETRAEGE["kein"]
    if minuten < SCHWELLE_24H_MINUTEN:
        return "8h", VMA_8H_EUR
    return "24h", VMA_24H_EUR
