"""
TimeStamps Backend - Planung: Qualifikationskatalog (MS 9)

/api/v1/planung/qualifikationen - the tenant's tickets, licences and
trainings. Planner only; the code is unique per tenant.
"""
import uuid
from typing import List

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_current_tenant_id, require_planer, TokenPayload
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.models.plan_qualifikation import PlanQualifikation
from app.schemas.planung_ressource import (
    QualifikationIn,
    QualifikationOut,
    QualifikationPatch,
)
from app.routers.planung_common import PLANUNG_FEHLER, als_http_fehler, audit_kontext
from app.services.audit_history_helper import actor_role_for, record_change_history
from app.services.planung_fehler import RegelVerletzt
from app.services.planung_stammdaten_service import PlanungStammdatenService

router = APIRouter(prefix="/planung", tags=["Planung"])


def _plan_qual_audit(q) -> dict | None:
    if q is None or not isinstance(getattr(q, "code", None), str):
        return None
    return {
        "code": q.code,
        "bezeichnung": q.bezeichnung,
        "beschreibung": getattr(q, "beschreibung", None),
        "ist_aktiv": getattr(q, "ist_aktiv", True),
    }


@router.get("/qualifikationen", response_model=List[QualifikationOut])
@limiter.limit(RATE_LIMITS["history"])
async def qualifikationen_liste(
    request: Request,
    current_user: TokenPayload = Depends(require_planer),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    return await PlanungStammdatenService(db).qualifikationen(tenant_id=tenant_id)


@router.post("/qualifikationen", response_model=QualifikationOut, status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["create"])
async def qualifikation_anlegen(
    request: Request,
    data: QualifikationIn,
    current_user: TokenPayload = Depends(require_planer),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    try:
        qualifikation = await PlanungStammdatenService(db).qualifikation_anlegen(
            tenant_id=tenant_id,
            data=data,
            user_id=current_user.user_id,
            **audit_kontext(request),
        )
        await record_change_history(
            db,
            tenant_id=tenant_id,
            entity_type="qualifikation",
            entity_id=qualifikation.id,
            action="CREATE",
            actor_user_id=current_user.user_id,
            actor_role=actor_role_for(current_user),
            before_dict=None,
            after_dict=_plan_qual_audit(qualifikation),
        )
        await db.commit()
    except PLANUNG_FEHLER as fehler:
        raise als_http_fehler(fehler) from fehler
    except IntegrityError:
        await db.rollback()
        raise als_http_fehler(RegelVerletzt("Qualifikations-Code ist bereits vergeben"))
    return qualifikation


@router.patch("/qualifikationen/{qualifikation_id}", response_model=QualifikationOut)
@limiter.limit(RATE_LIMITS["update"])
async def qualifikation_aendern(
    request: Request,
    qualifikation_id: uuid.UUID,
    data: QualifikationPatch,
    current_user: TokenPayload = Depends(require_planer),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    try:
        existing = await db.scalar(
            select(PlanQualifikation).where(
                PlanQualifikation.id == qualifikation_id,
                PlanQualifikation.tenant_id == tenant_id,
            )
        )
        before_dict = _plan_qual_audit(existing)
        qualifikation = await PlanungStammdatenService(db).qualifikation_aendern(
            tenant_id=tenant_id,
            qualifikation_id=qualifikation_id,
            data=data,
            user_id=current_user.user_id,
            **audit_kontext(request),
        )
        after_dict = _plan_qual_audit(qualifikation)
        action = (
            "DEACTIVATE"
            if before_dict and before_dict.get("ist_aktiv") and after_dict and not after_dict.get("ist_aktiv")
            else "UPDATE"
        )
        await record_change_history(
            db,
            tenant_id=tenant_id,
            entity_type="qualifikation",
            entity_id=qualifikation.id,
            action=action,
            actor_user_id=current_user.user_id,
            actor_role=actor_role_for(current_user),
            before_dict=before_dict,
            after_dict=after_dict,
        )
        await db.commit()
    except PLANUNG_FEHLER as fehler:
        raise als_http_fehler(fehler) from fehler
    except IntegrityError:
        await db.rollback()
        raise als_http_fehler(RegelVerletzt("Qualifikations-Code ist bereits vergeben"))
    return qualifikation
