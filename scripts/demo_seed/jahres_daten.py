"""Demo-Seed Wave 4: Deterministischer 1-Jahres-Datensatz (~250 Werktage / 12 Monate).

Erzeugt fuer den fiktiven Demo-Mandanten "Mustermann Bau GmbH" synthetische
Ganzjahresdaten (Sommer-Spitzen 8,5-9,5 h vs. Winter 7,5-8,0 h, Samstags-Notdienst,
Nachtschicht, GoBD-Stornos, Feiertage, Abwesenheiten, 12-Monats-Konten,
11 abgeschlossene Monatsabschluesse + offenen laufenden Monat, PlanEintraege).
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, List, Optional, Sequence, Set, Tuple
from uuid import NAMESPACE_DNS, UUID, uuid5
from zoneinfo import ZoneInfo

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.antrag import Antrag
from app.models.arbeitszeitkonto import Arbeitszeitkonto
from app.models.arbeitstag import Arbeitstag
from app.models.auftrag import Auftrag
from app.models.kolonne import Kolonne
from app.models.mitarbeiter import Mitarbeiter
from app.models.monatsabschluss import Monatsabschluss
from app.models.planung_eintrag import PlanEintrag
from app.models.tenant import Tenant
from app.models.zeiteintrag import Zeiteintrag

BERLIN_TZ = ZoneInfo("Europe/Berlin")
_STORNO_GRUENDE = (
    "Storno: Versehentliche Doppelerfassung am Bauterminal (GoBD)",
    "Storno: Falsches Bauprojekt bei Schichtbeginn gewaehlt",
    "Storno: Terminal-Fehlbuchung nach Ruecksprache korrigiert",
)
_ABWESENHEIT_SPECS = (
    (0, "urlaub", "genehmigt", 154, 5, "Sommerurlaub Kolonne Nord"),
    (1, "urlaub", "genehmigt", 140, 7, "Jahresurlaub Sommer"),
    (2, "urlaub", "genehmigt", 126, 5, "Erholungsurlaub Sommer"),
    (3, "urlaub", "genehmigt", 112, 6, "Familienurlaub Hochsaison"),
    (4, "urlaub", "genehmigt", 98, 5, "Erholungsurlaub"),
    (5, "urlaub", "genehmigt", 84, 5, "Bauleitungs-Urlaub"),
    (6, "urlaub", "genehmigt", 70, 5, "Erholungsurlaub Verwaltung"),
    (1, "urlaub", "genehmigt", 238, 3, "Fruehjahrsurlaub"),
    (2, "urlaub", "genehmigt", 210, 3, "Herbsturlaub"),
    (4, "urlaub", "genehmigt", 189, 3, "Brueckenwoche Urlaub"),
    (1, "krank", "angezeigt", 287, 2, "Arbeitsunfaehigkeit mit LFZ"),
    (3, "krank", "angezeigt", 252, 3, "Erkaeltung / AU-Bescheinigung"),
    (4, "krank", "angezeigt", 56, 2, "Arbeitsunfaehigkeit (§5 EFZG)"),
    (5, "krank", "angezeigt", 315, 2, "Kurzzeit-AU"),
    (0, "fortbildung", "genehmigt", 175, 1, "Kranschein- & Arbeitssicherheitsschulung"),
    (3, "fza", "genehmigt", 266, 1, "Ueberstundenabbau nach Winterdienst"),
)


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
    notiz: Optional[str]


@dataclass(frozen=True)
class JahresPlan:
    window_start: date
    window_end: date
    month_starts: Tuple[date, ...]
    closed_months: Tuple[date, ...]
    open_month: date
    holidays: frozenset[date]
    company_workdays: Tuple[date, ...]
    absences: Tuple[PlannedAbsence, ...]
    shifts: Tuple[PlannedShift, ...]


def _det_uuid(label: str) -> UUID:
    return uuid5(NAMESPACE_DNS, f"timestamps-demo-1year:{label}")


def _easter_sunday(year: int) -> date:
    """Anonymer Gregorianischer Algorithmus fuer den Ostersonntag."""
    a, b, c = year % 19, year // 100, year % 100
    d, e, f, g = b // 4, b % 4, (b + 8) // 25, (b - (b + 8) // 25 + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    el = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * el) // 451
    month, day = (h + el - 7 * m + 114) // 31, ((h + el - 7 * m + 114) % 31) + 1
    return date(year, month, day)


def german_holidays(year: int) -> Set[date]:
    """Bundeseinheitliche gesetzliche Feiertage."""
    easter = _easter_sunday(year)
    return {
        date(year, 1, 1), easter - timedelta(days=2), easter + timedelta(days=1),
        date(year, 5, 1), easter + timedelta(days=39), easter + timedelta(days=50),
        date(year, 10, 3), date(year, 12, 25), date(year, 12, 26),
    }


def month_starts_back(today: date, months: int = 12) -> Tuple[date, ...]:
    """Liefert `months` Monatsanfaenge bis einschliesslich aktuellem Monat."""
    base = today.year * 12 + (today.month - 1)
    return tuple(
        date(divmod(base + off, 12)[0], divmod(base + off, 12)[1] + 1, 1)
        for off in range(-(months - 1), 1)
    )


def _season_target_minutes(month: int, emp_idx: int, tag: date) -> Tuple[time, int, int]:
    """Startzeit, Netto-Minuten und Pause je Saison und Rolle."""
    is_office = emp_idx >= 5
    jitter = ((emp_idx * 13 + tag.toordinal() * 7) % 4) * 15
    if month in (6, 7, 8):
        start_t = time(7, 30) if is_office else time(6, 30)
        net_min = (495 + (jitter % 30)) if emp_idx == 6 else ((510 + (jitter % 45)) if emp_idx == 5 else 525 + jitter)
    elif month in (4, 5, 9, 10):
        start_t = time(8, 0) if is_office else time(7, 0)
        net_min = 480 + (jitter if not is_office else jitter % 30)
    else:
        start_t = time(8, 0) if is_office else time(7, 30)
        net_min = 450 + (jitter % 45)
    return start_t, net_min, (45 if net_min > 540 else 30)


def _nearest_weekday_before(anchor: date, target_wd: int, holidays: Set[date], cutoff: date) -> date:
    d = min(anchor, cutoff)
    while d.weekday() != target_wd or d in holidays:
        d -= timedelta(days=1)
    return d


def _build_absences(
    today: date, holidays: Set[date], cutoff_date: date, num_stamping: int
) -> Tuple[PlannedAbsence, ...]:
    absences: List[PlannedAbsence] = []
    seen_emp_days: Set[Tuple[int, date]] = set()
    for emp_idx, typ, status, days_ago, count_days, grund in _ABWESENHEIT_SPECS:
        if emp_idx >= num_stamping:
            continue
        tage: List[date] = []
        anchor = today - timedelta(days=days_ago)
        cursor = anchor - timedelta(days=anchor.weekday())
        while len(tage) < count_days and cursor <= cutoff_date:
            if cursor.weekday() < 5 and cursor not in holidays and (emp_idx, cursor) not in seen_emp_days:
                tage.append(cursor)
                seen_emp_days.add((emp_idx, cursor))
            cursor += timedelta(days=1)
        if tage:
            absences.append(PlannedAbsence(emp_idx, typ, status, tage[0], tage[-1], grund, tuple(tage)))
    return tuple(absences)


def build_jahres_plan(
    today: date, *, recent_days: Optional[Sequence[date]] = None, num_stamping: int = 7
) -> JahresPlan:
    """Reine, deterministische Jahresplanung ueber ~250 Werktage / 12 Monate."""
    window_start, window_end = today - timedelta(days=365), today - timedelta(days=1)
    months = month_starts_back(today, 12)
    holidays: Set[date] = set()
    for yr in range(window_start.year, window_end.year + 1):
        holidays |= german_holidays(yr)

    recent_set = set(recent_days or ())
    cutoff_date = min(recent_set) - timedelta(days=1) if recent_set else today - timedelta(days=21)
    absences = _build_absences(today, holidays, cutoff_date, num_stamping)
    absence_days = {(ab.emp_idx, d): ab for ab in absences for d in ab.tage}

    sat_dates = {_nearest_weekday_before(today - timedelta(days=o), 5, holidays, cutoff_date) for o in (290, 200, 115, 42)} - recent_set
    night_fridays = {_nearest_weekday_before(today - timedelta(days=o), 4, holidays, cutoff_date) for o in (270, 160, 68)} - recent_set

    storno_targets: Dict[Tuple[int, date], str] = {}
    for idx_s, off in enumerate((320, 255, 195, 145, 95, 35)):
        d_s = _nearest_weekday_before(today - timedelta(days=off), 2, holidays, cutoff_date)
        emp_s = idx_s % min(5, num_stamping)
        if (emp_s, d_s) not in absence_days and d_s not in recent_set:
            storno_targets[(emp_s, d_s)] = _STORNO_GRUENDE[idx_s % len(_STORNO_GRUENDE)]

    company_workdays: List[date] = []
    shifts: List[PlannedShift] = []
    cursor = window_start
    while cursor <= window_end:
        is_wd, is_hol, is_sat = cursor.weekday() < 5, cursor in holidays, cursor in sat_dates
        if (is_wd and not is_hol) or is_sat:
            company_workdays.append(cursor)
        if cursor not in recent_set:
            if is_sat:
                for emp_idx in (i for i in (0, 3) if i < num_stamping):
                    s_dt = datetime.combine(cursor, time(7, 30), tzinfo=BERLIN_TZ)
                    e_dt = datetime.combine(cursor, time(14, 0), tzinfo=BERLIN_TZ)
                    shifts.append(PlannedShift(
                        emp_idx, cursor, s_dt, datetime.combine(cursor, time(11, 30), tzinfo=BERLIN_TZ),
                        datetime.combine(cursor, time(12, 0), tzinfo=BERLIN_TZ), e_dt, 30, 6 * 3600,
                        int((e_dt - s_dt).total_seconds()), Decimal("0.00"), False, True, False, None,
                        "Samstags-Sondereinsatz: Baustellensicherung",
                    ))
            elif is_wd and not is_hol:
                for emp_idx in range(num_stamping):
                    if (emp_idx, cursor) in absence_days:
                        continue
                    if cursor in night_fridays and emp_idx in (1, 4):
                        s_dt = datetime.combine(cursor, time(22, 0), tzinfo=BERLIN_TZ)
                        p_s = s_dt + timedelta(hours=4)
                        shifts.append(PlannedShift(
                            emp_idx, cursor, s_dt, p_s, p_s + timedelta(minutes=45), s_dt + timedelta(hours=8),
                            45, int(7.25 * 3600), 8 * 3600, Decimal("8.00"), True, False, False, None,
                            "Nachtschicht: Sperrpause Brueckenbau",
                        ))
                        continue
                    start_t, net_min, pause_min = _season_target_minutes(cursor.month, emp_idx, cursor)
                    s_dt = datetime.combine(cursor, start_t, tzinfo=BERLIN_TZ)
                    p_s = datetime.combine(cursor, time(12, 0), tzinfo=BERLIN_TZ)
                    storno_r = storno_targets.get((emp_idx, cursor))
                    shifts.append(PlannedShift(
                        emp_idx, cursor, s_dt, p_s, p_s + timedelta(minutes=pause_min),
                        s_dt + timedelta(minutes=net_min + pause_min), pause_min, net_min * 60,
                        (net_min + pause_min) * 60, Decimal("8.00"), False, False, storno_r is not None,
                        storno_r, "Nachtschicht-Ausgleich" if cursor in night_fridays else None,
                    ))
        cursor += timedelta(days=1)

    return JahresPlan(
        window_start, window_end, months, months[:-1], months[-1],
        frozenset(sorted(h for h in holidays if window_start <= h <= window_end)),
        tuple(company_workdays), absences, tuple(shifts),
    )


def _empty_arbeitstag(tenant_id: Optional[UUID], user_id: Optional[UUID], tag: date, soll: Decimal, typ: str) -> Arbeitstag:
    return Arbeitstag(
        tenant_id=tenant_id, user_id=user_id, tag=tag, schicht_start=None, schicht_ende=None,
        pausen=[], brutto_sek=0, pausen_sek=0, netto_sek=0, netto_gerundet_sek=0,
        rundung_typ="5_min", soll_stunden=soll, saldierung_typ=typ, quelle="manuell",
    )


def _build_plan_eintraege(
    tenant_id: Optional[UUID], admin_id: Optional[UUID],
    kolonnen: Sequence[Kolonne], auftraege: Sequence[Auftrag], today: date,
) -> List[PlanEintrag]:
    if not kolonnen or not auftraege:
        return []
    monday = today - timedelta(days=today.weekday())
    week_specs = (
        (-4, "abgeschlossen", "Rohbau Erdgeschoss"), (-3, "abgeschlossen", "Deckenbetonage"),
        (-2, "abgeschlossen", "Schalungsarbeiten"), (-1, "abgeschlossen", "Mauerwerk Obergeschoss"),
        (0, "bestaetigt", "Laufender Bauabschnitt"), (1, "freigegeben", "Ausbau & Bewehrung"),
        (2, "vorgemerkt", "Fassaden- & Dachvorbereitung"), (3, "entwurf", "Folgegewerk Planung"),
    )
    entries: List[PlanEintrag] = []
    for week_off, status, phase in week_specs:
        base_mon = monday + timedelta(weeks=week_off)
        for day_off in (0, 2):
            tag = base_mon + timedelta(days=day_off)
            for k_idx, kol in enumerate(kolonnen[:2]):
                auftrag = auftraege[0] if k_idx == 0 else auftraege[-1]
                entries.append(PlanEintrag(
                    tenant_id=tenant_id, titel=f"{auftrag.name} — {phase}",
                    start=datetime.combine(tag, time(7, 0), tzinfo=BERLIN_TZ),
                    ende=datetime.combine(tag, time(16, 0), tzinfo=BERLIN_TZ),
                    status=status, auftrag_id=auftrag.id, kolonne_id=kol.id,
                    include_saturdays=False, include_sundays=False, include_holidays=False,
                    notiz=f"Demo-Einsatzplan KW {tag.isocalendar().week}", created_by=admin_id,
                ))
    return entries


async def seed_jahres_daten(
    db: AsyncSession, *, tenant: Tenant, employees: List[Mitarbeiter], kolonnen: Sequence[Kolonne],
    auftraege: Sequence[Auftrag], recent_days: Optional[Sequence[date]] = None,
    recent_arbeitstage: Optional[Sequence[Arbeitstag]] = None, today: date,
) -> Dict[str, int]:
    """Befuellt 12 Monate realistische Bau-Zeitdaten, Konten & Abschluesse."""
    stamping = [e for e in employees if e.erfasst_eigene_zeit] if employees else []
    if not stamping:
        return {k: 0 for k in ("jahres_arbeitstage", "jahres_zeiteintraege", "arbeitszeitkonten",
                               "monatsabschluesse", "jahres_antraege", "plan_eintraege")}

    admin = employees[0]
    tim = employees[5] if len(employees) > 5 else admin
    plan = build_jahres_plan(today, recent_days=recent_days, num_stamping=len(stamping))
    kol_nord_id = kolonnen[0].id if kolonnen else None
    auftrag_nord = auftraege[0] if auftraege else None
    auftrag_sued = auftraege[-1] if auftraege else None

    zeiteintraege: List[Zeiteintrag] = []
    arbeitstage: List[Arbeitstag] = []
    emp_index_by_obj = {id(emp): idx for idx, emp in enumerate(stamping)}
    agg_soll: Dict[Tuple[int, date], Decimal] = {}
    agg_netto_sek: Dict[Tuple[int, date], int] = {}
    agg_urlaub: Dict[Tuple[int, date], Decimal] = {}
    agg_krank: Dict[Tuple[int, date], Decimal] = {}

    def _acc(emp_idx: int, tag: date, soll: Decimal, netto_sek: int, typ: str) -> None:
        key = (emp_idx, date(tag.year, tag.month, 1))
        agg_soll[key] = agg_soll.get(key, Decimal("0.00")) + soll
        agg_netto_sek[key] = agg_netto_sek.get(key, 0) + netto_sek
        if typ == "urlaub":
            agg_urlaub[key] = agg_urlaub.get(key, Decimal("0.00")) + soll
        elif typ == "krank":
            agg_krank[key] = agg_krank.get(key, Decimal("0.00")) + soll

    for at in recent_arbeitstage or ():
        if at.user_id is None:
            continue
        emp_idx = next((i for i, e in enumerate(stamping) if e.id == at.user_id), None)
        if emp_idx is not None:
            _acc(emp_idx, at.tag, at.soll_stunden, at.netto_gerundet_sek, at.saldierung_typ)

    antraege: List[Antrag] = []
    for ab in plan.absences:
        emp = stamping[ab.emp_idx]
        is_krank = ab.typ == "krank"
        antraege.append(Antrag(
            tenant_id=tenant.id, user_id=emp.id, genehmigt_von=None if is_krank else admin.id,
            typ=ab.typ, von_datum=ab.von_datum, bis_datum=ab.bis_datum,
            dauer_stunden=Decimal(len(ab.tage) * 8).quantize(Decimal("0.01")), grund=ab.grund, status=ab.status,
            genehmigt_am=None if is_krank else datetime.combine(ab.von_datum - timedelta(days=7), time(10, 0), tzinfo=timezone.utc),
        ))
        sald = "urlaub" if ab.typ == "urlaub" else ("krank" if ab.typ in ("krank", "krank_ohne_lfz") else "frei")
        for d in ab.tage:
            arbeitstage.append(_empty_arbeitstag(tenant.id, emp.id, d, Decimal("8.00"), sald))
            _acc(ab.emp_idx, d, Decimal("8.00"), 0, sald)

    recent_set = set(recent_days or ())
    for h_day in plan.holidays:
        if h_day.weekday() < 5 and h_day not in recent_set:
            for emp in stamping:
                arbeitstage.append(_empty_arbeitstag(tenant.id, emp.id, h_day, Decimal("0.00"), "feiertag"))

    for sh in plan.shifts:
        emp = stamping[sh.emp_idx]
        auftrag = auftrag_nord if (emp.kolonne_id == kol_nord_id or emp.kolonne_id is None) else auftrag_sued
        aid = auftrag.id if auftrag else None
        if sh.has_storno:
            bad_id = _det_uuid(f"storno-{sh.emp_idx}-{sh.tag.isoformat()}")
            bad_ts = sh.start_dt - timedelta(minutes=15)
            zeiteintraege.append(Zeiteintrag(
                id=bad_id, tenant_id=tenant.id, user_id=emp.id, auftrag_id=aid, kolonne_id=emp.kolonne_id,
                typ="kommen", timestamp=bad_ts, timestamp_gerundet=bad_ts, herkunft="stempel", is_storniert=True,
                storniert_am=sh.start_dt + timedelta(hours=1), storniert_von=admin.id, storno_grund=sh.storno_grund,
                occurred_at_utc=bad_ts.astimezone(timezone.utc), server_received_at_utc=bad_ts.astimezone(timezone.utc),
            ))
            kommen_entry = Zeiteintrag(
                id=_det_uuid(f"korr-{sh.emp_idx}-{sh.tag.isoformat()}"), tenant_id=tenant.id, user_id=emp.id,
                auftrag_id=aid, kolonne_id=emp.kolonne_id, typ="kommen", timestamp=sh.start_dt,
                timestamp_gerundet=sh.start_dt, herkunft="korrektur", korrektur_von_id=bad_id,
                erstellt_von_user_id=admin.id, herkunft_grund="GoBD-Korrekturbuchung nach Storno", is_storniert=False,
                occurred_at_utc=sh.start_dt.astimezone(timezone.utc), server_received_at_utc=sh.start_dt.astimezone(timezone.utc),
            )
        else:
            kommen_entry = Zeiteintrag(
                tenant_id=tenant.id, user_id=emp.id, auftrag_id=aid, kolonne_id=emp.kolonne_id,
                typ="kommen", timestamp=sh.start_dt, timestamp_gerundet=sh.start_dt, notiz=sh.notiz, herkunft="stempel",
                occurred_at_utc=sh.start_dt.astimezone(timezone.utc), server_received_at_utc=sh.start_dt.astimezone(timezone.utc),
            )
        zeiteintraege.extend([
            kommen_entry,
            Zeiteintrag(tenant_id=tenant.id, user_id=emp.id, auftrag_id=aid, kolonne_id=emp.kolonne_id, typ="pause_start", timestamp=sh.pause_start_dt, timestamp_gerundet=sh.pause_start_dt, herkunft="stempel"),
            Zeiteintrag(tenant_id=tenant.id, user_id=emp.id, auftrag_id=aid, kolonne_id=emp.kolonne_id, typ="pause_ende", timestamp=sh.pause_end_dt, timestamp_gerundet=sh.pause_end_dt, herkunft="stempel"),
            Zeiteintrag(tenant_id=tenant.id, user_id=emp.id, auftrag_id=aid, kolonne_id=emp.kolonne_id, typ="gehen", timestamp=sh.end_dt, timestamp_gerundet=sh.end_dt, notiz=sh.notiz, herkunft="stempel"),
        ])
        arbeitstage.append(Arbeitstag(
            tenant_id=tenant.id, user_id=emp.id, tag=sh.tag, schicht_start=sh.start_dt, schicht_ende=sh.end_dt,
            pausen=[{"start": sh.pause_start_dt.isoformat(), "ende": sh.pause_end_dt.isoformat()}],
            brutto_sek=sh.brutto_sek, pausen_sek=sh.pause_min * 60, netto_sek=sh.netto_sek,
            netto_gerundet_sek=sh.netto_sek, rundung_typ="5_min", soll_stunden=sh.soll_stunden,
            saldierung_typ="arbeit", quelle="stempel",
        ))
        _acc(sh.emp_idx, sh.tag, sh.soll_stunden, sh.netto_sek, "arbeit")

    konten: List[Arbeitszeitkonto] = []
    abschluesse: List[Monatsabschluss] = []
    vormonat_start = plan.closed_months[-1]
    for emp in stamping:
        e_idx = emp_index_by_obj[id(emp)]
        for m_start in plan.month_starts:
            key = (e_idx, m_start)
            soll = agg_soll.get(key, Decimal("0.00")).quantize(Decimal("0.01"))
            urlaub = agg_urlaub.get(key, Decimal("0.00")).quantize(Decimal("0.01"))
            krank = agg_krank.get(key, Decimal("0.00")).quantize(Decimal("0.01"))
            ist = (Decimal(agg_netto_sek.get(key, 0)) / Decimal(3600) + urlaub + krank).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            konten.append(Arbeitszeitkonto(
                tenant_id=tenant.id, user_id=emp.id, monat=m_start,
                soll_stunden=soll, ist_stunden=ist, urlaub_stunden=urlaub, krank_stunden=krank,
            ))
        for m_start in plan.closed_months:
            if emp is tim and m_start == vormonat_start:
                continue
            next_m = (m_start + timedelta(days=32)).replace(day=1)
            close_dt = datetime.combine(next_m + timedelta(days=3), time(15, 0), tzinfo=timezone.utc)
            abschluesse.append(Monatsabschluss(
                tenant_id=tenant.id, user_id=emp.id, jahr=m_start.year, monat=m_start.month, stufe="lohn",
                freigabe_am=close_dt - timedelta(days=2), freigabe_kommentar="Monatliche Stundenfreigabe durch Mitarbeiter",
                geprueft_am=close_dt - timedelta(days=1), geprueft_von=admin.id,
                blocker_snapshot={"offene_schichten": 0, "offene_korrekturen": 0, "offene_antraege": 0},
                arbzg_verstoesse_bestaetigt=True, festgeschrieben_am=close_dt, festgeschrieben_von=admin.id,
            ))

    plan_eintraege = _build_plan_eintraege(tenant.id, admin.id, kolonnen, auftraege, today)
    for batch in (antraege, arbeitstage, zeiteintraege, konten, abschluesse, plan_eintraege):
        db.add_all(batch)

    if settings.DEMO_MODE and settings.ENVIRONMENT != "production":
        await db.execute(text("SET LOCAL app.erlaube_historischen_stempel = 'on'"))
    await db.flush()
    if settings.DEMO_MODE and settings.ENVIRONMENT != "production":
        await db.execute(text("SET LOCAL app.erlaube_historischen_stempel = 'off'"))

    return {
        "jahres_arbeitstage": len(arbeitstage), "jahres_zeiteintraege": len(zeiteintraege),
        "arbeitszeitkonten": len(konten), "monatsabschluesse": len(abschluesse),
        "jahres_antraege": len(antraege), "plan_eintraege": len(plan_eintraege),
    }
