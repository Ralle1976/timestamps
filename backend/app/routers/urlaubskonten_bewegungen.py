"""
TimeStamps Backend - Urlaubskonto-Ledger (MS 12 / Wave 5)

GoBD-Ledger auf dem Urlaubskonto: +/- Tage (Auszahlung, Korrektur, Uebertrag,
Verfall) und Storno per Gegenbuchung. Eigener Router mit demselben Prefix wie
urlaubskonten.py (Muster: antraege / antraege_gegenvorschlag). Also serves the
balance of an account for the account tab of the employee drawer (#108),
behind the read gate of the ledger.
"""
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.abteilung_rbac import (
    assert_target_user_access,
    resolve_department_scope,
)
from app.models.mitarbeiter import Mitarbeiter
from app.models.monatsabschluss import Monatsabschluss
from app.models.wave5 import KontoBewegung

from app.core.auth import (
    TokenPayload,
    get_current_tenant_id,
    get_current_user,
    require_lohn_schreiber,
)
from app.core.berechtigungen import resolve_berechtigungen
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.repositories.audit_repo import AuditRepo
from app.schemas.arbeitszeitkonto import (
    KontoBewegungResponse,
    KontoBewegungStornoRequest,
)
from app.schemas.urlaubskonto import KontoStandDetails, UrlaubskontoBewegungCreateRequest
from app.services.audit_history_helper import actor_role_for, record_change_history
from app.services.urlaubskonto_service import (
    konto_holen,
    konto_stand,
)

router = APIRouter(prefix="/urlaubskonten", tags=["Urlaubskonten"])


# =============================================================================
# URLAUBSKONTO LEDGER BEWEGUNGEN (+/- TAGE & STORNO)
# =============================================================================


def _urlaub_bewegung_response(b: KontoBewegung) -> KontoBewegungResponse:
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


async def _require_urlaub_bewegung_schreiber(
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


async def _lese_ziel(
    db: AsyncSession,
    current_user: TokenPayload,
    user_id: Optional[uuid.UUID],
    was: str,
) -> uuid.UUID:
    """Whose account is read: the own one always, somebody else's only for
    payroll, admin and auditor within their scope (#123). `was` names the
    thing read in the message (plural)."""
    if user_id is None or user_id == current_user.user_id:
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
            f"Fremde {was} erfordern Lohn-/Admin-/Pruefer-Berechtigung",
        )
    scope = await resolve_department_scope(db, current_user)
    if not scope.is_tenant_wide:
        await assert_target_user_access(db, scope, user_id, for_write=False)
    return user_id


@router.get("/stand", response_model=KontoStandDetails)
@limiter.limit(RATE_LIMITS["history"])
async def get_urlaubskonto_stand(
    request: Request,
    user_id: Optional[uuid.UUID] = Query(None),
    jahr: Optional[int] = Query(None, ge=2000, le=2100),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Balance of a vacation account (pro-rated entitlement, carry-over, expiry,
    used, remaining) for the account tab of the employee drawer (#108). Balance
    only: the account record itself stays admin-only (#123). No account -> 404."""
    ziel = await _lese_ziel(db, current_user, user_id, "Urlaubskontostände")
    konto = await konto_holen(db, tenant_id, ziel, jahr or date.today().year)
    if konto is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "Kein Urlaubskonto für dieses Jahr vorhanden",
        )
    return KontoStandDetails(**await konto_stand(db, tenant_id, konto))


@router.get("/bewegungen", response_model=List[KontoBewegungResponse])
@limiter.limit(RATE_LIMITS["history"])
async def list_urlaub_bewegungen(
    request: Request,
    user_id: Optional[uuid.UUID] = Query(None),
    jahr: Optional[int] = Query(None, ge=2000, le=2100),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Listet Urlaubskonto-Ledger-Bewegungen eines Mitarbeiters."""
    ziel = await _lese_ziel(db, current_user, user_id, "Urlaubsbewegungen")

    stmt = select(KontoBewegung).where(
        KontoBewegung.tenant_id == tenant_id,
        KontoBewegung.user_id == ziel,
        KontoBewegung.konto_typ == "urlaub",
    )
    if jahr is not None:
        stmt = stmt.where(KontoBewegung.periode_jahr == jahr)
    rows = (
        await db.execute(stmt.order_by(KontoBewegung.gueltig_am.desc(), KontoBewegung.created_at.desc()))
    ).scalars().all()
    return [_urlaub_bewegung_response(b) for b in rows]


@router.post("/bewegungen", response_model=KontoBewegungResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["create"])
async def create_urlaub_bewegung(
    request: Request,
    data: UrlaubskontoBewegungCreateRequest,
    current_user: TokenPayload = Depends(_require_urlaub_bewegung_schreiber),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Bucht Auszahlung (-), Korrektur (+/-), Uebertrag (+) oder Verfall (-) aufs Urlaubskonto."""
    emp_stmt = select(Mitarbeiter).where(
        Mitarbeiter.tenant_id == tenant_id,
        Mitarbeiter.id == data.user_id,
    )
    if data.vorgangsart in ("auszahlung", "verfall"):
        emp_stmt = emp_stmt.with_for_update()
    emp = (await db.execute(emp_stmt)).scalar_one_or_none()
    if emp is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Mitarbeiter nicht gefunden")

    scope = await resolve_department_scope(db, current_user)
    if not scope.is_tenant_wide:
        await assert_target_user_access(db, scope, data.user_id, for_write=True)

    # Periode wird nun vom Schema auf gueltig_am gezwungen; die Lohn-Sperre pruft
    # den Monat des Gültigkeitsdatums und lasst sich nicht durch eine abweichende
    # Periode umgehen (#271).
    eff_jahr = data.gueltig_am.year
    eff_monat = data.gueltig_am.month
    locked = (
        await db.execute(
            select(Monatsabschluss.id).where(
                Monatsabschluss.tenant_id == tenant_id,
                Monatsabschluss.user_id == data.user_id,
                Monatsabschluss.jahr == eff_jahr,
                Monatsabschluss.monat == eff_monat,
                Monatsabschluss.stufe == "lohn",
            )
        )
    ).scalar_one_or_none()
    if locked is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail=f"Monat {eff_jahr}-{eff_monat:02d} ist festgeschrieben (CLOSED_GOBD)",
        )

    konto = await konto_holen(db, tenant_id, data.user_id, eff_jahr)
    if konto is None:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Kein Urlaubskonto für dieses Jahr ({eff_jahr}) vorhanden. Bitte zuerst ein Urlaubskonto anlegen.",
        )

    # Das Schema garantiert max. 2 Nachkommastellen (sonst 422); ein weiteres
    # quantize hier waere stilles Runden und ist daher verboten.
    betrag_q = data.betrag
    if data.vorgangsart in ("auszahlung", "verfall"):
        # Das Gueltigkeitsdatum ist waehlbar: ein zurueckliegendes Datum darf den heute
        # bereits verfallenen Uebertrag nicht wieder verfuegbar machen.
        stand = await konto_stand(db, tenant_id, konto, stichtag=max(data.gueltig_am, date.today()))
        verbleibend = Decimal(str(stand["verbleibend_tage"])).quantize(Decimal("0.01"))
        if verbleibend <= Decimal("0.00") or verbleibend + betrag_q < Decimal("0.00"):
            verfuegbar = max(verbleibend, Decimal("0.00")).quantize(Decimal("0.01"))
            vorgang = "Auszahlung" if data.vorgangsart == "auszahlung" else "Verfall"
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=(
                    f"{vorgang} von {str(abs(betrag_q)).replace('.', ',')} Tagen "
                    f"überschreitet den verfügbaren Urlaubs-Saldo "
                    f"({str(verfuegbar).replace('.', ',')} Tage)"
                ),
            )

    bewegung = KontoBewegung(
        tenant_id=tenant_id,
        user_id=data.user_id,
        konto_typ="urlaub",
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
        "konto_typ": "urlaub",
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
        aktion="create_urlaub_bewegung",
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
    return _urlaub_bewegung_response(bewegung)


@router.post(
    "/bewegungen/{bewegung_id}/storno",
    response_model=KontoBewegungResponse,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit(RATE_LIMITS["create"])
async def storno_urlaub_bewegung(
    request: Request,
    bewegung_id: uuid.UUID,
    data: KontoBewegungStornoRequest,
    current_user: TokenPayload = Depends(_require_urlaub_bewegung_schreiber),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """GoBD-Storno einer Urlaubskonto-Bewegung durch Gegenbuchung (-betrag)."""
    orig = (
        await db.execute(
            select(KontoBewegung).where(
                KontoBewegung.tenant_id == tenant_id,
                KontoBewegung.id == bewegung_id,
                KontoBewegung.konto_typ == "urlaub",
            )
        )
    ).scalar_one_or_none()
    if orig is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Urlaubskonto-Bewegung nicht gefunden")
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
        raise HTTPException(status.HTTP_409_CONFLICT, "Bewegung wurde bereits storniert")

    scope = await resolve_department_scope(db, current_user)
    if not scope.is_tenant_wide:
        await assert_target_user_access(db, scope, orig.user_id, for_write=True)

    if orig.periode_monat is not None:
        locked = (
            await db.execute(
                select(Monatsabschluss.id).where(
                    Monatsabschluss.tenant_id == tenant_id,
                    Monatsabschluss.user_id == orig.user_id,
                    Monatsabschluss.jahr == orig.periode_jahr,
                    Monatsabschluss.monat == orig.periode_monat,
                    Monatsabschluss.stufe == "lohn",
                )
            )
        ).scalar_one_or_none()
        if locked is not None:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                detail=f"Monat {orig.periode_jahr}-{orig.periode_monat:02d} ist festgeschrieben (CLOSED_GOBD)",
            )

    storno = KontoBewegung(
        tenant_id=tenant_id,
        user_id=orig.user_id,
        konto_typ="urlaub",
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
        aktion="storno_urlaub_bewegung",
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
    return _urlaub_bewegung_response(storno)
