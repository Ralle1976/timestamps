"""
TimeStamps Backend - JArbSchG Router
API Endpoints für Jugendarbeitsschutzgesetz Compliance.

Sicherheit: Alle Service-Aufrufe sind tenant-scoped (Cross-Tenant-IDOR
auf Geburtsdaten Minderjähriger verhindert). Profilanlage ist admin-only.
"""
from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.core.auth import get_current_user, require_admin, TokenPayload
from app.services.jarbschg_service import JArbSchGService
from app.schemas.jarbschg import (
    JugendschutzProfilCreate,
    JugendschutzProfilResponse,
    JugendschutzRestriktionResponse,
    JugendschutzVerstossResponse,
    ComplianceStatusResponse,
    ValidateWorkTimeRequest,
    ValidateWorkTimeResponse,
)

router = APIRouter(prefix="/jarbschg", tags=["JArbSchG"])


def _ziel_employee_id(
    current_user: TokenPayload, angeforderte_employee_id: UUID
) -> UUID:
    """Loest die Ziel-ID auf: eigene Daten oder Admin des Mandanten.

    Tenant-Scoping allein reicht nicht: die JArbSchG-Daten enthalten
    Geburtsdatum, Altersgruppe, Restriktionen und Verstoesse Minderjaehriger
    (DSGVO Art. 9 - besondere Kategorie). Ein normaler Mitarbeiter darf
    nur seine eigenen Daten lesen, fremde nur der Mandanten-Admin.
    """
    if angeforderte_employee_id == current_user.user_id:
        return angeforderte_employee_id
    mitarbeiter = current_user.mitarbeiter
    if not (mitarbeiter and mitarbeiter.is_active and mitarbeiter.rolle == "admin"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Fremde Jugendschutzdaten erfordern Admin-Rechte",
        )
    return angeforderte_employee_id


def get_jarbschg_service(db: AsyncSession = Depends(get_db)) -> JArbSchGService:
    """Dependency Injection für JArbSchG Service"""
    return JArbSchGService(db)


@router.post("/profiles", response_model=JugendschutzProfilResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["jarbschg"])
async def create_profile(
    request: Request,
    profile_data: JugendschutzProfilCreate,
    service: JArbSchGService = Depends(get_jarbschg_service),
    current_user: TokenPayload = Depends(require_admin),
):
    """
    Erstellt ein neues Jugendschutz-Profil für einen Mitarbeiter (admin-only).
    Berechnet automatisch die Altersgruppe basierend auf dem Geburtsdatum.
    """
    try:
        profile = await service.create_profile(
            tenant_id=current_user.tenant_id,
            employee_id=profile_data.employee_id,
            geburtsdatum=profile_data.geburtsdatum,
            vollzeitschulpflicht=profile_data.vollzeitschulpflicht,
            berufsschultage=profile_data.berufsschultage
        )
        return profile
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.get("/profiles/{employee_id}", response_model=JugendschutzProfilResponse)
@limiter.limit(RATE_LIMITS["jarbschg"])
async def get_profile(
    request: Request,
    employee_id: UUID,
    service: JArbSchGService = Depends(get_jarbschg_service),
    current_user: TokenPayload = Depends(get_current_user),
):
    """Ruft das Jugendschutz-Profil eines Mitarbeiters ab (tenant-scoped)."""
    _ziel_employee_id(current_user, employee_id)
    profile = await service.get_profile(employee_id, tenant_id=current_user.tenant_id)
    if not profile:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Profil nicht gefunden")
    return profile


@router.get("/compliance/{employee_id}", response_model=ComplianceStatusResponse)
@limiter.limit(RATE_LIMITS["jarbschg"])
async def get_compliance_status(
    request: Request,
    employee_id: UUID,
    service: JArbSchGService = Depends(get_jarbschg_service),
    current_user: TokenPayload = Depends(get_current_user),
):
    """
    Ermittelt den Compliance-Status für einen Mitarbeiter (tenant-scoped).
    GREEN: Vollständig compliant, YELLOW: Warnungen, RED: Kritische Verstöße.
    """
    _ziel_employee_id(current_user, employee_id)
    return await service.get_compliance_status(employee_id, tenant_id=current_user.tenant_id)


@router.post("/validate", response_model=ValidateWorkTimeResponse)
@limiter.limit(RATE_LIMITS["jarbschg"])
async def validate_work_time(
    request: Request,
    worktime_data: ValidateWorkTimeRequest,
    service: JArbSchGService = Depends(get_jarbschg_service),
    current_user: TokenPayload = Depends(get_current_user),
):
    """
    Validiert eine geplante Arbeitszeit vor der Buchung (tenant-scoped).
    Prüft alle JArbSchG-Regeln (§8, §11, §14, §17).
    """
    _ziel_employee_id(current_user, worktime_data.employee_id)
    return await service.validate_work_time(
        employee_id=worktime_data.employee_id,
        datum=worktime_data.datum,
        arbeitsbeginn=worktime_data.arbeitsbeginn,
        arbeitsende=worktime_data.arbeitsende,
        geplante_pause=worktime_data.geplante_pause_minuten,
        tenant_id=current_user.tenant_id,
    )


@router.get("/violations/{employee_id}", response_model=List[JugendschutzVerstossResponse])
@limiter.limit(RATE_LIMITS["jarbschg"])
async def get_violations(
    request: Request,
    employee_id: UUID,
    days: int = Query(default=30, ge=1, le=365, description="Zeitraum in Tagen"),
    service: JArbSchGService = Depends(get_jarbschg_service),
    current_user: TokenPayload = Depends(get_current_user),
):
    """Ruft alle Verstöße für einen Mitarbeiter im Zeitraum ab (tenant-scoped)."""
    _ziel_employee_id(current_user, employee_id)
    return await service.get_violations(employee_id, days=days, tenant_id=current_user.tenant_id)


@router.get("/restrictions/{employee_id}", response_model=JugendschutzRestriktionResponse)
@limiter.limit(RATE_LIMITS["jarbschg"])
async def get_restrictions(
    request: Request,
    employee_id: UUID,
    service: JArbSchGService = Depends(get_jarbschg_service),
    current_user: TokenPayload = Depends(get_current_user),
):
    """Ruft die aktuellen Restriktionen für einen jugendlichen Mitarbeiter ab."""
    _ziel_employee_id(current_user, employee_id)
    restrictions = await service.get_restrictions(employee_id, tenant_id=current_user.tenant_id)
    if not restrictions:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Restriktionen nicht gefunden")
    return restrictions
