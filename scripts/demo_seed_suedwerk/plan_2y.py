"""2-Jahres-Plan (730 Tage) für SüdWerk: Dataclasses, Abwesenheiten, Schichten, Stempeltypen.

Reine Planungs-Logik OHNE DB-Zugriff. Deterministisch, testbar.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple
from uuid import NAMESPACE_DNS, UUID, uuid5
from zoneinfo import ZoneInfo

from demo_seed_suedwerk.feiertage_nrw import (
    nrw_holidays,
    month_starts_range,
    _nearest_weekday_before,
)

BERLIN_TZ = ZoneInfo("Europe/Berlin")


def _det_uuid(label: str) -> UUID:
    return uuid5(NAMESPACE_DNS, f"suedwerk-2y:{label}")


# ──────────────────────────────────────────────────────────────────────────────
# Dataclasses für den Plan
# ──────────────────────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class PlannedAbsence:
    emp_idx: int
    typ: str
    status: str
    von_datum: date
    bis_datum: date
    grund: str
    tage: Tuple[date, ...]


@dataclass(frozen=True)
class PlannedShift:
    emp_idx: int
    tag: date
    start_dt: datetime
    pause_start_dt: datetime
    pause_end_dt: datetime
    end_dt: datetime
    pause_min: int
    netto_sek: int
    brutto_sek: int
    soll_stunden: Decimal
    is_night: bool
    is_saturday_emergency: bool
    has_storno: bool
    storno_grund: Optional[str]
    stempeltyp: str
    notiz: Optional[str]


@dataclass(frozen=True)
class ZweiJahresPlan:
    window_start: date
    window_end: date
    month_starts: Tuple[date, ...]
    closed_months: Tuple[date, ...]
    open_month: date
    holidays: frozenset[date]
    company_workdays: Tuple[date, ...]
    absences: Tuple[PlannedAbsence, ...]
    shifts: Tuple[PlannedShift, ...]


# ──────────────────────────────────────────────────────────────────────────────
# Konstanten
# ──────────────────────────────────────────────────────────────────────────────

_STORNO_GRUENDE = (
    "Storno: Versehentliche Doppelerfassung am Bauterminal (GoBD)",
    "Storno: Falsches Bauprojekt bei Schichtbeginn gewählt",
    "Storno: Terminal-Fehlbuchung nach Rücksprache korrigiert",
    "Storno: Kolonnen-Sammelstempel versehentlich doppelt ausgelöst",
    "Storno: Mobile-PWA Offline-Sync Konflikt bei Wiederverbindung",
    "Storno: Kiosk-Terminal PIN-Verwechslung benachbarter Mitarbeiter",
)

_STEMPELARTEN = ("web", "mobile_pwa", "kiosk_terminal", "offline_sync", "kolonnen_sammel")

# (emp_idx_offset, typ, status, tage_von_heute, anzahl_tage, grund)
_ABWESENHEIT_SPECS_2Y = (
    # Jahr 2025 Urlaub
    (0, "urlaub", "genehmigt", 320, 10, "Sommerurlaub Hauptsaison"),
    (1, "urlaub", "genehmigt", 300, 10, "Sommerurlaub"),
    (2, "urlaub", "genehmigt", 280, 10, "Familienurlaub"),
    (3, "urlaub", "genehmigt", 260, 5, "Herbsturlaub"),
    (4, "urlaub", "genehmigt", 240, 5, "Erholung"),
    (5, "urlaub", "genehmigt", 220, 10, "Jahresurlaub"),
    (6, "urlaub", "genehmigt", 200, 5, "Frühjahrsurlaub"),
    (7, "urlaub", "genehmigt", 180, 10, "Sommerurlaub 2"),
    (8, "urlaub", "genehmigt", 160, 5, "Herbstferien"),
    (9, "urlaub", "genehmigt", 140, 5, "Brückentage"),
    (10, "urlaub", "genehmigt", 120, 10, "Langzeiturlaub"),
    (11, "urlaub", "genehmigt", 100, 5, "Erholung"),
    (12, "urlaub", "genehmigt", 80, 5, "Familienzeit"),
    (13, "urlaub", "genehmigt", 60, 10, "Sommerurlaub 3"),
    (14, "urlaub", "genehmigt", 40, 5, "Jahresende"),
    # Jahr 2026 Urlaub
    (15, "urlaub", "genehmigt", 365+320, 10, "Sommerurlaub 2026"),
    (16, "urlaub", "genehmigt", 365+300, 10, "Sommerurlaub 2026"),
    (17, "urlaub", "genehmigt", 365+280, 5, "Herbsturlaub 2026"),
    (18, "urlaub", "genehmigt", 365+240, 5, "Erholung 2026"),
    (19, "urlaub", "genehmigt", 365+200, 10, "Jahresurlaub 2026"),
    (20, "urlaub", "genehmigt", 365+160, 5, "Frühjahrsurlaub 2026"),
    # Krankheiten (kurz, §5 EFZG)
    (0, "krank", "angezeigt", 310, 2, "Grippe"),
    (2, "krank", "angezeigt", 290, 3, "Erkältung"),
    (4, "krank", "angezeigt", 250, 2, "Magen-Darm"),
    (6, "krank", "angezeigt", 210, 1, "Kopfschmerzen"),
    (8, "krank", "angezeigt", 180, 2, "Infekt"),
    (10, "krank", "angezeigt", 150, 3, "Grippe"),
    (12, "krank", "angezeigt", 110, 2, "Erkältung"),
    (14, "krank", "angezeigt", 70, 1, "Kurzzeit-AU"),
    (1, "krank", "angezeigt", 365+300, 2, "Grippe 2026"),
    (3, "krank", "angezeigt", 365+250, 3, "Infekt 2026"),
    (5, "krank", "angezeigt", 365+200, 2, "Erkältung 2026"),
    # Fortbildung
    (0, "fortbildung", "genehmigt", 280, 2, "Kranschein-Auffrischung"),
    (2, "fortbildung", "genehmigt", 250, 1, "Arbeitssicherheit"),
    (4, "fortbildung", "genehmigt", 200, 2, "PV-Montage-Schulung"),
    (6, "fortbildung", "genehmigt", 150, 1, "Erste-Hilfe"),
    (1, "fortbildung", "genehmigt", 365+250, 2, "Schweißer-Prüfung 2026"),
    # FZA (Überstundenabbau)
    (1, "fza", "genehmigt", 260, 2, "Überstundenabbau Q1"),
    (3, "fza", "genehmigt", 200, 2, "Überstundenabbau Q2"),
    (5, "fza", "genehmigt", 140, 2, "Überstundenabbau Q3"),
    (7, "fza", "genehmigt", 80, 2, "Überstundenabbau Q4"),
    (0, "fza", "genehmigt", 365+200, 2, "Überstundenabbau 2026"),
)


# ──────────────────────────────────────────────────────────────────────────────
# Saisonale Schicht-Ziele
# ──────────────────────────────────────────────────────────────────────────────

def _season_target_minutes(month: int, emp_idx: int, tag: date, abteilung: str) -> Tuple[time, int, int]:
    """Startzeit, Netto-Minuten, Pause je Saison, Rolle, Abteilung."""
    is_office = abteilung in ("Büro/Dispo/Leitung",)
    is_werkstatt = abteilung == "Werkstatt & Vorfertigung"
    is_ans = abteilung == "24/7 Anlagenservice"
    is_montage = abteilung == "Montage & Hallenbau"
    is_elektro = abteilung == "Elektro & Solar"

    jitter = ((emp_idx * 17 + tag.toordinal() * 11) % 6) * 15

    if month in (6, 7, 8):  # Sommer
        if is_office:
            start_t = time(8, 0)
            net_min = 480 + (jitter % 30)
        elif is_werkstatt:
            start_t = time(6, 30)
            net_min = 510 + jitter
        elif is_ans:
            start_t = time(6, 0)
            net_min = 480 + (jitter % 45)
        elif is_montage:
            start_t = time(6, 0)
            net_min = 540 + jitter
        elif is_elektro:
            start_t = time(7, 0)
            net_min = 510 + (jitter % 30)
        else:
            start_t = time(7, 0)
            net_min = 480 + jitter
    elif month in (4, 5, 9, 10):  # Übergangszeiten
        if is_office:
            start_t = time(8, 0)
            net_min = 480 + (jitter % 30)
        elif is_werkstatt:
            start_t = time(7, 0)
            net_min = 480 + jitter
        elif is_ans:
            start_t = time(6, 0)
            net_min = 480 + (jitter % 45)
        elif is_montage:
            start_t = time(7, 0)
            net_min = 510 + jitter
        elif is_elektro:
            start_t = time(7, 30)
            net_min = 480 + (jitter % 30)
        else:
            start_t = time(7, 30)
            net_min = 480 + jitter
    else:  # Winter
        if is_office:
            start_t = time(8, 0)
            net_min = 450 + (jitter % 30)
        elif is_werkstatt:
            start_t = time(7, 30)
            net_min = 450 + jitter
        elif is_ans:
            start_t = time(6, 30)
            net_min = 480 + (jitter % 45)
        elif is_montage:
            start_t = time(7, 30)
            net_min = 480 + jitter
        elif is_elektro:
            start_t = time(8, 0)
            net_min = 450 + (jitter % 30)
        else:
            start_t = time(8, 0)
            net_min = 450 + jitter

    pause_min = 45 if net_min > 540 else 30
    return start_t, net_min, pause_min


# ──────────────────────────────────────────────────────────────────────────────
# Abwesenheiten bauen
# ──────────────────────────────────────────────────────────────────────────────

def _build_absences_2y(
    today: date,
    holidays: Set[date],
    cutoff_date: date,
    num_stamping: int,
) -> Tuple[PlannedAbsence, ...]:
    absences: List[PlannedAbsence] = []
    seen_emp_days: Set[Tuple[int, date]] = set()

    for emp_offset, typ, status, days_ago, count_days, grund in _ABWESENHEIT_SPECS_2Y:
        emp_idx = emp_offset % num_stamping
        tage: List[date] = []
        anchor = today - timedelta(days=days_ago)
        cursor = anchor - timedelta(days=anchor.weekday())

        while len(tage) < count_days and cursor <= cutoff_date:
            if cursor.weekday() < 5 and cursor not in holidays and (emp_idx, cursor) not in seen_emp_days:
                tage.append(cursor)
                seen_emp_days.add((emp_idx, cursor))
            cursor += timedelta(days=1)

        if tage:
            absences.append(PlannedAbsence(
                emp_idx, typ, status, tage[0], tage[-1], grund, tuple(tage)
            ))

    return tuple(absences)


# ──────────────────────────────────────────────────────────────────────────────
# Hilfsfunktionen
# ──────────────────────────────────────────────────────────────────────────────

def _emp_idx_to_abteilung(emp_idx: int, num_stamping: int) -> str:
    rel = emp_idx / max(1, num_stamping)
    if rel < 0.24:
        return "Montage & Hallenbau"
    elif rel < 0.43:
        return "24/7 Anlagenservice"
    elif rel < 0.60:
        return "Elektro & Solar"
    elif rel < 0.74:
        return "Werkstatt & Vorfertigung"
    elif rel < 0.85:
        return "Fuhrpark & Logistik"
    else:
        return "Büro/Dispo/Leitung"


def _hat_nachtschicht(abteilung: str) -> bool:
    return abteilung in ("24/7 Anlagenservice", "Montage & Hallenbau")


def _stempeletyp_fuer_emp(emp_idx: int) -> str:
    h = (emp_idx * 123457 + 891011) % 1000
    if h < 300:
        return "web"
    elif h < 550:
        return "mobile_pwa"
    elif h < 750:
        return "kiosk_terminal"
    elif h < 900:
        return "offline_sync"
    else:
        return "kolonnen_sammel"


# ──────────────────────────────────────────────────────────────────────────────
# Hauptfunktion: 2-Jahres-Plan bauen
# ──────────────────────────────────────────────────────────────────────────────

def build_zweijahres_plan(
    today: date,
    *,
    start_date: date = date(2025, 1, 1),
    end_date: date = date(2026, 12, 31),
    recent_days: Optional[Sequence[date]] = None,
    num_stamping: int = 80,
    extra_blocked_days: Optional[Set[Tuple[int, date]]] = None,
) -> ZweiJahresPlan:
    """Reiner, deterministischer 2-Jahres-Plan (730 Tage, historische Stempel < today)."""
    window_start, window_end = start_date, end_date
    punch_end = min(window_end, today - timedelta(days=1))

    months = month_starts_range(window_start, max(window_start, punch_end))
    cur_month = date(today.year, today.month, 1)
    closed_months = tuple(m for m in months if m < cur_month)
    open_month = months[-1] if months else cur_month

    holidays: Set[date] = set()
    for yr in range(window_start.year, window_end.year + 1):
        holidays |= nrw_holidays(yr)

    recent_set = set(recent_days or ())
    recent_set.add(today)
    cutoff_date = min(recent_set) - timedelta(days=1) if recent_days else punch_end

    absences = _build_absences_2y(today, holidays, cutoff_date, num_stamping)
    blocked = set(extra_blocked_days or ())
    absences = tuple(
        ab for ab in absences
        if not any((ab.emp_idx, d) in blocked for d in ab.tage)
    )
    absence_days = {(ab.emp_idx, d): ab for ab in absences for d in ab.tage}

    # Samstags-Notdienst
    sat_dates: Set[date] = set()
    for off in (350, 320, 280, 240, 200, 160, 120, 80, 40, 10,
                365+320, 365+280, 365+240, 365+200, 365+160, 365+120, 365+80, 365+40):
        d = _nearest_weekday_before(today - timedelta(days=off), 5, holidays, cutoff_date)
        if d not in recent_set and d >= window_start:
            sat_dates.add(d)

    # Nachtschicht-Freitage
    night_fridays: Set[date] = set()
    for off in (340, 300, 260, 220, 180, 140, 100, 60, 20,
                365+300, 365+260, 365+220, 365+180, 365+140, 365+100, 365+60):
        d = _nearest_weekday_before(today - timedelta(days=off), 4, holidays, cutoff_date)
        if d not in recent_set and d >= window_start:
            night_fridays.add(d)

    # Storno-Tage
    storno_targets: Dict[Tuple[int, date], str] = {}
    for idx_s, off in enumerate(range(360, 0, -30)):
        for yr in (0, 365):
            d_s = _nearest_weekday_before(today - timedelta(days=off + yr), 1, holidays, cutoff_date)
            if d_s < window_start:
                continue
            emp_s = (idx_s * 7) % min(20, num_stamping)
            if (emp_s, d_s) not in absence_days and d_s not in recent_set:
                storno_targets[(emp_s, d_s)] = _STORNO_GRUENDE[idx_s % len(_STORNO_GRUENDE)]

    # Schichten generieren
    company_workdays: List[date] = []
    shifts: List[PlannedShift] = []

    cursor = window_start
    while cursor <= punch_end:
        is_wd = cursor.weekday() < 5
        is_hol = cursor in holidays
        is_sat = cursor in sat_dates

        if (is_wd and not is_hol) or is_sat:
            company_workdays.append(cursor)

        if cursor not in recent_set:
            if is_sat:
                for emp_idx in range(min(40, num_stamping)):
                    abteilung = _emp_idx_to_abteilung(emp_idx, num_stamping)
                    if abteilung not in ("Montage & Hallenbau", "24/7 Anlagenservice"):
                        continue
                    s_dt = datetime.combine(cursor, time(7, 30), tzinfo=BERLIN_TZ)
                    e_dt = datetime.combine(cursor, time(14, 0), tzinfo=BERLIN_TZ)
                    stempeltyp = _stempeletyp_fuer_emp(emp_idx)
                    shifts.append(PlannedShift(
                        emp_idx, cursor, s_dt,
                        datetime.combine(cursor, time(11, 30), tzinfo=BERLIN_TZ),
                        datetime.combine(cursor, time(12, 0), tzinfo=BERLIN_TZ),
                        e_dt, 30, 6 * 3600, int((e_dt - s_dt).total_seconds()),
                        Decimal("0.00"), False, True, False, None,
                        stempeltyp, "Samstags-Notdienst: Baustellensicherung",
                    ))
            elif is_wd and not is_hol:
                for emp_idx in range(num_stamping):
                    if (emp_idx, cursor) in absence_days or (emp_idx, cursor) in blocked:
                        continue

                    abteilung = _emp_idx_to_abteilung(emp_idx, num_stamping)

                    if cursor in night_fridays and _hat_nachtschicht(abteilung):
                        s_dt = datetime.combine(cursor, time(22, 0), tzinfo=BERLIN_TZ)
                        p_s = s_dt + timedelta(hours=4)
                        stempeltyp = _stempeletyp_fuer_emp(emp_idx)
                        shifts.append(PlannedShift(
                            emp_idx, cursor, s_dt, p_s, p_s + timedelta(minutes=45),
                            s_dt + timedelta(hours=8), 45,
                            int(7.25 * 3600), 8 * 3600, Decimal("8.00"),
                            True, False, False, None, stempeltyp,
                            "Nachtschicht: Sperrpause / Störungsdienst",
                        ))
                        continue

                    start_t, net_min, pause_min = _season_target_minutes(cursor.month, emp_idx, cursor, abteilung)
                    s_dt = datetime.combine(cursor, start_t, tzinfo=BERLIN_TZ)
                    p_s = datetime.combine(cursor, time(12, 0), tzinfo=BERLIN_TZ)
                    p_e = p_s + timedelta(minutes=pause_min)
                    e_dt = s_dt + timedelta(minutes=net_min + pause_min)

                    storno_r = storno_targets.get((emp_idx, cursor))
                    stempeltyp = _stempeletyp_fuer_emp(emp_idx)
                    shifts.append(PlannedShift(
                        emp_idx, cursor, s_dt, p_s, p_e, e_dt, pause_min,
                        net_min * 60, (net_min + pause_min) * 60, Decimal("8.00"),
                        False, False, storno_r is not None, storno_r, stempeltyp,
                        "Nachtschicht-Ausgleich" if cursor in night_fridays else None,
                    ))

        cursor += timedelta(days=1)

    return ZweiJahresPlan(
        window_start, window_end, months, closed_months, open_month,
        frozenset(sorted(h for h in holidays if window_start <= h <= window_end)),
        tuple(company_workdays), absences, tuple(shifts),
    )


# Re-export für Kompatibilität
__all__ = [
    "PlannedAbsence",
    "PlannedShift",
    "ZweiJahresPlan",
    "build_zweijahres_plan",
    "nrw_holidays",
    "month_starts_range",
    "_stempeletyp_fuer_emp",
]