"""Hilfsfunktionen fuer Betriebsstatistik: Plan-SOLL (Einsatz + Schicht) & Rueckstellungen."""
from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any, Dict, List, Optional, Sequence, Tuple
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.einsatz import Einsatz
from app.models.schichtplan import (
    SchichtDefinition,
    SchichtGruppe,
    SchichtZuordnung,
    SchichtZyklus,
)
from app.models.urlaubskonto import Urlaubskonto
from app.models.wave5 import KontoBewegung
from app.services.schichtzyklus_engine import baue_zyklus
from app.services.urlaubskonto_service import konto_stand


def schicht_dauer_stunden(sd: Optional[SchichtDefinition], datum: date) -> float:
    """Netto-Arbeitszeit einer Schichtdefinition in Stunden."""
    if sd is None:
        return 0.0
    start_dt = datetime.combine(datum, sd.start_zeit)
    end_dt = datetime.combine(datum, sd.ende_zeit)
    if end_dt <= start_dt:
        end_dt += timedelta(days=1)
    brutto_min = (end_dt - start_dt).total_seconds() / 60.0
    unbez_min = float(getattr(sd, "kurzpausen_unbezahlt_min", 0) or 0)
    return round(max(0.0, (brutto_min - unbez_min) / 60.0), 4)


async def berechne_plan_soll(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    mitarbeiter: Sequence[Any],
    von: date,
    bis: date,
) -> Dict[str, Any]:
    """Loest Plan-SOLL aus Einsatz (Einplanung) und Schichtplan (Zuordnung/Zyklus) auf."""
    user_ids = [m.id for m in mitarbeiter]
    if not user_ids or bis < von:
        return {
            "user_month": {},
            "user_total": {},
            "einsatz_gesamt": 0.0,
            "schicht_gesamt": 0.0,
            "plan_gesamt": 0.0,
        }

    einsaetze = list(
        (
            await db.execute(
                select(Einsatz).where(
                    Einsatz.tenant_id == tenant_id,
                    Einsatz.is_storniert.is_(False),
                    Einsatz.status != "abgesagt",
                    Einsatz.mitarbeiter_id.in_(user_ids),
                    Einsatz.datum >= von,
                    Einsatz.datum <= bis,
                )
            )
        )
        .scalars()
        .all()
    )
    einsatz_by_ud: Dict[Tuple[UUID, date], float] = {}
    for e in einsaetze:
        if e.mitarbeiter_id is None:
            continue
        key = (e.mitarbeiter_id, e.datum)
        einsatz_by_ud[key] = einsatz_by_ud.get(key, 0.0) + float(e.slot_stunden)

    defs = list(
        (await db.execute(select(SchichtDefinition).where(SchichtDefinition.tenant_id == tenant_id))).scalars().all()
    )
    def_by_id = {d.id: d for d in defs}
    def_by_code = {d.code: d for d in defs if d.ist_aktiv}
    zyklen_raw = list(
        (await db.execute(select(SchichtZyklus).where(SchichtZyklus.tenant_id == tenant_id))).scalars().all()
    )
    zyklus_by_id = {}
    for z in zyklen_raw:
        try:
            zyklus_by_id[z.id] = (z, baue_zyklus(z.muster, z.zyklus_startdatum))
        except Exception:
            continue

    gruppen = list(
        (
            await db.execute(
                select(SchichtGruppe).where(
                    SchichtGruppe.tenant_id == tenant_id,
                    SchichtGruppe.ist_aktiv.is_(True),
                )
            )
        )
        .scalars()
        .all()
    )
    gruppe_by_kolonne = {g.kolonne_id: g for g in gruppen if g.kolonne_id is not None}

    zuordnungen = list(
        (
            await db.execute(
                select(SchichtZuordnung).where(
                    SchichtZuordnung.tenant_id == tenant_id,
                    SchichtZuordnung.is_storniert.is_(False),
                    SchichtZuordnung.user_id.in_(user_ids),
                    SchichtZuordnung.datum >= von,
                    SchichtZuordnung.datum <= bis,
                )
            )
        )
        .scalars()
        .all()
    )
    zuord_by_ud = {(z.user_id, z.datum): z for z in zuordnungen}

    user_month: Dict[Tuple[UUID, str], Dict[str, float]] = {}
    user_total: Dict[UUID, Dict[str, float]] = {
        m.id: {"plan": 0.0, "einsatz": 0.0, "schicht": 0.0} for m in mitarbeiter
    }
    tot_ein = tot_sch = tot_plan = 0.0

    for m in mitarbeiter:
        gruppe = gruppe_by_kolonne.get(getattr(m, "kolonne_id", None))
        zyklus_pair = zyklus_by_id.get(gruppe.zyklus_id) if gruppe else None
        tag = von
        while tag <= bis:
            ein_h = einsatz_by_ud.get((m.id, tag), 0.0)
            sch_h = 0.0
            if (m.id, tag) in zuord_by_ud:
                z = zuord_by_ud[(m.id, tag)]
                sch_h = schicht_dauer_stunden(def_by_id.get(z.schicht_definition_id), tag) if z.schicht_definition_id else 0.0
            elif zyklus_pair is not None and gruppe is not None:
                z_orm, z_eng = zyklus_pair
                if tag >= z_orm.zyklus_startdatum:
                    code = z_eng.code_fuer_datum(tag, gruppe.gruppen_offset)
                    if code and code != "FREI" and code in def_by_code:
                        sch_h = schicht_dauer_stunden(def_by_code[code], tag)

            plan_h = ein_h if ein_h > 0 else sch_h
            mk = tag.strftime("%Y-%m")
            um = user_month.setdefault((m.id, mk), {"plan": 0.0, "einsatz": 0.0, "schicht": 0.0})
            um["einsatz"] += ein_h
            um["schicht"] += sch_h
            um["plan"] += plan_h

            ut = user_total[m.id]
            ut["einsatz"] += ein_h
            ut["schicht"] += sch_h
            ut["plan"] += plan_h
            tot_ein += ein_h
            tot_sch += sch_h
            tot_plan += plan_h
            tag += timedelta(days=1)

    return {
        "user_month": user_month,
        "user_total": user_total,
        "einsatz_gesamt": round(tot_ein, 2),
        "schicht_gesamt": round(tot_sch, 2),
        "plan_gesamt": round(tot_plan, 2),
    }


async def lade_konten_rueckstellungen(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    user_ids: Sequence[UUID],
    bis: date,
) -> Dict[str, Any]:
    """Laedt KontoBewegungen (Ueberstunden) und Urlaubskonto-Resttage bis zum Stichtag."""
    if not user_ids:
        return {"ueberstunden_korrektur": {}, "urlaub_rest_tage": {}}

    bewegungen = list(
        (
            await db.execute(
                select(KontoBewegung).where(
                    KontoBewegung.tenant_id == tenant_id,
                    KontoBewegung.user_id.in_(list(user_ids)),
                    KontoBewegung.konto_typ == "ueberstunden",
                    KontoBewegung.gueltig_am <= bis,
                )
            )
        )
        .scalars()
        .all()
    )
    korrekturen: Dict[UUID, Decimal] = {}
    for kb in bewegungen:
        korrekturen[kb.user_id] = korrekturen.get(kb.user_id, Decimal("0.00")) + Decimal(str(kb.betrag))

    konten = list(
        (
            await db.execute(
                select(Urlaubskonto).where(
                    Urlaubskonto.tenant_id == tenant_id,
                    Urlaubskonto.user_id.in_(list(user_ids)),
                    Urlaubskonto.jahr == bis.year,
                )
            )
        )
        .scalars()
        .all()
    )
    urlaub_rest: Dict[UUID, float] = {}
    for k in konten:
        stand = await konto_stand(db, tenant_id, k, stichtag=bis)
        urlaub_rest[k.user_id] = round(float(stand.get("verbleibend_tage", 0.0)), 1)

    return {"ueberstunden_korrektur": korrekturen, "urlaub_rest_tage": urlaub_rest}
