"""NRW-Feiertage 2025/2026 für SüdWerk Demo-Simulator.

Bundeseinheitliche Feiertage + Fronleichnam (60. Tag nach Ostern) + Allerheiligen (1.11.).
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Set


def _easter_sunday(year: int) -> date:
    """Anonymer Gregorianischer Algorithmus für Ostersonntag."""
    a, b, c = year % 19, year // 100, year % 100
    d, e = b // 4, b % 4
    f, g = (b + 8) // 25, (b - (b + 8) // 25 + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    el = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * el) // 451
    month = (h + el - 7 * m + 114) // 31
    day = ((h + el - 7 * m + 114) % 31) + 1
    return date(year, month, day)


def nrw_holidays(year: int) -> Set[date]:
    """NRW-Feiertage: bundeseinheitlich + Fronleichnam + Allerheiligen."""
    easter = _easter_sunday(year)
    return {
        date(year, 1, 1),                    # Neujahr
        easter - timedelta(days=2),          # Karfreitag
        easter + timedelta(days=1),          # Ostermontag
        date(year, 5, 1),                    # Tag der Arbeit
        easter + timedelta(days=39),         # Christi Himmelfahrt
        easter + timedelta(days=50),         # Pfingstmontag
        easter + timedelta(days=60),         # Fronleichnam (NRW)
        date(year, 10, 3),                   # Tag der Deutschen Einheit
        date(year, 11, 1),                   # Allerheiligen (NRW)
        date(year, 12, 25),                  # 1. Weihnachten
        date(year, 12, 26),                  # 2. Weihnachten
    }


def month_starts_range(start: date, end: date) -> tuple[date, ...]:
    """Alle Monatsanfänge zwischen start und end (inklusiv)."""
    starts = []
    cursor = date(start.year, start.month, 1)
    while cursor <= end:
        starts.append(cursor)
        if cursor.month == 12:
            cursor = date(cursor.year + 1, 1, 1)
        else:
            cursor = date(cursor.year, cursor.month + 1, 1)
    return tuple(starts)


def _nearest_weekday_before(anchor: date, target_wd: int, holidays: Set[date], cutoff: date) -> date:
    """Nächster Wochentag <= anchor und <= cutoff, nicht in holidays."""
    from datetime import timedelta
    d = min(anchor, cutoff)
    while d.weekday() != target_wd or d in holidays:
        d -= timedelta(days=1)
    return d