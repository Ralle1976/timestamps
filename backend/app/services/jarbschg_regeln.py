"""
TimeStamps Backend - JArbSchG Regelwerk (reine Funktionen, ohne DB-Zugriff)

Fachliche Quelle: JArbSchG §§8, 11, 14, 17 und
JARBSCHG_TECHNISCHE_SPEZIFIKATION.md (JA-001..JA-035).
Wichtig: JArbSchG-Werte gelten NUR fuer Jugendliche, nicht mit ArbZG
(Erwachsene) verwechseln — z.B. Pausen 30/60 min statt 30/45 min.
"""
from datetime import date, datetime, time, timedelta
from typing import Collection, Optional

from app.models.jugendschutz import Altersgruppe
from app.models.zeiteintrag import Zeiteintrag

# Standardwerte, wenn fuer den Mitarbeiter keine Restriktion hinterlegt ist
# (§8: 8h/Tag, 40h/Woche; §14: Arbeitszeitfenster 06:00-20:00).
STANDARD_MAX_TAGESARBEITSZEIT = 8.0
STANDARD_MAX_WOCHENARBEITSZEIT = 40.0
STANDARD_FENSTER_START = time(6, 0)
STANDARD_FENSTER_ENDE = time(20, 0)


def check_age_classification(geburtsdatum: date) -> Altersgruppe:
    """Ermittelt die Altersgruppe: KIND (<15), JUGENDLICH (<18), VOLLJAEHRIG."""
    today = date.today()
    age = today.year - geburtsdatum.year - (
        (today.month, today.day) < (geburtsdatum.month, geburtsdatum.day)
    )
    if age < 15:
        return Altersgruppe.KIND
    elif age < 18:
        return Altersgruppe.JUGENDLICH
    return Altersgruppe.VOLLJAEHRIG


def arbeitsstunden(eintrag: Zeiteintrag) -> Optional[float]:
    """Arbeitsstunden eines Eintrags aus arbeitsbeginn/arbeitsende.

    Zeiteintrag hat keine gesamt_arbeitszeit-Spalte (gleiche Ableitung wie
    export_service._calc_gesamt_arbeitszeit).
    """
    if not eintrag.arbeitsbeginn or not eintrag.arbeitsende:
        return None
    return (eintrag.arbeitsende - eintrag.arbeitsbeginn).total_seconds() / 3600


def check_work_window(
    work_time: time,
    fenster_start: time = STANDARD_FENSTER_START,
    fenster_ende: time = STANDARD_FENSTER_ENDE,
) -> bool:
    """Liegt der Zeitpunkt im erlaubten Fenster (§14, Standard 06:00-20:00)?"""
    return fenster_start <= work_time <= fenster_ende


def validate_breaks(work_hours: float) -> int:
    """Erforderliche Pausenzeit gemaess JArbSchG §11 Abs. 1 (Minuten).

    Mehr als 4,5 bis 6 Stunden -> 30 min, mehr als 6 Stunden -> 60 min.
    """
    if work_hours <= 4.5:
        return 0
    elif work_hours <= 6:
        return 30
    return 60


def check_night_work(start_time: time, end_time: time) -> bool:
    """Nachtarbeit gemaess JArbSchG §14 Abs. 1 (Verbot 20:00-06:00).

    Das Nachtfenster umschliesst Mitternacht, deshalb zwei Segmente
    pruefen: 00:00-06:00 und 20:00-24:00 (erweiterte Zeitleiste bis 30:00).
    """
    def time_to_minutes(t: time) -> int:
        return t.hour * 60 + t.minute

    start_min = time_to_minutes(start_time)
    end_min = time_to_minutes(end_time)
    if end_min < start_min:
        end_min += 24 * 60  # Schicht über Mitternacht

    for night_start, night_ende in ((0, 6 * 60), (20 * 60, 30 * 60)):
        if start_min < night_ende and end_min > night_start:
            return True
    return False


def is_holiday(
    check_date: date, feiertage: Optional[Collection[date]] = None
) -> bool:
    """Prueft, ob das Datum ein hinterlegter gesetzlicher Feiertag (§17) ist."""
    if not feiertage:
        return False
    return check_date in feiertage


def check_sunday_holiday(
    check_date: date, feiertage: Optional[Collection[date]] = None
) -> bool:
    """Sonntag oder gesetzlicher Feiertag (§17 JArbSchG)."""
    return check_date.weekday() == 6 or is_holiday(check_date, feiertage)


def zeitdauer_stunden(start: time, ende: time) -> float:
    """Dauer einer Schicht in Stunden; Schichten über Mitternacht zählen weiter."""
    start_dt = datetime.combine(date.today(), start)
    ende_dt = datetime.combine(date.today(), ende)
    if ende_dt <= start_dt:
        ende_dt += timedelta(days=1)
    return (ende_dt - start_dt).total_seconds() / 3600


def as_time(value) -> time:
    """Restriktions-Fenster werden als 'HH:MM'-String gespeichert."""
    if isinstance(value, time):
        return value
    return datetime.strptime(value, "%H:%M").time()
