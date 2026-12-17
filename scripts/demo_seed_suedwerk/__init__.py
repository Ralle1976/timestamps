"""SüdWerk 2-Jahres-Demo-Paket (2025–2026): Planer 2.0, Schichtplan, 2Y Zeitdaten, EFZG & Bautagebuch."""
from __future__ import annotations

from datetime import date
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.auftrag import Auftrag
from app.models.kolonne import Kolonne
from app.models.mitarbeiter import Mitarbeiter
from app.models.qualifikation import Qualifikation
from app.models.tenant import Tenant
from app.models.zeitbuchung import Zeitbuchung

from demo_seed_suedwerk.abwesenheiten import seed_suedwerk_abwesenheiten_und_saetze
from demo_seed_suedwerk.auftraege import seed_suedwerk_auftraege, seed_suedwerk_qualifikationen
from demo_seed_suedwerk.bautagebuch import seed_suedwerk_bautagebuch_und_merkmale
from demo_seed_suedwerk.feiertage_nrw import month_starts_range, nrw_holidays
from demo_seed_suedwerk.gobd_audit import seed_gobd_audit
from demo_seed_suedwerk.langzeitkrank import (
    STANDARD_FAELLE,
    LangzeitkrankFall,
    collect_langzeitkrank_blocked_days,
    seed_langzeitkrank,
)
from demo_seed_suedwerk.mitarbeiter import ABTEILUNGEN, seed_suedwerk_mitarbeiter
from demo_seed_suedwerk.plan_2y import (
    PlannedAbsence,
    PlannedShift,
    ZweiJahresPlan,
    build_zweijahres_plan,
)
from demo_seed_suedwerk.planer_2y import seed_suedwerk_planer_2y
from demo_seed_suedwerk.schichtplan import seed_suedwerk_schichtplan
from demo_seed_suedwerk.seed_2y import seed_suedwerk_jahres_daten_2y
from demo_seed_suedwerk.soll_ist_konflikte import seed_soll_ist_konflikte
from demo_seed_suedwerk.stempeltypen import get_stempeltyp_fuer_mitarbeiter, verteilen_stempeltypen
from demo_seed_suedwerk.ueberstunden_ampel import seed_ueberstunden_ampel
from demo_seed_suedwerk.zeitmodelle import seed_zeitmodelle


async def seed_suedwerk_fachdaten(
    db: AsyncSession,
    *,
    tenant: Tenant,
    employees: List[Mitarbeiter],
    kolonnen: Sequence[Kolonne],
    qualifikationen: Sequence[Qualifikation],
    auftraege: Sequence[Auftrag],
    today: Optional[date] = None,
    start_date: date = date(2025, 1, 1),
    end_date: date = date(2026, 12, 31),
) -> Dict[str, Any]:
    """Erzeugt vollständige SüdWerk 2-Jahres-Fachdaten inkl. Planer 2.0, Schichtplan & Bautagebuch."""
    today = today or date.today()
    zusammenfassung: Dict[str, Any] = {}

    # 1. Abwesenheitsarten, NRW-Feiertage, Urlaubskonten 2025/2026 & Tarifsätze
    abw_res = await seed_suedwerk_abwesenheiten_und_saetze(
        db, tenant=tenant, employees=employees, today=today
    )
    zusammenfassung.update(abw_res)

    # 2. Zeitmodelle & Mitarbeiter-Zuordnung (105 MA)
    _, zm_res = await seed_zeitmodelle(db, tenant=tenant, employees=employees)
    zusammenfassung.update(zm_res)

    # 3. Schichtplan (SchichtDefinition, SchichtZyklus, SchichtGruppe -> kolonne_id, SchichtZuordnung)
    sp_res = await seed_suedwerk_schichtplan(
        db, tenant=tenant, employees=employees, kolonnen=kolonnen, today=today
    )
    zusammenfassung.update(sp_res)

    # 4. Planer 2.0 (Ressourcen, PlanSerien, Phasen/Meilensteine, PlanEintraege, Einsätze, Maschinenzeit)
    p2_res = await seed_suedwerk_planer_2y(
        db, tenant=tenant, employees=employees, kolonnen=kolonnen, auftraege=auftraege, today=today
    )
    zusammenfassung.update({f"planer2_{k}": v for k, v in p2_res.items()})

    # 5. Deterministischer 2-Jahres-Plan (unter Aussparung der 3 >42d EFZG-Fälle)
    lz_faelle = list(STANDARD_FAELLE)
    blocked_days = collect_langzeitkrank_blocked_days(lz_faelle)
    stamping = [e for e in employees if e.erfasst_eigene_zeit]
    plan = build_zweijahres_plan(
        today,
        start_date=start_date,
        end_date=end_date,
        recent_days=None,
        num_stamping=len(stamping),
        extra_blocked_days=blocked_days,
    )

    seen_arbeitstage: Set[Tuple[UUID, date]] = set()
    sample_zeitbuchungen: List[Zeitbuchung] = []

    # 6. Historische Zeiteinträge, Zeitbuchungen, Arbeitstage, Zeitkonten & Monatsabschlüsse
    jd2 = await seed_suedwerk_jahres_daten_2y(
        db,
        tenant=tenant,
        employees=employees,
        kolonnen=kolonnen,
        auftraege=auftraege,
        plan=plan,
        recent_arbeitstage=None,
        seen_arbeitstage=seen_arbeitstage,
        out_zeitbuchungen=sample_zeitbuchungen,
        today=today,
    )
    zusammenfassung.update({f"2y_{k}": v for k, v in jd2.items()})

    # 7. Langzeitkrank-Fälle (3x >42 Tage EFZG-Aussteuerung)
    lz = await seed_langzeitkrank(
        db,
        tenant=tenant,
        employees=employees,
        plan=plan,
        faelle=lz_faelle,
        seen_arbeitstage=seen_arbeitstage,
        today=today,
    )
    zusammenfassung.update({f"langzeitkrank_{k}": v for k, v in lz.items()})

    # 8. Stempeltyp-Verteilung (5 Kanäle)
    stempeltyp_verteilung = {
        "web": 0.30,
        "mobile_pwa": 0.25,
        "kiosk_terminal": 0.20,
        "offline_sync": 0.15,
        "kolonnen_sammel": 0.10,
    }
    verteilen_stempeltypen(employees, stempeltyp_verteilung)
    zusammenfassung["stempeltypen_verteilung"] = stempeltyp_verteilung

    # 9. Überstunden-Ampel, GoBD-Audit/DATEV/Stundenzettel, Soll/Ist-Konflikte & Bautagebuch
    amp = await seed_ueberstunden_ampel(db, tenant=tenant, employees=employees, plan=plan)
    zusammenfassung.update({f"ampel_{k}": v for k, v in amp.items()})

    gobd = await seed_gobd_audit(db, tenant=tenant, employees=employees, plan=plan, auftraege=auftraege)
    zusammenfassung.update({f"gobd_{k}": v for k, v in gobd.items()})

    konflikte = await seed_soll_ist_konflikte(
        db, tenant=tenant, employees=employees, auftraege=auftraege, plan=plan
    )
    zusammenfassung.update({f"konflikt_{k}": v for k, v in konflikte.items()})

    btb = await seed_suedwerk_bautagebuch_und_merkmale(
        db,
        tenant=tenant,
        employees=employees,
        auftraege=auftraege,
        zeitbuchungen=sample_zeitbuchungen,
        today=today,
    )
    zusammenfassung.update(btb)

    return zusammenfassung


__all__ = [
    "ABTEILUNGEN",
    "LangzeitkrankFall",
    "PlannedAbsence",
    "PlannedShift",
    "STANDARD_FAELLE",
    "ZweiJahresPlan",
    "build_zweijahres_plan",
    "get_stempeltyp_fuer_mitarbeiter",
    "month_starts_range",
    "nrw_holidays",
    "seed_gobd_audit",
    "seed_langzeitkrank",
    "seed_soll_ist_konflikte",
    "seed_suedwerk_abwesenheiten_und_saetze",
    "seed_suedwerk_auftraege",
    "seed_suedwerk_bautagebuch_und_merkmale",
    "seed_suedwerk_fachdaten",
    "seed_suedwerk_jahres_daten_2y",
    "seed_suedwerk_mitarbeiter",
    "seed_suedwerk_planer_2y",
    "seed_suedwerk_qualifikationen",
    "seed_suedwerk_schichtplan",
    "seed_ueberstunden_ampel",
    "seed_zeitmodelle",
    "verteilen_stempeltypen",
]
