"""Seed-Funktion: 2-Jahres-Daten in DB schreiben (Arbeitstage, Zeiteinträge, Zeitbuchungen, Konten)."""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, List, Optional, Sequence, Set, Tuple
from uuid import UUID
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
from app.models.tenant import Tenant
from app.models.zeitbuchung import Zeitbuchung
from app.models.zeiteintrag import Zeiteintrag

from demo_seed_suedwerk.plan_2y import ZweiJahresPlan, _det_uuid

_BERLIN_TZ = ZoneInfo("Europe/Berlin")


def _empty_arbeitstag(
    tenant_id: UUID,
    user_id: UUID,
    tag: date,
    soll: Decimal,
    typ: str,
) -> Arbeitstag:
    return Arbeitstag(
        id=_det_uuid(f"at-empty-{user_id}-{tag.isoformat()}"),
        tenant_id=tenant_id,
        user_id=user_id,
        tag=tag,
        schicht_start=None,
        schicht_ende=None,
        pausen=[],
        brutto_sek=0,
        pausen_sek=0,
        netto_sek=0,
        netto_gerundet_sek=0,
        rundung_typ="5_min",
        soll_stunden=soll,
        saldierung_typ=typ,
        quelle="manuell",
    )


async def seed_suedwerk_jahres_daten_2y(
    db: AsyncSession,
    *,
    tenant: Tenant,
    employees: List[Mitarbeiter],
    kolonnen: Sequence[Kolonne],
    auftraege: Sequence[Auftrag],
    plan: ZweiJahresPlan,
    recent_arbeitstage: Optional[Sequence[Arbeitstag]] = None,
    seen_arbeitstage: Optional[Set[Tuple[UUID, date]]] = None,
    out_zeitbuchungen: Optional[List[Zeitbuchung]] = None,
    today: Optional[date] = None,
) -> Dict[str, int]:
    """Befüllt 2 Jahre: Arbeitstage, Zeiteinträge (5 Kanäle), Zeitbuchungen, Konten & Abschlüsse."""
    stamping = [e for e in employees if e.erfasst_eigene_zeit]
    if not stamping:
        return {
            k: 0
            for k in (
                "jahres_arbeitstage",
                "jahres_zeiteintraege",
                "jahres_zeitbuchungen",
                "arbeitszeitkonten",
                "monatsabschluesse",
                "jahres_antraege",
            )
        }

    admin = next((e for e in employees if e.rolle == "admin"), employees[0])
    tim = next((e for e in employees if e.personalnummer and e.personalnummer.startswith("FUL")), admin)

    kol_to_auftrag: Dict[UUID, Auftrag] = {
        a.kolonne_id: a for a in auftraege if a.kolonne_id is not None and a.typ == "kunde"
    }
    fallback_auftrag = next((a for a in auftraege if a.typ == "kunde"), auftraege[0] if auftraege else None)

    seen_at: Set[Tuple[UUID, date]] = seen_arbeitstage if seen_arbeitstage is not None else set()
    zeiteintraege: List[Zeiteintrag] = []
    zeitbuchungen: List[Zeitbuchung] = []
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
        elif typ in ("krank", "krank_ohne_lfz"):
            agg_krank[key] = agg_krank.get(key, Decimal("0.00")) + soll

    for at in recent_arbeitstage or ():
        if at.user_id is None:
            continue
        seen_at.add((at.user_id, at.tag))
        emp_idx = next((i for i, e in enumerate(stamping) if e.id == at.user_id), None)
        if emp_idx is not None:
            _acc(emp_idx, at.tag, at.soll_stunden, at.netto_gerundet_sek, at.saldierung_typ)

    antraege: List[Antrag] = []
    for ab in plan.absences:
        if ab.emp_idx >= len(stamping):
            continue
        emp = stamping[ab.emp_idx]
        is_krank = ab.typ in ("krank", "krank_ohne_lfz")
        antraege.append(
            Antrag(
                id=_det_uuid(f"antrag-{ab.emp_idx}-{ab.von_datum.isoformat()}"),
                tenant_id=tenant.id,
                user_id=emp.id,
                genehmigt_von=None if is_krank else admin.id,
                typ=ab.typ,
                von_datum=ab.von_datum,
                bis_datum=ab.bis_datum,
                dauer_stunden=Decimal(len(ab.tage) * 8).quantize(Decimal("0.01")),
                grund=ab.grund,
                status=ab.status,
                genehmigt_am=(
                    None
                    if is_krank
                    else datetime.combine(ab.von_datum - timedelta(days=7), time(10, 0), tzinfo=_BERLIN_TZ).astimezone(timezone.utc)
                ),
            )
        )
        sald = "urlaub" if ab.typ == "urlaub" else ("krank" if is_krank else "frei")
        for d in ab.tage:
            if (emp.id, d) not in seen_at:
                seen_at.add((emp.id, d))
                arbeitstage.append(_empty_arbeitstag(tenant.id, emp.id, d, Decimal("8.00"), sald))
                _acc(ab.emp_idx, d, Decimal("8.00"), 0, sald)

    ref_today = today or date.today()
    for h_day in sorted(plan.holidays):
        if h_day >= ref_today:
            continue
        if h_day.weekday() < 5:
            for emp in stamping:
                if (emp.id, h_day) not in seen_at:
                    seen_at.add((emp.id, h_day))
                    arbeitstage.append(_empty_arbeitstag(tenant.id, emp.id, h_day, Decimal("0.00"), "feiertag"))

    def _mk_ze(
        *,
        ze_id: UUID,
        emp: Mitarbeiter,
        aid: Optional[UUID],
        typ: str,
        ts: datetime,
        herkunft: str,
        device_info: str,
        notiz: Optional[str] = None,
        is_storniert: bool = False,
        storniert_am: Optional[datetime] = None,
        storniert_von: Optional[UUID] = None,
        storno_grund: Optional[str] = None,
        korrektur_von_id: Optional[UUID] = None,
        erstellt_von_user_id: Optional[UUID] = None,
        herkunft_grund: Optional[str] = None,
    ) -> Zeiteintrag:
        utc_ts = ts.astimezone(timezone.utc)
        return Zeiteintrag(
            id=ze_id,
            tenant_id=tenant.id,
            user_id=emp.id,
            auftrag_id=aid,
            kolonne_id=emp.kolonne_id,
            typ=typ,
            timestamp=ts,
            timestamp_gerundet=ts,
            notiz=notiz,
            device_info=device_info,
            herkunft=herkunft,
            is_storniert=is_storniert,
            storniert_am=storniert_am,
            storniert_von=storniert_von,
            storno_grund=storno_grund,
            korrektur_von_id=korrektur_von_id,
            erstellt_von_user_id=erstellt_von_user_id,
            herkunft_grund=herkunft_grund,
            occurred_at_utc=utc_ts,
            server_received_at_utc=utc_ts,
            event_timezone="Europe/Berlin",
        )

    for sh in plan.shifts:
        if sh.emp_idx >= len(stamping):
            continue
        emp = stamping[sh.emp_idx]
        if (emp.id, sh.tag) in seen_at:
            continue
        auftrag = kol_to_auftrag.get(emp.kolonne_id) if emp.kolonne_id else None
        if auftrag is None:
            auftrag = auftraege[sh.emp_idx % len(auftraege)] if auftraege else fallback_auftrag
        aid = auftrag.id if auftrag else None

        if sh.has_storno:
            bad_id = _det_uuid(f"storno-{sh.emp_idx}-{sh.tag.isoformat()}")
            bad_ts = sh.start_dt - timedelta(minutes=15)
            zeiteintraege.append(
                _mk_ze(
                    ze_id=bad_id,
                    emp=emp,
                    aid=aid,
                    typ="kommen",
                    ts=bad_ts,
                    herkunft="stempel",
                    device_info=sh.stempeltyp,
                    is_storniert=True,
                    storniert_am=(sh.start_dt + timedelta(hours=1)).astimezone(timezone.utc),
                    storniert_von=admin.id,
                    storno_grund=sh.storno_grund,
                )
            )
            kommen_id = _det_uuid(f"korr-{sh.emp_idx}-{sh.tag.isoformat()}")
            kommen_entry = _mk_ze(
                ze_id=kommen_id,
                emp=emp,
                aid=aid,
                typ="kommen",
                ts=sh.start_dt,
                herkunft="korrektur",
                device_info=sh.stempeltyp,
                korrektur_von_id=bad_id,
                erstellt_von_user_id=admin.id,
                herkunft_grund="GoBD-Korrekturbuchung nach Storno",
            )
        else:
            kommen_id = _det_uuid(f"ze-in-{sh.emp_idx}-{sh.tag.isoformat()}")
            kommen_entry = _mk_ze(
                ze_id=kommen_id,
                emp=emp,
                aid=aid,
                typ="kommen",
                ts=sh.start_dt,
                herkunft="stempel",
                device_info=sh.stempeltyp,
                notiz=sh.notiz,
            )

        zeiteintraege.extend(
            [
                kommen_entry,
                _mk_ze(
                    ze_id=_det_uuid(f"ze-ps-{sh.emp_idx}-{sh.tag.isoformat()}"),
                    emp=emp,
                    aid=aid,
                    typ="pause_start",
                    ts=sh.pause_start_dt,
                    herkunft="stempel",
                    device_info=sh.stempeltyp,
                ),
                _mk_ze(
                    ze_id=_det_uuid(f"ze-pe-{sh.emp_idx}-{sh.tag.isoformat()}"),
                    emp=emp,
                    aid=aid,
                    typ="pause_ende",
                    ts=sh.pause_end_dt,
                    herkunft="stempel",
                    device_info=sh.stempeltyp,
                ),
                _mk_ze(
                    ze_id=_det_uuid(f"ze-out-{sh.emp_idx}-{sh.tag.isoformat()}"),
                    emp=emp,
                    aid=aid,
                    typ="gehen",
                    ts=sh.end_dt,
                    herkunft="stempel",
                    device_info=sh.stempeltyp,
                    notiz=sh.notiz,
                ),
            ]
        )

        # Auftrags-Zeitbuchungen für produktive Baustellen-/Service-Tage
        if aid is not None and (emp.erfassungsmodus in ("multikolonne", "kolonne", "auftragsbezogen") or sh.emp_idx % 2 == 0):
            zb = Zeitbuchung(
                id=_det_uuid(f"zb-{sh.emp_idx}-{sh.tag.isoformat()}"),
                tenant_id=tenant.id,
                user_id=emp.id,
                auftrag_id=aid,
                zeiteintrag_id=kommen_id,
                kolonne_id=emp.kolonne_id,
                start_zeit=sh.start_dt,
                end_zeit=sh.end_dt,
                notiz=sh.notiz or f"Leistung {auftrag.nummer if auftrag else 'Montage'}",
                ist_produktiv=True,
                ist_bezahlt=True,
                is_storniert=False,
            )
            zeitbuchungen.append(zb)

        seen_at.add((emp.id, sh.tag))
        arbeitstage.append(
            Arbeitstag(
                id=_det_uuid(f"at-{sh.emp_idx}-{sh.tag.isoformat()}"),
                tenant_id=tenant.id,
                user_id=emp.id,
                tag=sh.tag,
                schicht_start=sh.start_dt,
                schicht_ende=sh.end_dt,
                pausen=[{"start": sh.pause_start_dt.isoformat(), "ende": sh.pause_end_dt.isoformat()}],
                brutto_sek=sh.brutto_sek,
                pausen_sek=sh.pause_min * 60,
                netto_sek=sh.netto_sek,
                netto_gerundet_sek=sh.netto_sek,
                rundung_typ="5_min",
                soll_stunden=sh.soll_stunden,
                saldierung_typ="arbeit",
                quelle="stempel",
            )
        )
        _acc(sh.emp_idx, sh.tag, sh.soll_stunden, sh.netto_sek, "arbeit")

    konten: List[Arbeitszeitkonto] = []
    for emp in stamping:
        e_idx = emp_index_by_obj[id(emp)]
        for m_start in plan.month_starts:
            key = (e_idx, m_start)
            soll = agg_soll.get(key, Decimal("0.00")).quantize(Decimal("0.01"))
            urlaub = agg_urlaub.get(key, Decimal("0.00")).quantize(Decimal("0.01"))
            krank = agg_krank.get(key, Decimal("0.00")).quantize(Decimal("0.01"))
            ist = (
                Decimal(agg_netto_sek.get(key, 0)) / Decimal(3600) + urlaub + krank
            ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

            konten.append(
                Arbeitszeitkonto(
                    id=_det_uuid(f"konto-{emp.id}-{m_start.isoformat()}"),
                    tenant_id=tenant.id,
                    user_id=emp.id,
                    monat=m_start,
                    soll_stunden=soll,
                    ist_stunden=ist,
                    urlaub_stunden=urlaub,
                    krank_stunden=krank,
                )
            )

    abschluesse: List[Monatsabschluss] = []
    for emp in stamping:
        for m_start in plan.closed_months:
            if emp is tim and plan.closed_months and m_start == plan.closed_months[-1]:
                continue
            next_m = (m_start + timedelta(days=32)).replace(day=1)
            close_dt = datetime.combine(next_m + timedelta(days=3), time(15, 0), tzinfo=timezone.utc)
            abschluesse.append(
                Monatsabschluss(
                    id=_det_uuid(f"abschluss-{emp.id}-{m_start.isoformat()}"),
                    tenant_id=tenant.id,
                    user_id=emp.id,
                    jahr=m_start.year,
                    monat=m_start.month,
                    stufe="lohn",
                    freigabe_am=close_dt - timedelta(days=2),
                    freigabe_kommentar="Monatliche Stundenfreigabe durch Mitarbeiter",
                    geprueft_am=close_dt - timedelta(days=1),
                    geprueft_von=admin.id,
                    blocker_snapshot={"offene_schichten": 0, "offene_korrekturen": 0, "offene_antraege": 0},
                    arbzg_verstoesse_bestaetigt=True,
                    festgeschrieben_am=close_dt,
                    festgeschrieben_von=admin.id,
                )
            )

    chunk_size = 2500
    for batch in (antraege, arbeitstage, zeiteintraege, zeitbuchungen, konten, abschluesse):
        for i in range(0, len(batch), chunk_size):
            db.add_all(batch[i : i + chunk_size])
            if settings.DEMO_MODE and settings.ENVIRONMENT != "production":
                await db.execute(text("SET LOCAL app.erlaube_historischen_stempel = 'on'"))
            await db.flush()
            if settings.DEMO_MODE and settings.ENVIRONMENT != "production":
                await db.execute(text("SET LOCAL app.erlaube_historischen_stempel = 'off'"))

    if out_zeitbuchungen is not None:
        out_zeitbuchungen.extend(zeitbuchungen[:100])

    return {
        "jahres_arbeitstage": len(arbeitstage),
        "jahres_zeiteintraege": len(zeiteintraege),
        "jahres_zeitbuchungen": len(zeitbuchungen),
        "arbeitszeitkonten": len(konten),
        "monatsabschluesse": len(abschluesse),
        "jahres_antraege": len(antraege),
    }
