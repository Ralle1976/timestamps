"""
TimeStamps Backend - GDPR/DSGVO Router
API endpoints für DSGVO-Compliance (Art. 15 DSGVO - Auskunftsrecht)

WICHTIG: Diese Endpoints ermöglichen Usern den Export ihrer Personendaten
"""
from fastapi import APIRouter, Depends, HTTPException, status, Request, Query, Response
from app.core.limiter import limiter
from typing import Optional
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession
import uuid
import structlog

from app.models.gdpr_schemas import (
    GDPRExportFormat,
    GDPRDataCategory,
    GDPRDataUsageInfo,
)
from app.core.auth import get_current_user, get_current_tenant_id, TokenPayload
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db, check_db_connection
from app.services.gdpr_export import GDPRExportService, GDPRExportFacade
from app.utils.download_headers import content_disposition

logger = structlog.get_logger()

router = APIRouter(prefix="/gdpr", tags=["GDPR/DSGVO"])


# =============================================================================
# DATENEXPORT ENDPOINTS (Art. 15 DSGVO - Auskunftsrecht)
# =============================================================================


@router.get("/export-my-data")
@limiter.limit(RATE_LIMITS["export"])  # Max 30 Requests/Minute (app/core/rate_limits.py)
async def export_my_data(
    request: Request,
    format: GDPRExportFormat = Query(
        default=GDPRExportFormat.JSON,
        description="Export format: json, csv, or pdf"
    ),
    date_from: Optional[datetime] = Query(
        default=None,
        description="Start date for time entries filter (ISO 8601)"
    ),
    date_to: Optional[datetime] = Query(
        default=None,
        description="End date for time entries filter (ISO 8601)"
    ),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """
    Exportiert ALLE Personendaten des aktuellen Users (Art. 15 DSGVO)

    **Rechtsgrundlage**: Art. 15 DSGVO (Auskunftsrecht)

    **Exportierte Daten**:
    - Stammdaten (Name, Email, Rolle, etc.)
    - Zeiterfassungseinträge (Kommen/Gehen/Pausen)
    - Anträge (Urlaub, Krankheit, etc.)
    - Arbeitszeitkonto (Monatsbilanz, Überstunden)
    - Audit-Log (User-Aktionen)
    - GPS-Consent Historie

    **Export-Formate**:
    - JSON: Maschinenlesbar, vollständig strukturiert
    - CSV: Excel-kompatibel, vereinfachte Darstellung
    - PDF: Human-readable Report

    **Rate Limiting**: 30 Requests/Minute (Export ist rechenintensiv)

    **Security**:
    - JWT Authentication erforderlich
    - User kann NUR eigene Daten exportieren (RLS Policy)
    - Audit-Log Eintrag wird erstellt

    **Returns**:
    - Downloadbare Datei (JSON, CSV oder PDF)
    """
    logger.info(
        "gdpr_export_requested",
        user_id=str(current_user.user_id),
        tenant_id=str(tenant_id),
        format=format,
    )

    try:
        # Exportiere User-Daten
        content, filename, content_type = await GDPRExportFacade.export_user_data(
            user_id=current_user.user_id,
            tenant_id=tenant_id,
            format=format,
            categories=None,  # Alle Kategorien
            date_from=date_from,
            date_to=date_to,
            db=db,
        )

        # Audit-Log: GDPR Export wurde angefordert
        logger.info(
            "audit_gdpr_export",
            tenant_id=str(tenant_id),
            user_id=str(current_user.user_id),
            action="gdpr_export_requested",
            format=format,
            file_size=len(content),
        )

        # Return als Download
        return Response(
            content=content,
            media_type=content_type,
            headers={
                "Content-Disposition": content_disposition(filename),
                "X-Export-Format": format.value,
                "X-Export-Date": datetime.now().isoformat(),
            },
        )

    except Exception as e:
        logger.error(
            "gdpr_export_failed",
            user_id=str(current_user.user_id),
            tenant_id=str(tenant_id),
            error=str(e),
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Export fehlgeschlagen",
        )


@router.get("/export-my-data/custom")
@limiter.limit(RATE_LIMITS["export"])
async def export_my_data_custom(
    request: Request,
    format: GDPRExportFormat = Query(
        default=GDPRExportFormat.JSON,
        description="Export format"
    ),
    categories: Optional[str] = Query(
        default=None,
        description="Comma-separated list of categories: stammdaten,zeiterfassung,antraege,arbeitszeitkonto,audit_log,gps_consent"
    ),
    date_from: Optional[datetime] = Query(
        default=None,
        description="Start date filter"
    ),
    date_to: Optional[datetime] = Query(
        default=None,
        description="End date filter"
    ),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """
    Exportiert ausgewählte Datenkategorien (selektiver Export)

    **Kategorien**:
    - `stammdaten`: Persönliche Stammdaten
    - `zeiterfassung`: Zeiterfassungseinträge
    - `antraege`: Urlaubs-/Krankheitsanträge
    - `arbeitszeitkonto`: Arbeitszeitkonten
    - `audit_log`: Audit-Log (User-Aktionen)
    - `gps_consent`: GPS-Consent Historie

    **Beispiel**:
    ```
    GET /api/v1/gdpr/export-my-data/custom?format=json&categories=stammdaten,zeiterfassung&date_from=2024-01-01
    ```
    """
    logger.info(
        "gdpr_export_custom_requested",
        user_id=str(current_user.user_id),
        tenant_id=str(tenant_id),
        format=format,
        categories=categories,
    )

    # Parse categories
    selected_categories = None
    if categories:
        try:
            category_list = categories.split(",")
            selected_categories = [
                GDPRDataCategory(cat.strip()) for cat in category_list
            ]
        except ValueError as e:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Ungültige Kategorie: {str(e)}. Erlaubt: stammdaten, zeiterfassung, antraege, arbeitszeitkonto, audit_log, gps_consent",
            )

    try:
        # Exportiere User-Daten
        content, filename, content_type = await GDPRExportFacade.export_user_data(
            user_id=current_user.user_id,
            tenant_id=tenant_id,
            format=format,
            categories=selected_categories,
            date_from=date_from,
            date_to=date_to,
            db=db,
        )

        # Audit-Log
        logger.info(
            "audit_gdpr_export_custom",
            tenant_id=str(tenant_id),
            user_id=str(current_user.user_id),
            action="gdpr_export_custom",
            format=format,
            categories=categories,
            file_size=len(content),
        )

        # Return als Download
        return Response(
            content=content,
            media_type=content_type,
            headers={
                "Content-Disposition": content_disposition(filename),
                "X-Export-Format": format.value,
                "X-Export-Categories": categories or "all",
            },
        )

    except Exception as e:
        logger.error(
            "gdpr_export_custom_failed",
            user_id=str(current_user.user_id),
            error=str(e),
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Export fehlgeschlagen",
        )


# =============================================================================
# DATENNUTZUNG INFO (Art. 13/14 DSGVO - Informationspflicht)
# =============================================================================


@router.get("/data-usage-info", response_model=GDPRDataUsageInfo)
@limiter.limit(RATE_LIMITS["history"])  # Max 60 Requests/Minute
async def get_data_usage_info(
    request: Request,
    current_user: TokenPayload = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Informiert User über gespeicherte Daten und deren Verwendung

    **Rechtsgrundlage**: Art. 13/14 DSGVO (Informationspflicht)

    **Bereitgestellte Informationen**:
    - Welche Daten gespeichert werden
    - Zweck der Datenverarbeitung
    - Rechtsgrundlage (DSGVO Art. 6)
    - Speicherdauer (Aufbewahrungsfristen)
    - Empfänger der Daten
    - Rechte des Users (Auskunft, Löschung, etc.)
    - Kontakt Datenschutzbeauftragter

    **Returns**:
    - JSON mit allen DSGVO-Informationen
    """
    logger.info(
        "gdpr_data_usage_info_requested",
        user_id=str(current_user.user_id),
    )

    try:
        service = GDPRExportService(db)
        info = service.get_data_usage_info()

        return info

    except Exception as e:
        logger.error(
            "gdpr_data_usage_info_failed",
            user_id=str(current_user.user_id),
            error=str(e),
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Fehler beim Abrufen der Datennutzungsinformationen",
        )


# =============================================================================
# DATENÜBERSICHT (Art. 15 DSGVO - Auskunftsrecht Light)
# =============================================================================


@router.get("/my-data-summary")
@limiter.limit(RATE_LIMITS["history"])
async def get_my_data_summary(
    request: Request,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """
    Gibt eine Übersicht über gespeicherte Daten (ohne vollständigen Export)

    **Bereitgestellte Statistik**:
    - Anzahl Zeiteinträge
    - Anzahl Anträge
    - Anzahl Audit-Log Einträge
    - Aktuelle Überstunden
    - GPS-Consent Status

    **Use Case**:
    - Schnelle Übersicht ohne rechenintensiven Export
    - Dashboard-Anzeige für User

    **Returns**:
    - JSON mit Statistiken
    """
    logger.info(
        "gdpr_data_summary_requested",
        user_id=str(current_user.user_id),
        tenant_id=str(tenant_id),
    )

    try:
        service = GDPRExportService(db)

        # Sammle nur Statistiken (ohne vollständige Daten)
        user_data = await service.collect_user_data(
            user_id=current_user.user_id,
            tenant_id=tenant_id,
            categories=None,
        )

        summary = {
            "user_id": str(current_user.user_id),
            "tenant_id": str(tenant_id),
            "statistics": {
                "total_time_entries": user_data.total_time_entries,
                "total_leave_requests": user_data.total_leave_requests,
                "total_audit_entries": user_data.total_audit_entries,
            },
            "personal_data": {
                "vorname": user_data.stammdaten.vorname if user_data.stammdaten else None,
                "nachname": user_data.stammdaten.nachname if user_data.stammdaten else None,
                "email": user_data.stammdaten.email if user_data.stammdaten else None,
                "rolle": user_data.stammdaten.rolle if user_data.stammdaten else None,
            },
            "current_overtime": user_data.arbeitszeitkonto[0].ueberstunden_kumuliert if user_data.arbeitszeitkonto else 0,
            "gps_consent_active": len([c for c in user_data.gps_consents if c.consent_given and not c.revoked_at]) > 0,
            "data_retention_periods": user_data.data_retention_info,
        }

        return summary

    except Exception as e:
        logger.error(
            "gdpr_data_summary_failed",
            user_id=str(current_user.user_id),
            error=str(e),
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Fehler beim Abrufen der Datenübersicht",
        )


# =============================================================================
# HEALTH CHECK
# =============================================================================


@router.get("/health")
async def gdpr_health_check():
    """
    Health Check für GDPR-Service

    Prüft:
    - Service verfügbar
    - Datenbank-Verbindung OK (SELECT 1)

    **Returns**:
    - Status OK/Error
    """
    try:
        db_ok = await check_db_connection()
        if not db_ok:
            raise RuntimeError("Datenbankverbindung nicht gesund")

        return {
            "status": "healthy",
            "service": "GDPR Export Service",
            "timestamp": datetime.now().isoformat(),
        }

    except Exception as e:
        logger.error("gdpr_health_check_failed", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="GDPR Service nicht verfügbar",
        )
