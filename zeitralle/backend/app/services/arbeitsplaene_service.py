"""Service layer for Bidirectional Workplans API (Wave 4 / Wave 3C Split)."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional
from uuid import UUID, uuid4

from fastapi import HTTPException, status
from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.abteilung_rbac import assert_department_access, is_within_department_scope, load_user_kolonne_ids, resolve_department_scope
from app.models.antrag import Antrag
from app.models.arbeitszeitkalender import WOCHENTAGE, Arbeitszeitkalender, Feiertag
from app.models.audit_change_history import AuditChangeHistory
from app.models.auftrag import Auftrag
from app.models.kolonne import Kolonne
from app.models.mitarbeiter import Mitarbeiter
from app.models.planung_eintrag import PlanEintrag
from app.models.ressource import Ressource
from app.models.zeitmodell import MitarbeiterZeitmodell, Zeitmodell
from app.repositories.audit_repo import AuditRepo
from app.repositories.planung_eintrag_repo import PlanEintragRepo
from app.repositories.planung_ressource_repo import PlanungRessourceRepo
from app.repositories.schichtplan_repo import SchichtplanRepo
from app.schemas.planung_eintrag import PlanStatus
from app.services.zeitmodell_service import tages_soll
from app.utils.schichtpaarung import lokales_datum

_SYNC_ALLOWED_ROLES = frozenset({"admin", "disponent"})


def validate_date_range(von_datum: date, bis_datum: date) -> None:
    if von_datum > bis_datum:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "von_datum muss <= bis_datum sein")
    if (bis_datum - von_datum).days > 366:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Maximaler Zeitraum ist 366 Tage")


def slot_hours(start: datetime, ende: datetime) -> Decimal:
    return (Decimal(str(max((ende - start).total_seconds(), 0.0))) / Decimal("3600")).quantize(Decimal("0.01"))


def serialize_slot(eintrag: PlanEintrag) -> Dict[str, Any]:
    return {
        "id": str(eintrag.id), "titel": eintrag.titel, "start": eintrag.start.isoformat(), "ende": eintrag.ende.isoformat(),
        "status": eintrag.status, "auftrag_id": str(eintrag.auftrag_id) if eintrag.auftrag_id else None,
        "auftrag_name": eintrag.auftrag.name if getattr(eintrag, "auftrag", None) else None,
        "kolonne_id": str(eintrag.kolonne_id) if eintrag.kolonne_id else None, "notiz": eintrag.notiz,
        "ausnahme_grund": eintrag.ausnahme_grund, "stunden": str(slot_hours(eintrag.start, eintrag.ende)),
    }


def iso_utc(dt: datetime) -> str:
    return dt.replace(tzinfo=timezone.utc).isoformat() if dt.tzinfo is None else dt.astimezone(timezone.utc).isoformat()


def slot_snapshot(eintrag: PlanEintrag) -> Dict[str, Any]:
    return {
        "titel": eintrag.titel, "start": iso_utc(eintrag.start), "ende": iso_utc(eintrag.ende), "status": eintrag.status,
        "auftrag_id": str(eintrag.auftrag_id) if eintrag.auftrag_id else None,
        "kolonne_id": str(eintrag.kolonne_id) if eintrag.kolonne_id else None,
        "notiz": eintrag.notiz, "ausnahme_grund": eintrag.ausnahme_grund,
    }


async def load_mitarbeiter_or_404(db: AsyncSession, tenant_id: UUID, mitarbeiter_id: UUID) -> Mitarbeiter:
    res = await db.execute(select(Mitarbeiter).where(Mitarbeiter.tenant_id == tenant_id, Mitarbeiter.id == mitarbeiter_id))
    emp = res.scalar_one_or_none()
    if emp is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Mitarbeiter nicht gefunden")
    return emp


async def ensure_mitarbeiter_ressource(db: AsyncSession, tenant_id: UUID, mitarbeiter_id: UUID) -> Ressource:
    vorhandene = await PlanungRessourceRepo(db).list_for_mitarbeiter(tenant_id=tenant_id, mitarbeiter_id=mitarbeiter_id)
    if vorhandene:
        return vorhandene[0]
    res = Ressource(tenant_id=tenant_id, typ="mitarbeiter", mitarbeiter_id=mitarbeiter_id, ist_aktiv=True)
    db.add(res)
    await db.flush()
    return res


async def validate_refs(db: AsyncSession, tenant_id: UUID, auftrag_id: Optional[UUID], kolonne_id: Optional[UUID]) -> None:
    if auftrag_id is not None:
        res = await db.execute(select(Auftrag.id).where(Auftrag.tenant_id == tenant_id, Auftrag.id == auftrag_id))
        if res.scalar_one_or_none() is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Auftrag nicht gefunden")
    if kolonne_id is not None:
        res = await db.execute(select(Kolonne.id).where(Kolonne.tenant_id == tenant_id, Kolonne.id == kolonne_id))
        if res.scalar_one_or_none() is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Kolonne nicht gefunden")


async def load_approved_absences(db: AsyncSession, tenant_id: UUID, user_id: UUID, von_datum: date, bis_datum: date) -> List[Antrag]:
    stmt = select(Antrag).where(
        Antrag.tenant_id == tenant_id, Antrag.user_id == user_id,
        Antrag.von_datum <= bis_datum, Antrag.bis_datum >= von_datum,
        or_(Antrag.status == "genehmigt", and_(Antrag.typ.in_(("krank", "krank_ohne_lfz")), Antrag.status.in_(("genehmigt", "angezeigt")))),
    ).order_by(Antrag.von_datum)
    return list((await db.execute(stmt)).scalars().all())


async def compute_daily_targets(db: AsyncSession, *, tenant_id: UUID, mitarbeiter_id: UUID, von_datum: date, bis_datum: date) -> Dict[date, Decimal]:
    mz_rows = list((await db.execute(
        select(MitarbeiterZeitmodell, Zeitmodell).join(Zeitmodell, MitarbeiterZeitmodell.zeitmodell_id == Zeitmodell.id).where(
            MitarbeiterZeitmodell.tenant_id == tenant_id, MitarbeiterZeitmodell.mitarbeiter_id == mitarbeiter_id,
            Zeitmodell.tenant_id == tenant_id, Zeitmodell.is_active.is_(True),
            MitarbeiterZeitmodell.gueltig_von <= bis_datum,
            or_(MitarbeiterZeitmodell.gueltig_bis.is_(None), MitarbeiterZeitmodell.gueltig_bis >= von_datum),
        ).order_by(MitarbeiterZeitmodell.gueltig_von.desc())
    )).all())
    kalender = (await db.execute(select(Arbeitszeitkalender).where(Arbeitszeitkalender.tenant_id == tenant_id).order_by(Arbeitszeitkalender.gueltig_ab.desc()).limit(1))).scalar_one_or_none()
    feiertage = set((await db.execute(select(Feiertag.datum).where(Feiertag.tenant_id == tenant_id, Feiertag.datum >= von_datum, Feiertag.datum <= bis_datum))).scalars().all())
    targets, cursor = {}, von_datum
    while cursor <= bis_datum:
        matched_model = next((zm for mz, zm in mz_rows if mz.gueltig_von <= cursor and (mz.gueltig_bis is None or mz.gueltig_bis >= cursor)), None)
        if matched_model is not None:
            targets[cursor] = tages_soll(matched_model.typ, matched_model.konfiguration, cursor)
        elif kalender is not None:
            targets[cursor] = Decimal("0.00") if (cursor in feiertage or WOCHENTAGE[cursor.weekday()] not in kalender.arbeitstage_liste) else Decimal(kalender.tages_soll).quantize(Decimal("0.01"))
        else:
            targets[cursor] = Decimal("0.00")
        cursor += timedelta(days=1)
    return targets


def detect_slot_conflicts(*, slots: List[Any], existing: List[PlanEintrag], absences: List[Antrag]) -> List[Dict[str, Any]]:
    conflicts: List[Dict[str, Any]] = []
    updating_ids = {getattr(s, "id", None) for s in slots if getattr(s, "id", None) is not None}
    for idx, slot in enumerate(slots):
        slot_id = getattr(slot, "id", None)
        for ex in existing:
            if ex.id in updating_ids or ex.id == slot_id or ex.status == "entfallen":
                continue
            if slot.start < ex.ende and slot.ende > ex.start:
                conflicts.append({"typ": "doppelt_gebucht", "grad": "blockiert", "meldung": f"Überschneidung mit bestehendem Termin '{ex.titel}'", "eintrag_id": str(ex.id), "von": ex.start.isoformat(), "bis": ex.ende.isoformat()})
        for j in range(idx + 1, len(slots)):
            other = slots[j]
            if slot.start < other.ende and slot.ende > other.start:
                conflicts.append({"typ": "doppelt_gebucht", "grad": "blockiert", "meldung": f"Überschneidung im Batch zwischen '{slot.titel}' und '{other.titel}'", "von": slot.start.isoformat(), "bis": slot.ende.isoformat()})
        slot_von, slot_bis = lokales_datum(slot.start), lokales_datum(slot.ende - timedelta(microseconds=1))
        for ab in absences:
            if ab.von_datum <= slot_bis and ab.bis_datum >= slot_von:
                conflicts.append({"typ": "abwesenheit", "grad": "blockiert", "meldung": "Mitarbeiter ist im geplanten Zeitraum abwesend", "datum": ab.von_datum.isoformat()})
    return conflicts


async def build_mitarbeiter_arbeitsplan(
    db: AsyncSession, *, current_user, tenant_id: UUID, mitarbeiter_id: UUID, von_datum: date, bis_datum: date
) -> Dict[str, Any]:
    validate_date_range(von_datum, bis_datum)
    target = await load_mitarbeiter_or_404(db, tenant_id, mitarbeiter_id)
    target_kolonnen = await load_user_kolonne_ids(db, tenant_id=tenant_id, user_id=target.id, primary_kolonne_id=target.kolonne_id)
    scope = await resolve_department_scope(db, current_user)
    assert_department_access(scope, target_abteilung=target.abteilung, target_kolonne_id=target.kolonne_id, target_user_id=target.id, target_kolonne_ids=target_kolonnen, for_write=False)

    ressourcen = await PlanungRessourceRepo(db).list_for_mitarbeiter(tenant_id=tenant_id, mitarbeiter_id=mitarbeiter_id)
    eintraege = await PlanEintragRepo(db).list_in_fenster(tenant_id=tenant_id, von=von_datum, bis=bis_datum, ressource_id=ressourcen[0].id) if ressourcen else []
    schicht_repo = SchichtplanRepo(db)
    zuordnungen = await schicht_repo.list_zuordnungen_fuer_user(tenant_id=tenant_id, user_id=mitarbeiter_id, von=von_datum, bis=bis_datum)
    definitionen = {d.id: d for d in await schicht_repo.list_definitionen(tenant_id=tenant_id)}
    schicht_by_day = {z.datum: definitionen.get(z.schicht_definition_id) for z in zuordnungen}
    soll_by_day = await compute_daily_targets(db, tenant_id=tenant_id, mitarbeiter_id=mitarbeiter_id, von_datum=von_datum, bis_datum=bis_datum)
    abwesenheiten = await load_approved_absences(db, tenant_id=tenant_id, user_id=mitarbeiter_id, von_datum=von_datum, bis_datum=bis_datum)

    planned_by_day: Dict[date, Decimal] = {}
    for e in eintraege:
        d = lokales_datum(e.start)
        planned_by_day[d] = planned_by_day.get(d, Decimal("0.00")) + slot_hours(e.start, e.ende)

    tage, gesamt_soll, gesamt_geplant = [], Decimal("0.00"), Decimal("0.00")
    cursor = von_datum
    while cursor <= bis_datum:
        s_def = schicht_by_day.get(cursor)
        day_soll = soll_by_day.get(cursor, Decimal("0.00"))
        if s_def is not None:
            start_dt = datetime.combine(cursor, s_def.start_zeit)
            end_dt = datetime.combine(cursor if s_def.ende_zeit > s_def.start_zeit else cursor + timedelta(days=1), s_def.ende_zeit)
            net_min = max(int((end_dt - start_dt).total_seconds() // 60) - s_def.kurzpausen_unbezahlt_min, 0)
            day_soll = (Decimal(net_min) / Decimal("60")).quantize(Decimal("0.01"))
        day_planned = planned_by_day.get(cursor, Decimal("0.00")).quantize(Decimal("0.01"))
        day_abs = next((a.typ for a in abwesenheiten if a.von_datum <= cursor <= a.bis_datum), None)
        gesamt_soll += day_soll
        gesamt_geplant += day_planned
        tage.append({"datum": cursor.isoformat(), "soll_stunden": str(day_soll), "geplant_stunden": str(day_planned), "schicht_code": s_def.code if s_def is not None else None, "abwesenheit_typ": day_abs})
        cursor += timedelta(days=1)

    return {
        "api_version": "v1", "mitarbeiter_id": str(target.id), "name": target.full_name,
        "personalnummer": target.personalnummer, "abteilung": target.abteilung,
        "kolonne_id": str(target.kolonne_id) if target.kolonne_id else None,
        "von_datum": von_datum.isoformat(), "bis_datum": bis_datum.isoformat(),
        "gesamt_soll_stunden": str(gesamt_soll.quantize(Decimal("0.01"))),
        "gesamt_geplant_stunden": str(gesamt_geplant.quantize(Decimal("0.01"))),
        "tage": tage, "plan_eintraege": [serialize_slot(e) for e in eintraege],
        "abwesenheiten": [{"id": str(a.id), "typ": a.typ, "von_datum": a.von_datum.isoformat(), "bis_datum": a.bis_datum.isoformat(), "dauer_stunden": str(a.dauer_stunden) if a.dauer_stunden is not None else None, "status": a.status} for a in abwesenheiten],
    }


async def build_auftrag_arbeitsplan(
    db: AsyncSession, *, current_user, tenant_id: UUID, auftrag_id: UUID, von_datum: date, bis_datum: date
) -> Dict[str, Any]:
    validate_date_range(von_datum, bis_datum)
    auftrag = (await db.execute(select(Auftrag).where(Auftrag.tenant_id == tenant_id, Auftrag.id == auftrag_id))).scalar_one_or_none()
    if auftrag is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Auftrag nicht gefunden")
    eintraege = await PlanEintragRepo(db).list_in_fenster(tenant_id=tenant_id, von=von_datum, bis=bis_datum, auftrag_id=auftrag_id)
    scope = await resolve_department_scope(db, current_user)
    if not scope.is_tenant_wide:
        allowed = is_within_department_scope(scope, target_kolonne_id=auftrag.kolonne_id, for_write=False)
        if not allowed:
            for e in eintraege:
                if is_within_department_scope(scope, target_kolonne_id=e.kolonne_id, for_write=False):
                    allowed = True
                    break
                for r in e.ressourcen:
                    emp = getattr(r, "mitarbeiter", None)
                    if is_within_department_scope(scope, target_abteilung=getattr(emp, "abteilung", None), target_kolonne_id=getattr(emp, "kolonne_id", None), target_user_id=getattr(r, "mitarbeiter_id", None), for_write=False):
                        allowed = True
                        break
                if allowed:
                    break
        if not allowed:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Zugriff auf Auftragsarbeitsplan außerhalb der eigenen Abteilung/Kolonne nicht erlaubt")

    mitarbeiter_map: Dict[str, Dict[str, Any]] = {}
    gesamt_geplant, slot_list = Decimal("0.00"), []
    for e in eintraege:
        stunden = slot_hours(e.start, e.ende)
        gesamt_geplant += stunden
        slot_emp_ids = []
        for r in e.ressourcen:
            if r.mitarbeiter_id is None:
                continue
            mid_str = str(r.mitarbeiter_id)
            slot_emp_ids.append(mid_str)
            emp = getattr(r, "mitarbeiter", None)
            if mid_str not in mitarbeiter_map:
                mitarbeiter_map[mid_str] = {"mitarbeiter_id": mid_str, "ressource_id": str(r.id), "name": r.anzeigename, "abteilung": getattr(emp, "abteilung", None), "kolonne_id": str(emp.kolonne_id) if getattr(emp, "kolonne_id", None) else None, "geplante_stunden": Decimal("0.00")}
            mitarbeiter_map[mid_str]["geplante_stunden"] += stunden
        slot_data = serialize_slot(e)
        slot_data["mitarbeiter_ids"] = slot_emp_ids
        slot_list.append(slot_data)
    zugewiesen = [{**info, "geplante_stunden": str(info["geplante_stunden"].quantize(Decimal("0.01")))} for info in mitarbeiter_map.values()]
    return {
        "api_version": "v1", "auftrag_id": str(auftrag.id), "name": auftrag.name, "nummer": auftrag.nummer, "status": auftrag.status,
        "kolonne_id": str(auftrag.kolonne_id) if auftrag.kolonne_id else None,
        "start_datum": auftrag.start_datum.isoformat() if auftrag.start_datum else None,
        "ende_datum": auftrag.ende_datum.isoformat() if auftrag.ende_datum else None,
        "von_datum": von_datum.isoformat(), "bis_datum": bis_datum.isoformat(),
        "gesamt_geplant_stunden": str(gesamt_geplant.quantize(Decimal("0.01"))),
        "zugewiesene_mitarbeiter": zugewiesen, "plan_eintraege": slot_list,
    }


async def upsert_mitarbeiter_slots(
    db: AsyncSession, *, current_user, tenant_id: UUID, mitarbeiter_id: UUID, data, ip_adresse: Optional[str], user_agent: Optional[str]
) -> Dict[str, Any]:
    target = await load_mitarbeiter_or_404(db, tenant_id, mitarbeiter_id)
    target_kolonnen = await load_user_kolonne_ids(db, tenant_id=tenant_id, user_id=target.id, primary_kolonne_id=target.kolonne_id)
    scope = await resolve_department_scope(db, current_user)
    assert_department_access(scope, target_abteilung=target.abteilung, target_kolonne_id=target.kolonne_id, target_user_id=target.id, target_kolonne_ids=target_kolonnen, for_write=True)

    for slot in data.eintraege:
        if slot.ende <= slot.start:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "ende muss nach start liegen")
        await validate_refs(db, tenant_id, slot.auftrag_id, slot.kolonne_id)

    ressource = await ensure_mitarbeiter_ressource(db, tenant_id, mitarbeiter_id)
    min_date, max_date = min(lokales_datum(s.start) for s in data.eintraege), max(lokales_datum(s.ende) for s in data.eintraege)
    repo = PlanEintragRepo(db)
    existing = await repo.list_fuer_ressourcen(tenant_id=tenant_id, ressource_ids=[ressource.id], von=min_date, bis=max_date)
    absences = await load_approved_absences(db, tenant_id=tenant_id, user_id=mitarbeiter_id, von_datum=min_date, bis_datum=max_date)
    conflicts = detect_slot_conflicts(slots=data.eintraege, existing=existing, absences=absences)
    if conflicts and not data.force and any(s.status != PlanStatus.ENTWURF for s in data.eintraege):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail={"message": "Planungskonflikt erkannt", "konflikte": conflicts})

    angelegt, aktualisiert, saved = 0, 0, []
    for slot in data.eintraege:
        if slot.id is not None:
            eintrag = await repo.get(tenant_id=tenant_id, eintrag_id=slot.id)
            if eintrag is None:
                raise HTTPException(status.HTTP_404_NOT_FOUND, f"PlanEintrag {slot.id} nicht gefunden")
            if not any(r.id == ressource.id or getattr(r, "mitarbeiter_id", None) == mitarbeiter_id for r in (getattr(eintrag, "ressourcen", None) or [])):
                raise HTTPException(status.HTTP_403_FORBIDDEN, f"PlanEintrag {slot.id} gehoert nicht zu Mitarbeiter {mitarbeiter_id}")
            before_json = slot_snapshot(eintrag)
            eintrag.titel, eintrag.start, eintrag.ende = slot.titel, slot.start, slot.ende
            eintrag.status, eintrag.auftrag_id, eintrag.kolonne_id = slot.status.value, slot.auftrag_id, slot.kolonne_id
            eintrag.notiz, eintrag.ausnahme_grund = slot.notiz, slot.ausnahme_grund
            if all(r.id != ressource.id for r in eintrag.ressourcen):
                eintrag.ressourcen = [*eintrag.ressourcen, ressource]
            await db.flush()
            after_json = slot_snapshot(eintrag)
            changed, action = [k for k in after_json if before_json.get(k) != after_json.get(k)], "update"
            aktualisiert += 1
        else:
            before_json = None
            eintrag = await repo.add(tenant_id=tenant_id, titel=slot.titel, start=slot.start, ende=slot.ende, ressourcen=[ressource], status=slot.status.value, auftrag_id=slot.auftrag_id, kolonne_id=slot.kolonne_id, notiz=slot.notiz, ausnahme_grund=slot.ausnahme_grund, created_by=current_user.user_id)
            after_json = slot_snapshot(eintrag)
            changed, action = list(after_json.keys()), "create"
            angelegt += 1
        db.add(AuditChangeHistory(id=uuid4(), tenant_id=tenant_id, entity_type="plan_eintrag", entity_id=str(eintrag.id), action=action, actor_user_id=current_user.user_id, actor_role=scope.role, reason=data.grund, before_json=before_json, after_json=after_json, changed_fields=changed))
        saved.append(eintrag)

    await AuditRepo(db).log(tenant_id=tenant_id, user_id=current_user.user_id, aktion="arbeitsplan_upsert", entitaet_typ="mitarbeiter", entitaet_id=mitarbeiter_id, neuer_wert={"angelegt": angelegt, "aktualisiert": aktualisiert, "force": data.force}, ip_adresse=ip_adresse, user_agent=user_agent)
    await db.commit()
    return {"api_version": "v1", "mitarbeiter_id": str(mitarbeiter_id), "angelegt": angelegt, "aktualisiert": aktualisiert, "eintraege": [serialize_slot(e) for e in saved], "konflikte": conflicts}


async def upsert_auftrag_slot(
    db: AsyncSession, *, current_user, tenant_id: UUID, auftrag_id: UUID, data, ip_adresse: Optional[str], user_agent: Optional[str]
) -> Dict[str, Any]:
    if data.ende <= data.start:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "ende muss nach start liegen")
    await validate_refs(db, tenant_id, auftrag_id, data.kolonne_id)
    scope = await resolve_department_scope(db, current_user)
    mitarbeiter_ids = list(dict.fromkeys(data.mitarbeiter_ids))

    ressourcen: List[Ressource] = []
    all_conflicts: List[Dict[str, Any]] = []
    repo = PlanEintragRepo(db)
    min_date, max_date = lokales_datum(data.start), lokales_datum(data.ende)

    for mid in mitarbeiter_ids:
        target = await load_mitarbeiter_or_404(db, tenant_id, mid)
        target_kolonnen = await load_user_kolonne_ids(db, tenant_id=tenant_id, user_id=target.id, primary_kolonne_id=target.kolonne_id)
        assert_department_access(scope, target_abteilung=target.abteilung, target_kolonne_id=target.kolonne_id, target_user_id=target.id, target_kolonne_ids=target_kolonnen, for_write=True)
        res = await ensure_mitarbeiter_ressource(db, tenant_id, mid)
        ressourcen.append(res)
        existing = await repo.list_fuer_ressourcen(tenant_id=tenant_id, ressource_ids=[res.id], von=min_date, bis=max_date)
        absences = await load_approved_absences(db, tenant_id=tenant_id, user_id=mid, von_datum=min_date, bis_datum=max_date)
        all_conflicts.extend(detect_slot_conflicts(slots=[data], existing=existing, absences=absences))

    if all_conflicts and not data.force and data.status != PlanStatus.ENTWURF:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail={"message": "Planungskonflikt erkannt", "konflikte": all_conflicts})

    eintrag = await repo.add(tenant_id=tenant_id, titel=data.titel, start=data.start, ende=data.ende, ressourcen=ressourcen, status=data.status.value, auftrag_id=auftrag_id, kolonne_id=data.kolonne_id, notiz=data.notiz, created_by=current_user.user_id)
    after_json = slot_snapshot(eintrag)
    db.add(AuditChangeHistory(id=uuid4(), tenant_id=tenant_id, entity_type="plan_eintrag", entity_id=str(eintrag.id), action="create", actor_user_id=current_user.user_id, actor_role=scope.role, reason=data.grund, before_json=None, after_json=after_json, changed_fields=list(after_json.keys())))
    await AuditRepo(db).log(tenant_id=tenant_id, user_id=current_user.user_id, aktion="arbeitsplan_auftrag_upsert", entitaet_typ="auftrag", entitaet_id=auftrag_id, neuer_wert={"eintrag_id": str(eintrag.id), "mitarbeiter_ids": [str(m) for m in mitarbeiter_ids], "force": data.force}, ip_adresse=ip_adresse, user_agent=user_agent)
    await db.commit()
    return {"api_version": "v1", "auftrag_id": str(auftrag_id), "mitarbeiter_ids": [str(m) for m in mitarbeiter_ids], "eintrag": serialize_slot(eintrag), "konflikte": all_conflicts}


async def sync_workplan_items(
    db: AsyncSession, *, current_user, tenant_id: UUID, data, ip_adresse: Optional[str], user_agent: Optional[str]
) -> Dict[str, Any]:
    scope = await resolve_department_scope(db, current_user)
    if scope.role not in _SYNC_ALLOWED_ROLES:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Sync erfordert Admin- oder Disponenten-Berechtigung")
    repo = PlanEintragRepo(db)
    ergebnisse, counts = [], {"angelegt": 0, "aktualisiert": 0, "unveraendert": 0}
    for item in data.eintraege:
        if item.ende <= item.start:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, f"Ungültiges Zeitfenster für extern_id '{item.extern_id}'")
        target = await load_mitarbeiter_or_404(db, tenant_id, item.mitarbeiter_id)
        target_kolonnen = await load_user_kolonne_ids(db, tenant_id=tenant_id, user_id=target.id, primary_kolonne_id=target.kolonne_id)
        assert_department_access(scope, target_abteilung=target.abteilung, target_kolonne_id=target.kolonne_id, target_user_id=target.id, target_kolonne_ids=target_kolonnen, for_write=True)
        await validate_refs(db, tenant_id, item.auftrag_id, item.kolonne_id)
        ressource = await ensure_mitarbeiter_ressource(db, tenant_id, item.mitarbeiter_id)
        marker = f"sync:{data.extern_quelle}:{item.extern_id}"
        existing = (await db.execute(select(PlanEintrag).where(PlanEintrag.tenant_id == tenant_id, PlanEintrag.ausnahme_grund == marker))).scalar_one_or_none()
        if existing is None:
            eintrag = await repo.add(tenant_id=tenant_id, titel=item.titel, start=item.start, ende=item.ende, ressourcen=[ressource], status=item.status.value, auftrag_id=item.auftrag_id, kolonne_id=item.kolonne_id, notiz=item.notiz, ausnahme_grund=marker, created_by=current_user.user_id)
            after_json = slot_snapshot(eintrag)
            db.add(AuditChangeHistory(id=uuid4(), tenant_id=tenant_id, entity_type="plan_eintrag", entity_id=str(eintrag.id), action="sync_create", actor_user_id=current_user.user_id, actor_role=scope.role, reason=marker, before_json=None, after_json=after_json, changed_fields=list(after_json.keys())))
            counts["angelegt"] += 1
            ergebnisse.append({"extern_id": item.extern_id, "status": "angelegt", "eintrag_id": str(eintrag.id)})
            continue
        before_json = slot_snapshot(existing)
        desired = {"titel": item.titel, "start": iso_utc(item.start), "ende": iso_utc(item.ende), "status": item.status.value, "auftrag_id": str(item.auftrag_id) if item.auftrag_id else None, "kolonne_id": str(item.kolonne_id) if item.kolonne_id else None, "notiz": item.notiz, "ausnahme_grund": marker}
        has_ressource = any(r.id == ressource.id for r in existing.ressourcen)
        changed = [k for k in desired if before_json.get(k) != desired.get(k)]
        if not changed and has_ressource:
            counts["unveraendert"] += 1
            ergebnisse.append({"extern_id": item.extern_id, "status": "unveraendert", "eintrag_id": str(existing.id)})
            continue
        existing.titel, existing.start, existing.ende, existing.status = item.titel, item.start, item.ende, item.status.value
        existing.auftrag_id, existing.kolonne_id, existing.notiz = item.auftrag_id, item.kolonne_id, item.notiz
        if not has_ressource:
            existing.ressourcen = [*existing.ressourcen, ressource]
        await db.flush()
        db.add(AuditChangeHistory(id=uuid4(), tenant_id=tenant_id, entity_type="plan_eintrag", entity_id=str(existing.id), action="sync_update", actor_user_id=current_user.user_id, actor_role=scope.role, reason=marker, before_json=before_json, after_json=slot_snapshot(existing), changed_fields=changed or ["ressourcen"]))
        counts["aktualisiert"] += 1
        ergebnisse.append({"extern_id": item.extern_id, "status": "aktualisiert", "eintrag_id": str(existing.id)})

    await AuditRepo(db).log(tenant_id=tenant_id, user_id=current_user.user_id, aktion="arbeitsplan_sync", entitaet_typ="plan_eintrag", entitaet_id=current_user.user_id, neuer_wert={"extern_quelle": data.extern_quelle, **counts}, ip_adresse=ip_adresse, user_agent=user_agent)
    await db.commit()
    return {"api_version": "v1", "extern_quelle": data.extern_quelle, "anzahl": counts, "ergebnisse": ergebnisse}
