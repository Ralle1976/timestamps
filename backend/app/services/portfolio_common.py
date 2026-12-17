"""Gemeinsame Helfer der Auswertungs-Portfolio-Berichte: Zeitraum-Default und Finanz-Rollen."""
from __future__ import annotations
from datetime import date, datetime
from typing import Optional
from zoneinfo import ZoneInfo

BERLIN_TZ = ZoneInfo("Europe/Berlin")

FINANCE_ROLES = {"admin", "projektleiter", "sachbearbeiter_lohn", "pruefer_readonly"}

def default_zeitraum(
    von_datum: Optional[date], bis_datum: Optional[date]
) -> tuple[date, date]:
    heute = datetime.now(BERLIN_TZ).date()
    von = von_datum or date(heute.year, heute.month, 1)
    bis = bis_datum or heute
    if bis < von:
        raise ValueError("bis_datum darf nicht vor von_datum liegen.")
    if (bis - von).days > 366:
        raise ValueError("Maximaler Auswertungszeitraum betraegt 366 Tage.")
    return von, bis
