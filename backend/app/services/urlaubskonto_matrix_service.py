"""Zeitachsen-Matrix fuer Urlaub & Fehlzeiten (Mitarbeiter x Tage).

Liefert alle relevanten Mitarbeiter im Rollen-Scope, deren Abwesenheiten
(genehmigt, angezeigt, offen) klassifiziert nach den 5 Hauptgruppen inkl.
Lohn-Wertung, Betriebsferien, Feiertage sowie tagesgenaue Team-Kollisionen.
"""
from datetime import date, timedelta
from typing import Dict, List, Optional, Set
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.abteilung_rbac import (
    load_scoped_user_ids,
    resolve_department_scope,
)
from app.core.auth import TokenPayload
from app.models.antrag import Antrag
from app.models.kolonne import Kolonne
from app.models.kolonne_mitglied import KolonneMitglied
from app.models.mitarbeiter import Mitarbeiter
from app.models.urlaubskonto import Urlaubskonto
from app.repositories.arbeitszeitkalender_repo import ArbeitszeitkalenderRepo
from app.services.abwesenheits_klassifikation import MASKIERT_INFO, klassifiziere_fehlzeit
from app.services.abwesenheitskatalog_service import betriebsferien_lesen
from app.services.urlaubskonto_service import konto_stand

MAX_MATRIX_TAGE = 62


async def _erlaubte_kolonnen_ids(
    db: AsyncSession, tenant_id: UUID, user_id: UUID
) -> Set[UUID]:
    ids: Set[UUID] = set()
    rows = (
        await db.execute(
            select(Kolonne.id).where(
                Kolonne.tenant_id == tenant_id,
                Kolonne.kolonnenfuehrer_id == user_id,
            )
        )
    ).scalars().all()
    ids.update(rows)
    mitglieder = (
        await db.execute(
            select(KolonneMitglied.kolonne_id).where(
                KolonneMitglied.tenant_id == tenant_id,
                KolonneMitglied.user_id == user_id,
                or_(KolonneMitglied.gueltig_von.is_(None), KolonneMitglied.gueltig_von <= date.today()),
                or_(KolonneMitglied.gueltig_bis.is_(None), KolonneMitglied.gueltig_bis >= date.today()),
            )
        )
    ).scalars().all()
    ids.update(mitglieder)
    # Also include the employee's direct kolonne_id
    eigene = (
        await db.execute(
            select(Mitarbeiter.kolonne_id).where(
                Mitarbeiter.tenant_id == tenant_id,
                Mitarbeiter.id == user_id,
            )
        )
    ).scalar_one_or_none()
    if eigene is not None:
        ids.add(eigene)
    return ids


async def lade_abwesenheits_matrix(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    current_user: TokenPayload,
    von: date,
    bis: date,
    kolonne_id: Optional[UUID] = None,
) -> dict:
    """Erstellt die horizontale Mitarbeiter-Zeitachsen-Matrix fuer [von, bis]."""
    if bis < von:
        raise ValueError("bis liegt vor von")
    if (bis - von).days + 1 > MAX_MATRIX_TAGE:
        raise ValueError(f"Zeitraum ist auf maximal {MAX_MATRIX_TAGE} Tage begrenzt")

    scope = await resolve_department_scope(db, current_user)
    rolle = scope.role
    is_admin = rolle == "admin"
    is_tenant_wide_hr = scope.is_tenant_wide
    is_manager = not scope.is_tenant_wide and not scope.is_self_only

    kolonnen_rows = (
        await db.execute(
            select(Kolonne)
            .where(Kolonne.tenant_id == tenant_id, Kolonne.is_active == True)  # noqa: E712
            .order_by(Kolonne.name)
        )
    ).scalars().all()
    kolonne_name_map: Dict[UUID, str] = {k.id: k.name for k in kolonnen_rows}

    ma_query = select(Mitarbeiter).where(
        Mitarbeiter.tenant_id == tenant_id,
        Mitarbeiter.is_active == True,  # noqa: E712
    )
    if is_tenant_wide_hr:
        if kolonne_id is not None:
            ma_query = ma_query.where(Mitarbeiter.kolonne_id == kolonne_id)
    elif is_manager:
        erlaubt_users = await load_scoped_user_ids(db, scope)
        erlaubt_kols = await _erlaubte_kolonnen_ids(db, tenant_id, current_user.user_id)
        if kolonne_id is not None:
            if kolonne_id not in erlaubt_kols and not any(
                k.id == kolonne_id for k in kolonnen_rows
            ):
                raise PermissionError("Kein Zugriff auf diese Kolonne")
            if erlaubt_users is not None:
                ma_query = ma_query.where(
                    Mitarbeiter.kolonne_id == kolonne_id,
                    Mitarbeiter.id.in_(list(erlaubt_users)),
                )
            else:
                ma_query = ma_query.where(Mitarbeiter.kolonne_id == kolonne_id)
            if kolonne_id not in erlaubt_kols:
                # Require at least department/scoped access to employees in this crew
                dept_hits = (await db.execute(ma_query)).scalars().all()
                if not dept_hits:
                    raise PermissionError("Kein Zugriff auf diese Kolonne")
        elif erlaubt_users:
            ma_query = ma_query.where(Mitarbeiter.id.in_(list(erlaubt_users)))
        else:
            ma_query = ma_query.where(Mitarbeiter.id == current_user.user_id)
    else:
        # Mitarbeiter sieht sich + Kolonnenkollegen fuer Kollisionsplanung (DSGVO-maskiert)
        eigene_kols = await _erlaubte_kolonnen_ids(db, tenant_id, current_user.user_id)
        if kolonne_id is not None and kolonne_id not in eigene_kols:
            raise PermissionError("Kein Zugriff auf diese Kolonne")
        if kolonne_id is not None:
            ma_query = ma_query.where(Mitarbeiter.kolonne_id == kolonne_id)
        elif eigene_kols:
            ma_query = ma_query.where(
                or_(
                    Mitarbeiter.id == current_user.user_id,
                    Mitarbeiter.kolonne_id.in_(list(eigene_kols)),
                )
            )
        else:
            ma_query = ma_query.where(Mitarbeiter.id == current_user.user_id)

    mitarbeiter_liste = list(
        (await db.execute(ma_query.order_by(Mitarbeiter.name, Mitarbeiter.id))).scalars().all()
    )
    user_ids = [m.id for m in mitarbeiter_liste]

    # Urlaubskonten fuer das Jahr des Zeitraums laden (fuer Resturlaub + Vertreter)
    konten_rows = (
        await db.execute(
            select(Urlaubskonto).where(
                Urlaubskonto.tenant_id == tenant_id,
                Urlaubskonto.jahr == von.year,
                Urlaubskonto.user_id.in_(user_ids) if user_ids else False,
            )
        )
    ).scalars().all()
    konten_by_user: Dict[UUID, Urlaubskonto] = {k.user_id: k for k in konten_rows}

    rest_by_user: Dict[UUID, Optional[float]] = {}
    for uid, konto in konten_by_user.items():
        if is_admin or (is_tenant_wide_hr and rolle == "sachbearbeiter_lohn") or uid == current_user.user_id:
            stand = await konto_stand(db, tenant_id, konto)
            rest_by_user[uid] = float(stand["verbleibend_tage"])
        else:
            rest_by_user[uid] = None

    # Antraege im Zeitraum (genehmigt, angezeigt, offen — keine abgelehnten/zurueckgezogenen)
    antraege: List[Antrag] = []
    if user_ids:
        antraege = list(
            (
                await db.execute(
                    select(Antrag)
                    .where(
                        Antrag.tenant_id == tenant_id,
                        Antrag.user_id.in_(user_ids),
                        Antrag.status.in_(("genehmigt", "angezeigt", "offen")),
                        Antrag.von_datum <= bis,
                        Antrag.bis_datum >= von,
                    )
                    .order_by(Antrag.von_datum, Antrag.created_at)
                )
            ).scalars().all()
        )

    antraege_by_user: Dict[UUID, List[Antrag]] = {}
    for a in antraege:
        antraege_by_user.setdefault(a.user_id, []).append(a)

    # Feiertage + Betriebsferien
    cal_repo = ArbeitszeitkalenderRepo(db)
    feiertage_rows = await cal_repo.list_feiertage(tenant_id=tenant_id)
    feiertage_out = [
        {
            "datum": f.datum,
            "bezeichnung": f.bezeichnung or "Feiertag",
            "halber_tag": bool(f.halber_tag),
        }
        for f in feiertage_rows
        if von <= f.datum <= bis
    ]

    ferien_rows = await betriebsferien_lesen(db, tenant_id)
    betriebsferien_out = [
        {
            "von_datum": f.von_datum,
            "bis_datum": f.bis_datum,
            "bezeichnung": f.bezeichnung,
        }
        for f in ferien_rows
        if f.von_datum <= bis and f.bis_datum >= von
    ]

    tage: List[date] = [von + timedelta(days=i) for i in range((bis - von).days + 1)]

    # Tagesgenaue Kollisionen berechnen: >=2 Personen aus derselben Kolonne oder Vertreter-Paar
    ma_by_id: Dict[UUID, Mitarbeiter] = {m.id: m for m in mitarbeiter_liste}
    vertreter_paare: Set[tuple[UUID, UUID]] = set()
    for uid, konto in konten_by_user.items():
        if konto.vertreter_id:
            vertreter_paare.add((uid, konto.vertreter_id))
            vertreter_paare.add((konto.vertreter_id, uid))

    kollisionen_out: List[dict] = []
    for tag in tage:
        if tag.weekday() >= 5:
            continue
        abwesend_heute: List[Mitarbeiter] = []
        for m in mitarbeiter_liste:
            if any(a.von_datum <= tag <= a.bis_datum for a in antraege_by_user.get(m.id, [])):
                abwesend_heute.append(m)
        if len(abwesend_heute) < 2:
            continue

        # Gruppieren nach Kolonne (oder 'Allgemein' bei Vertreter-Konflikt)
        by_kol: Dict[Optional[UUID], List[Mitarbeiter]] = {}
        for m in abwesend_heute:
            by_kol.setdefault(m.kolonne_id, []).append(m)

        erfasst_ids: Set[UUID] = set()
        for kid, gruppe in by_kol.items():
            if kid is not None and len(gruppe) >= 2:
                ids_in_group = {m.id for m in gruppe}
                ist_vertreter = any(
                    (a, b) in vertreter_paare
                    for a in ids_in_group
                    for b in ids_in_group
                    if a != b
                )
                kollisionen_out.append({
                    "datum": tag,
                    "kolonne_name": kolonne_name_map.get(kid, "Team"),
                    "anzahl": len(gruppe),
                    "mitarbeiter_ids": [str(m.id) for m in gruppe],
                    "mitarbeiter_namen": [m.name for m in gruppe],
                    "ist_vertreter_konflikt": ist_vertreter,
                })
                erfasst_ids.update(ids_in_group)

        # Reine Vertreter-Kollision ueber Kolonnengrenzen hinweg
        for i, m1 in enumerate(abwesend_heute):
            for m2 in abwesend_heute[i + 1:]:
                if (m1.id, m2.id) in vertreter_paare and not (
                    m1.id in erfasst_ids and m2.id in erfasst_ids
                ):
                    kollisionen_out.append({
                        "datum": tag,
                        "kolonne_name": "Vertreter-Konflikt",
                        "anzahl": 2,
                        "mitarbeiter_ids": [str(m1.id), str(m2.id)],
                        "mitarbeiter_namen": [m1.name, m2.name],
                        "ist_vertreter_konflikt": True,
                    })

    # Zeilen zusammenbauen (DSGVO: fremde Krankmeldungen fuer normale Mitarbeiter neutral maskieren)
    zeilen_out: List[dict] = []
    for m in mitarbeiter_liste:
        eintraege_out: List[dict] = []
        for a in antraege_by_user.get(m.id, []):
            info = klassifiziere_fehlzeit(a.typ)
            maskieren = (
                not is_tenant_wide_hr
                and not is_manager
                and m.id != current_user.user_id
                and info.gruppe in ("krank_lfz", "krank_ohne_lfz")
            )
            eff = MASKIERT_INFO if maskieren else info
            eintraege_out.append({
                "id": str(a.id),
                "typ": eff.typ,
                "kuerzel": eff.kuerzel,
                "gruppe": eff.gruppe,
                "label": eff.label,
                "lohn_wertung": eff.lohn_wertung,
                "bezahlt": eff.bezahlt,
                "status": a.status,
                "von_datum": a.von_datum,
                "bis_datum": a.bis_datum,
                "grund": None if maskieren else a.grund,
            })
        zeilen_out.append({
            "user_id": m.id,
            "name": m.name,
            "personalnummer": m.personalnummer,
            "kolonne_id": m.kolonne_id,
            "kolonne_name": kolonne_name_map.get(m.kolonne_id) if m.kolonne_id else None,
            "urlaub_rest_tage": rest_by_user.get(m.id),
            "eintraege": eintraege_out,
        })

    # Verfuegbare Kolonnen fuer Filter-Dropdown
    sichtbare_kolonnen = (
        [{"id": str(k.id), "name": k.name} for k in kolonnen_rows]
        if is_tenant_wide_hr
        else [
            {"id": str(k.id), "name": k.name}
            for k in kolonnen_rows
            if any(m.kolonne_id == k.id for m in mitarbeiter_liste)
        ]
    )

    return {
        "von": von,
        "bis": bis,
        "tage": tage,
        "kolonnen": sichtbare_kolonnen,
        "betriebsferien": betriebsferien_out,
        "feiertage": feiertage_out,
        "kollisionen": kollisionen_out,
        "zeilen": zeilen_out,
    }
