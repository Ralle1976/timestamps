"""
TimeStamps Backend - MuSchG Router
API Endpoints fuer Mutterschutzgesetz Compliance (Art. 9 DSGVO besondere Kategorie).

Zugriffsschutz:
- Schreibend (register, nursing-time POST, risk-assessment): nur HR / Mandanten-Admin
  (require_tenant_admin) innerhalb des eigenen Mandanten.
- Lesend: nur HR / Mandanten-Admin ODER die betroffene Mitarbeiterin selbst im
  eigenen Mandanten. Alle DB-Abfragen filtern strikt auf tenant_id.
"""
from datetime import date
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import (
    TokenPayload,
    get_current_tenant_id,
    get_current_user,
    require_tenant_admin,
)
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.exceptions import NotFoundError, ValidationError
from app.schemas.muschutz import (
    ComplianceStatus,
    GefaehrdungsbeurteilungCreate,
    GefaehrdungsbeurteilungResponse,
    MutterschutzProfilCreate,
    MutterschutzProfilResponse,
    Restriction,
    StillzeitCreate,
    StillzeitResponse,
)
from app.services.muschg_service import MuSchGService

router = APIRouter(prefix="/muschutz", tags=["MuSchG"])

_HR_ADMIN_ROLLEN = ("admin",)


def get_muschg_service(db: AsyncSession = Depends(get_db)) -> MuSchGService:
    """Dependency Injection fuer MuSchG Service."""
    return MuSchGService(db)


def _require_hr_or_self(current_user: TokenPayload, employee_id: UUID) -> None:
    """Art. 9 DSGVO: Zugriff auf MuSchG-Gesundheitsdaten nur durch HR/Admin
    oder durch die betroffene Mitarbeiterin selbst."""
    mitarbeiter = current_user.mitarbeiter
    if not mitarbeiter or not mitarbeiter.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Zugriff auf Mutterschutzdaten nicht erlaubt",
        )
    if mitarbeiter.rolle in _HR_ADMIN_ROLLEN:
        return
    if current_user.user_id == employee_id:
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="MuSchG-Daten (Art. 9 DSGVO) erfordern HR/Admin-Rechte",
    )


@router.post("/register", response_model=MutterschutzProfilResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["create"])
async def register_pregnancy(
    request: Request,
    profile_data: MutterschutzProfilCreate,
    service: MuSchGService = Depends(get_muschg_service),
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: UUID = Depends(get_current_tenant_id),
):
    """Registriert eine Schwangerschaft (HR/Admin, strikt Tenant-scoped)."""
    try:
        return await service.register_pregnancy(
            employee_id=profile_data.employee_id,
            expected_date=profile_data.errechneter_entbindungstermin,
            tenant_id=tenant_id,
        )
    except NotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except ValidationError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))


@router.get("/profile/{employee_id}", response_model=MutterschutzProfilResponse)
@limiter.limit(RATE_LIMITS["history"])
async def get_profile(
    request: Request,
    employee_id: UUID,
    service: MuSchGService = Depends(get_muschg_service),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: UUID = Depends(get_current_tenant_id),
):
    """Ruft das aktive Mutterschutz-Profil eines Mitarbeiters ab (HR/Admin oder selbst)."""
    _require_hr_or_self(current_user, employee_id)
    profile = await service.get_profile(employee_id, tenant_id=tenant_id)
    if not profile:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Profil nicht gefunden")
    return profile


@router.get("/restrictions/{employee_id}", response_model=List[Restriction])
@limiter.limit(RATE_LIMITS["history"])
async def get_restrictions(
    request: Request,
    employee_id: UUID,
    service: MuSchGService = Depends(get_muschg_service),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: UUID = Depends(get_current_tenant_id),
):
    """Ruft aktuelle Arbeitsrestriktionen ab (HR/Admin oder selbst, Tenant-scoped)."""
    _require_hr_or_self(current_user, employee_id)
    return await service.check_work_restrictions(employee_id, tenant_id=tenant_id)


@router.post("/nursing-time", response_model=StillzeitResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["create"])
async def record_nursing_time(
    request: Request,
    stillzeit_data: StillzeitCreate,
    service: MuSchGService = Depends(get_muschg_service),
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: UUID = Depends(get_current_tenant_id),
):
    """Erfasst Stillzeit (HR/Admin, Tenant-scoped, max. 120 Minuten pro Eintrag)."""
    try:
        return await service.record_nursing_time(
            employee_id=stillzeit_data.employee_id,
            nursing_date=stillzeit_data.datum,
            minutes=stillzeit_data.dauer_minuten,
            tenant_id=tenant_id,
        )
    except ValidationError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))


@router.get("/nursing-time/{employee_id}", response_model=List[StillzeitResponse])
@limiter.limit(RATE_LIMITS["history"])
async def get_nursing_times(
    request: Request,
    employee_id: UUID,
    from_date: Optional[date] = Query(default=None),
    to_date: Optional[date] = Query(default=None),
    service: MuSchGService = Depends(get_muschg_service),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: UUID = Depends(get_current_tenant_id),
):
    """Ruft erfasste Stillzeiten ab (HR/Admin oder selbst, Tenant-scoped)."""
    _require_hr_or_self(current_user, employee_id)
    return await service.get_nursing_times(
        employee_id, from_date=from_date, to_date=to_date, tenant_id=tenant_id
    )


@router.post("/risk-assessment", response_model=GefaehrdungsbeurteilungResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["create"])
async def create_risk_assessment(
    request: Request,
    assessment_data: GefaehrdungsbeurteilungCreate,
    service: MuSchGService = Depends(get_muschg_service),
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: UUID = Depends(get_current_tenant_id),
):
    """Erstellt eine Gefaehrdungsbeurteilung nach MuSchG §10 (HR/Admin, Tenant-scoped)."""
    try:
        return await service.create_risk_assessment(
            employee_id=assessment_data.employee_id,
            factors=assessment_data.gefaehrdungsfaktoren or {},
            tenant_id=tenant_id,
        )
    except ValidationError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))


@router.get("/compliance/{employee_id}", response_model=ComplianceStatus)
@limiter.limit(RATE_LIMITS["history"])
async def get_compliance_status(
    request: Request,
    employee_id: UUID,
    service: MuSchGService = Depends(get_muschg_service),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: UUID = Depends(get_current_tenant_id),
):
    """Ermittelt MuSchG-Compliance-Status (HR/Admin oder selbst, Tenant-scoped)."""
    _require_hr_or_self(current_user, employee_id)
    return await service.get_compliance_status(employee_id, tenant_id=tenant_id)
