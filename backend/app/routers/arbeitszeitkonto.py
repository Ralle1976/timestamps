"""
TimeStamps Backend - Arbeitszeitkonto Router (Ist-Abgleich, D1)

Lese-Endpunkte für die Tages-/Monatsabgleichsdaten und der admin-only
Recalc-Trigger. Identity: get_current_user löst JWT-sub zentral auf
(app/core/identity) — current_user.user_id IST bereits mitarbeiter.id.
Admins geben fremde mitarbeiter.id explizit an.
"""
import re
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from app.core.limiter import limiter
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.abteilung_rbac import (
    assert_target_user_access,
    resolve_department_scope,
)
from app.core.auth import (
    ADMIN_ROLES,
    get_current_user,
    get_current_tenant_id,
    require_admin,
    require_lohn_schreiber,
    TokenPayload,
)
from app.core.berechtigungen import resolve_berechtigungen
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.models.arbeitszeitkonto import Arbeitszeitkonto
from app.models.mitarbeiter import Mitarbeiter
from app.models.monatsabschluss import Monatsabschluss
from app.models.wave5 import KontoBewegung
from app.repositories.arbeitstag_repo import ArbeitstagRepo
from app.repositories.audit_repo import AuditRepo
from app.schemas.arbeitszeitkonto import (
    ArbeitszeitkontoBewegungCreateRequest,
    ArbeitszeitkontoMonatSummary,
    ArbeitszeitkontoUebersichtResponse,
    ArbeitstagResponse,
    KontoBewegungResponse,
    KontoBewegungStornoRequest,
    MonatsAbgleichResponse,
    RecalcRequest,
    RecalcResponse,
)
from app.services.arbeitszeitkonto_service import engster_jahresende, ueberstunden_salden_je_jahresende
from app.services.arbzg_erweitert import ArbZGErweitertService
from app.services.audit_history_helper import actor_role_for, record_change_history
from app.services.ist_abgleich_service import IstAbgleichService
import structlog

logger = structlog.get_logger()

router = APIRouter(prefix="/arbeitszeitkonto", tags=["Arbeitszeitkonto"])

_MONAT_PATTERN = re.compile(r"^(\d{4})-(0[1-9]|1[0-2])$")


def _ziel_user_id(
    current_user: TokenPayload, angeforderter_user_id: Optional[uuid.UUID]
) -> uuid.UUID:
    """Löst den Ziel-User auf: ohne user_id die eigenen Daten (current_user
    .user_id ist bereits DB-auflöste mitarbeiter.id), fremde nur als Admin."""
    if angeforderter_user_id is None or angeforderter_user_id == current_user.user_id:
        return current_user.user_id
    mitarbeiter = current_user.mitarbeiter
    if not (mitarbeiter and mitarbeiter.is_active and mitarbeiter.rolle in ADMIN_ROLES):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Fremde Benutzerdaten erfordern Admin-Rechte",
        )
    return angeforderter_user_id


def _parse_monat(monat: str) -> date:
    match = _MONAT_PATTERN.match(monat)
    if not match:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "monat muss das Format YYYY-MM haben (z.B. 2026-01)",
        )
    jahr, monat_zahl = int(match.group(1)), int(match.group(2))
    return date(jahr, monat_zahl, 1)


# =============================================================================
# GET /tage — Tagesaggregate eines Zeitraums
# =============================================================================


@router.get("/tage", response_model=List[ArbeitstagResponse])
@limiter.limit(RATE_LIMITS["history"])
async def get_tage(
    request: Request,
    user_id: Optional[uuid.UUID] = Query(
        None, description="mitarbeiter.id; Default: eigener User"
    ),
    von: date = Query(...),
    bis: date = Query(...),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Tagesaggregate des Ist-Abgleichs; ohne user_id die eigenen Tage.
    Fremde user_id nur als Admin desselben Mandanten."""
    if von > bis:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, "von muss vor oder gleich bis sein"
        )
    ziel = _ziel_user_id(current_user, user_id)
    repo = ArbeitstagRepo(db)
    tage = await repo.list_tage(tenant_id=tenant_id, user_id=ziel, von=von, bis=bis)
    return tage


# =============================================================================
# GET /monat — Soll/Ist/Saldo
# =============================================================================


@router.get("/monat", response_model=MonatsAbgleichResponse)
@limiter.limit(RATE_LIMITS["history"])
async def get_monat(
    request: Request,
    monat: str = Query(..., description="Monat als YYYY-MM"),
    user_id: Optional[uuid.UUID] = Query(None),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Monatssummen (Soll/Ist/Saldo/Urlaub/Krank) aus den arbeitstag-Zeilen.
    Ohne vorherigen Recalc existieren keine Zeilen => ehrliche 404."""
    monats_beginn = _parse_monat(monat)
    ziel = _ziel_user_id(current_user, user_id)

    agg = await ArbeitstagRepo(db).aggregate_monat(
        tenant_id=tenant_id, user_id=ziel, monat=monats_beginn
    )
    if agg is None or agg["tage"] == 0:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            f"Kein Ist-Abgleich für {monat} vorhanden — zuerst /recalc ausführen",
        )
    saldo = (agg["ist_stunden"] - agg["soll_stunden"]).quantize(Decimal("0.01"))
    return MonatsAbgleichResponse(
        monat=monats_beginn,
        user_id=ziel,
        soll_stunden=agg["soll_stunden"],
        ist_stunden=agg["ist_stunden"],
        saldo_stunden=saldo,
        urlaub_stunden=agg["urlaub_stunden"],
        krank_stunden=agg["krank_stunden"],
        tage=agg["tage"],
    )


# =============================================================================
# POST /recalc — Ist-Abgleich neu berechnen (Admin)
# =============================================================================


@router.post("/recalc", response_model=RecalcResponse, status_code=status.HTTP_200_OK)
@limiter.limit(RATE_LIMITS["admin_bulk"])
async def recalc(
    request: Request,
    data: RecalcRequest,
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Berechnet arbeitstag-Tage + arbeitszeitkonto-Fortschritt neu
    (Admin, grund-Pflichtfeld, AuditLog in derselben Transaktion).
    Idempotent: gleiche Stempel => gleiche Ergebnisse."""
    logger.info(
        "ist_abgleich_recalc_request",
        tenant_id=str(tenant_id),
        target_user=str(data.user_id),
        von=str(data.von),
        bis=str(data.bis),
    )

    # FK-Sicherheit: Ziel-Mitarbeiter muss im eigenen Mandant existieren
    exists = await db.execute(
        select(Mitarbeiter.id).where(
            Mitarbeiter.id == data.user_id,
            Mitarbeiter.tenant_id == tenant_id,
        )
    )
    if exists.scalar_one_or_none() is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "Ziel-Mitarbeiter existiert nicht im Mandanten",
        )

    service = IstAbgleichService(db)
    try:
        ergebnis = await service.recalc_bereich(
            tenant_id=tenant_id,
            user_id=data.user_id,
            von=data.von,
            bis=data.bis,
            grund=data.grund,
            ausloeser_user_id=current_user.user_id,
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )

        # ArbZG-Erweiterung (§3 Abs. 2 / §6 / §9 / §11) auf Basis der frisch
        # berechneten Tagesaggregate — WARN-Ebene, Audit in derselben Transaktion.
        # Der Bericht ist additiv: ein Fehler darin darf den Recalc (GoBD-
        # relevanter Schreibvorgang) nicht zurückrollen.
        warnungen: List[str] = []
        hinweise: List[str] = []
        try:
            compliance = await ArbZGErweitertService(db).pruefe_zeitraum(
                tenant_id=tenant_id,
                user_id=data.user_id,
                von=data.von,
                bis=data.bis,
                ausloeser_user_id=current_user.user_id,
                ip_adresse=request.client.host if request.client else None,
                user_agent=request.headers.get("User-Agent"),
            )
            warnungen = compliance["warnungen"]
            hinweise = compliance["hinweise"]
        except Exception:
            logger.error(
                "arbzg_erweitert_check_failed",
                tenant_id=str(tenant_id),
                target_user=str(data.user_id),
            )

        await db.commit()
    except ValueError as e:
        await db.rollback()
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(e))
    except Exception:
        await db.rollback()
        logger.error(
            "ist_abgleich_recalc_failed",
            tenant_id=str(tenant_id),
            target_user=str(data.user_id),
        )
        raise

    logger.info(
        "ist_abgleich_recalc_done",
        tenant_id=str(tenant_id),
        target_user=str(data.user_id),
        tage=ergebnis["tage"],
        warnungen=len(warnungen),
    )
    return RecalcResponse(
        von=ergebnis["von"], bis=ergebnis["bis"],
        tage=ergebnis["tage"], monate=ergebnis["monate"],
        warnungen=warnungen, hinweise=hinweise,
    )


# =============================================================================
# WAVE 5: KUMULATIVE UEBERSICHT & KONTO-BEWEGUNGEN (+/- LEDGER & STORNO)
# =============================================================================


def _bewegung_response(b: KontoBewegung) -> KontoBewegungResponse:
    return KontoBewegungResponse(
        id=b.id,
        tenant_id=b.tenant_id,
        user_id=b.user_id,
        konto_typ=b.konto_typ,  # type: ignore[arg-type]
        vorgangsart=b.vorgangsart,  # type: ignore[arg-type]
        betrag=b.betrag,
        periode_jahr=b.periode_jahr,
        periode_monat=b.periode_monat,
        gueltig_am=b.gueltig_am,
        grund=b.grund,
        storniert_bewegung_id=b.storniert_bewegung_id,
        lohn_export_batch_id=b.lohn_export_batch_id,
        actor_user_id=b.actor_user_id,
        created_at=b.created_at or datetime.now(timezone.utc),
    )


async def _resolve_konto_lese_user_id(
    db: AsyncSession,
    current_user: TokenPayload,
    angeforderter_user_id: Optional[uuid.UUID],
) -> uuid.UUID:
    if angeforderter_user_id is None or angeforderter_user_id == current_user.user_id:
        return current_user.user_id
    actor = current_user.mitarbeiter
    rolle = getattr(actor, "rolle", None) if actor else None
    perms = resolve_berechtigungen(actor)
    if not (
        actor
        and getattr(actor, "is_active", True)
        and (rolle in ("admin", "sachbearbeiter_lohn", "pruefer_readonly") or perms.konten_historie_sehen)
    ):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Fremde Kontodaten erfordern Lohn-/Admin-/Pruefer-Berechtigung",
        )
    scope = await resolve_department_scope(db, current_user)
    if not scope.is_tenant_wide:
        await assert_target_user_access(db, scope, angeforderter_user_id, for_write=False)
    return angeforderter_user_id


async def _require_konto_schreiber(
    current_user: TokenPayload = Depends(get_current_user),
) -> TokenPayload:
    actor = current_user.mitarbeiter
    if actor is None or not getattr(actor, "is_active", True):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Lohn-Admin-Berechtigung erforderlich")
    if getattr(actor, "rolle", None) == "pruefer_readonly":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Read-only role: writes are not permitted")
    if getattr(actor, "rolle", None) in ("admin", "sachbearbeiter_lohn") or resolve_berechtigungen(actor).lohn_auszahlung_buchen:
        return current_user
    return await require_lohn_schreiber(current_user=current_user)


async def _assert_monat_nicht_festgeschrieben(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    user_id: uuid.UUID,
    jahr: int,
    monat: Optional[int],
) -> None:
    if monat is None:
        return
    locked = (
        await db.execute(
            select(Monatsabschluss.id).where(
                Monatsabschluss.tenant_id == tenant_id,
                Monatsabschluss.user_id == user_id,
                Monatsabschluss.jahr == jahr,
                Monatsabschluss.monat == monat,
                Monatsabschluss.stufe == "lohn",
            )
        )
    ).scalar_one_or_none()
    if locked is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail=f"Monat {jahr}-{monat:02d} ist festgeschrieben (CLOSED_GOBD) — Kontobewegung gesperrt",
        )


@router.get("/uebersicht", response_model=ArbeitszeitkontoUebersichtResponse)
@limiter.limit(RATE_LIMITS["history"])
async def get_arbeitszeitkonto_uebersicht(
    request: Request,
    user_id: Optional[uuid.UUID] = Query(None),
    jahr: Optional[int] = Query(None, ge=2000, le=2100),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Kumulativer Ueberstunden-Stand (Monatssalden + Ledger-Bewegungen)."""
    ziel = await _resolve_konto_lese_user_id(db, current_user, user_id)

    azk_stmt = select(Arbeitszeitkonto).where(
        Arbeitszeitkonto.tenant_id == tenant_id,
        Arbeitszeitkonto.user_id == ziel,
    )
    if jahr is not None:
        azk_stmt = azk_stmt.where(Arbeitszeitkonto.monat <= date(jahr, 12, 1))
    azk_rows = (await db.execute(azk_stmt.order_by(Arbeitszeitkonto.monat.asc()))).scalars().all()

    bew_stmt = select(KontoBewegung).where(
        KontoBewegung.tenant_id == tenant_id,
        KontoBewegung.user_id == ziel,
        KontoBewegung.konto_typ == "ueberstunden",
    )
    if jahr is not None:
        bew_stmt = bew_stmt.where(KontoBewegung.periode_jahr <= jahr)
    bew_rows = (
        await db.execute(bew_stmt.order_by(KontoBewegung.gueltig_am.desc(), KontoBewegung.created_at.desc()))
    ).scalars().all()

    soll_ges = sum((Decimal(str(r.soll_stunden)) for r in azk_rows), Decimal("0.00"))
    ist_ges = sum((Decimal(str(r.ist_stunden)) for r in azk_rows), Decimal("0.00"))
    erarbeitet = (ist_ges - soll_ges).quantize(Decimal("0.01"))
    bew_sum = sum((Decimal(str(b.betrag)) for b in bew_rows), Decimal("0.00")).quantize(Decimal("0.01"))
    aktuell = (erarbeitet + bew_sum).quantize(Decimal("0.01"))

    monate_filtered = [
        r for r in azk_rows if jahr is None or r.monat.year == jahr
    ]
    bew_filtered = [
        b for b in bew_rows if jahr is None or b.periode_jahr == jahr
    ]
    return ArbeitszeitkontoUebersichtResponse(
        user_id=ziel,
        jahr=jahr,
        soll_stunden_gesamt=soll_ges.quantize(Decimal("0.01")),
        ist_stunden_gesamt=ist_ges.quantize(Decimal("0.01")),
        erarbeitet_saldo_stunden=erarbeitet,
        bewegungen_summe_stunden=bew_sum,
        aktueller_saldo_stunden=aktuell,
        monate=[
            ArbeitszeitkontoMonatSummary(
                monat=r.monat,
                soll_stunden=Decimal(str(r.soll_stunden)),
                ist_stunden=Decimal(str(r.ist_stunden)),
                saldo_stunden=(Decimal(str(r.ist_stunden)) - Decimal(str(r.soll_stunden))).quantize(Decimal("0.01")),
                urlaub_stunden=Decimal(str(r.urlaub_stunden)),
                krank_stunden=Decimal(str(r.krank_stunden)),
            )
            for r in monate_filtered
        ],
        bewegungen=[_bewegung_response(b) for b in bew_filtered],
    )


@router.get("/bewegungen", response_model=List[KontoBewegungResponse])
@limiter.limit(RATE_LIMITS["history"])
async def list_arbeitszeitkonto_bewegungen(
    request: Request,
    user_id: Optional[uuid.UUID] = Query(None),
    jahr: Optional[int] = Query(None, ge=2000, le=2100),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Listet Ueberstunden-Ledger-Bewegungen eines Mitarbeiters."""
    ziel = await _resolve_konto_lese_user_id(db, current_user, user_id)
    stmt = select(KontoBewegung).where(
        KontoBewegung.tenant_id == tenant_id,
        KontoBewegung.user_id == ziel,
        KontoBewegung.konto_typ == "ueberstunden",
    )
    if jahr is not None:
        stmt = stmt.where(KontoBewegung.periode_jahr == jahr)
    rows = (
        await db.execute(stmt.order_by(KontoBewegung.gueltig_am.desc(), KontoBewegung.created_at.desc()))
    ).scalars().all()
    return [_bewegung_response(b) for b in rows]


@router.post("/bewegungen", response_model=KontoBewegungResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["create"])
async def create_arbeitszeitkonto_bewegung(
    request: Request,
    data: ArbeitszeitkontoBewegungCreateRequest,
    current_user: TokenPayload = Depends(_require_konto_schreiber),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Bucht eine Auszahlung (-) oder Korrektur (+/- Stunden != 0) aufs Ueberstundenkonto."""
    emp_stmt = select(Mitarbeiter).where(
        Mitarbeiter.tenant_id == tenant_id,
        Mitarbeiter.id == data.user_id,
    )
    if data.vorgangsart == "auszahlung":
        emp_stmt = emp_stmt.with_for_update()
    emp = (await db.execute(emp_stmt)).scalar_one_or_none()
    if emp is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Mitarbeiter nicht gefunden")

    scope = await resolve_department_scope(db, current_user)
    if not scope.is_tenant_wide:
        await assert_target_user_access(db, scope, data.user_id, for_write=True)

    eff_jahr = data.periode_jahr or data.gueltig_am.year
    eff_monat = data.periode_monat or data.gueltig_am.month
    await _assert_monat_nicht_festgeschrieben(db, tenant_id, data.user_id, eff_jahr, eff_monat)

    betrag_q = data.betrag.quantize(Decimal("0.01"))
    if data.vorgangsart == "auszahlung":
        salden = await ueberstunden_salden_je_jahresende(db, tenant_id, data.user_id)
        grenz_jahr, grenz_saldo = engster_jahresende(salden, eff_jahr)
        if grenz_saldo <= Decimal("0.00") or grenz_saldo + betrag_q < Decimal("0.00"):
            verfuegbar = max(grenz_saldo, Decimal("0.00")).quantize(Decimal("0.01"))
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=(
                    f"Auszahlung von {str(abs(betrag_q)).replace('.', ',')} Std "
                    f"überschreitet den verfügbaren Überstunden-Saldo "
                    f"({str(verfuegbar).replace('.', ',')} Std, Stand Ende {grenz_jahr})"
                ),
            )

    bewegung = KontoBewegung(
        tenant_id=tenant_id,
        user_id=data.user_id,
        konto_typ="ueberstunden",
        vorgangsart=data.vorgangsart,
        betrag=betrag_q,
        periode_jahr=eff_jahr,
        periode_monat=eff_monat,
        gueltig_am=data.gueltig_am,
        grund=data.grund,
        actor_user_id=current_user.user_id,
    )
    db.add(bewegung)
    await db.flush()

    after = {
        "user_id": str(bewegung.user_id),
        "konto_typ": "ueberstunden",
        "vorgangsart": bewegung.vorgangsart,
        "betrag": str(bewegung.betrag),
        "periode_jahr": bewegung.periode_jahr,
        "periode_monat": bewegung.periode_monat,
        "gueltig_am": bewegung.gueltig_am.isoformat(),
        "grund": bewegung.grund,
    }
    await AuditRepo(db).log(
        tenant_id=tenant_id,
        user_id=current_user.user_id,
        aktion="create_arbeitszeitkonto_bewegung",
        entitaet_typ="konto_bewegung",
        entitaet_id=bewegung.id,
        neuer_wert=after,
        ip_adresse=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent"),
    )
    await record_change_history(
        db,
        tenant_id=tenant_id,
        entity_type="konto_bewegung",
        entity_id=bewegung.id,
        action="CREATE",
        actor_user_id=current_user.user_id,
        actor_role=actor_role_for(current_user),
        reason=data.grund,
        after_dict=after,
    )
    await db.commit()
    return _bewegung_response(bewegung)


@router.post(
    "/bewegungen/{bewegung_id}/storno",
    response_model=KontoBewegungResponse,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit(RATE_LIMITS["create"])
async def storno_arbeitszeitkonto_bewegung(
    request: Request,
    bewegung_id: uuid.UUID,
    data: KontoBewegungStornoRequest,
    current_user: TokenPayload = Depends(_require_konto_schreiber),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """GoBD-Storno einer Ueberstunden-Kontobewegung durch Gegenbuchung (-betrag)."""
    orig = (
        await db.execute(
            select(KontoBewegung).where(
                KontoBewegung.tenant_id == tenant_id,
                KontoBewegung.id == bewegung_id,
                KontoBewegung.konto_typ == "ueberstunden",
            )
        )
    ).scalar_one_or_none()
    if orig is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Kontobewegung nicht gefunden")
    if orig.vorgangsart == "storno":
        raise HTTPException(status.HTTP_409_CONFLICT, "Eine Stornobuchung kann nicht storniert werden")

    bereits = (
        await db.execute(
            select(KontoBewegung.id).where(
                KontoBewegung.tenant_id == tenant_id,
                KontoBewegung.storniert_bewegung_id == orig.id,
            )
        )
    ).scalar_one_or_none()
    if bereits is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Kontobewegung wurde bereits storniert")

    scope = await resolve_department_scope(db, current_user)
    if not scope.is_tenant_wide:
        await assert_target_user_access(db, scope, orig.user_id, for_write=True)

    await _assert_monat_nicht_festgeschrieben(
        db, tenant_id, orig.user_id, orig.periode_jahr, orig.periode_monat
    )

    storno = KontoBewegung(
        tenant_id=tenant_id,
        user_id=orig.user_id,
        konto_typ="ueberstunden",
        vorgangsart="storno",
        betrag=(-Decimal(str(orig.betrag))).quantize(Decimal("0.01")),
        periode_jahr=orig.periode_jahr,
        periode_monat=orig.periode_monat,
        gueltig_am=date.today(),
        grund=data.grund,
        storniert_bewegung_id=orig.id,
        actor_user_id=current_user.user_id,
    )
    db.add(storno)
    await db.flush()

    after = {
        "storniert_bewegung_id": str(orig.id),
        "betrag": str(storno.betrag),
        "grund": storno.grund,
    }
    await AuditRepo(db).log(
        tenant_id=tenant_id,
        user_id=current_user.user_id,
        aktion="storno_arbeitszeitkonto_bewegung",
        entitaet_typ="konto_bewegung",
        entitaet_id=storno.id,
        neuer_wert=after,
        ip_adresse=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent"),
    )
    await record_change_history(
        db,
        tenant_id=tenant_id,
        entity_type="konto_bewegung",
        entity_id=storno.id,
        action="STORNO",
        actor_user_id=current_user.user_id,
        actor_role=actor_role_for(current_user),
        reason=data.grund,
        after_dict=after,
    )
    await db.commit()
    return _bewegung_response(storno)
