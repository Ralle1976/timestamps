"""
TimeStamps Backend - Archive Router
API endpoints for accessing archived data (HGB §257 - 10 Jahre Aufbewahrung)

WICHTIG:
- Nur Admin-Zugriff
- Read-Only (keine Modifikation möglich)
- Pagination für große Datenmengen
- Export-Funktionalität für Steuerprüfungen
"""
from fastapi import APIRouter, Depends, HTTPException, status, Request, Query, Response, Path
from app.core.limiter import limiter
from typing import List, Optional
from datetime import date, datetime, timedelta, timezone
import uuid
import csv
import io

from app.services.export_generators import sanitize_csv_value

from pydantic import BaseModel, ConfigDict
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.auth import get_current_tenant_id, TokenPayload, require_admin
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
import structlog

logger = structlog.get_logger()

router = APIRouter(prefix="/archive", tags=["Archive"])


# =============================================================================
# PYDANTIC MODELS
# =============================================================================

class ZeitEintragArchiveResponse(BaseModel):
    """Archivierter Zeiteintrag (Read-Only)"""
    id: uuid.UUID
    tenant_id: uuid.UUID
    user_id: uuid.UUID
    typ: str
    timestamp: datetime
    auftrag_id: Optional[uuid.UUID] = None
    kolonne_id: Optional[uuid.UUID] = None
    notiz: Optional[str] = None
    created_at: datetime
    archived_at: datetime
    archived_by: Optional[uuid.UUID] = None

    model_config = ConfigDict(from_attributes=True)


class AntragArchiveResponse(BaseModel):
    """Archivierter Antrag (Read-Only)"""
    id: uuid.UUID
    tenant_id: uuid.UUID
    user_id: uuid.UUID
    typ: str
    von_datum: date
    bis_datum: date
    anzahl_tage: Optional[float] = None
    status: str
    genehmigt_von: Optional[uuid.UUID] = None
    genehmigt_am: Optional[datetime] = None
    created_at: datetime
    archived_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ArbeitszeitkontoArchiveResponse(BaseModel):
    """Archiviertes Arbeitszeitkonto (Read-Only)"""
    id: uuid.UUID
    tenant_id: uuid.UUID
    user_id: uuid.UUID
    monat: date
    soll_stunden: float
    ist_stunden: float
    überstunden: Optional[float] = None
    urlaub_stunden: float
    krank_stunden: float
    created_at: datetime
    archived_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ArchiveMetadataResponse(BaseModel):
    """Metadaten über Archivierungsvorgänge"""
    id: uuid.UUID
    tenant_id: uuid.UUID
    archive_date: date
    table_name: str
    record_count: int
    from_date: Optional[date] = None
    to_date: Optional[date] = None
    checksum: Optional[str] = None
    status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PaginatedResponse(BaseModel):
    """Paginierte Response"""
    items: List[dict]
    total: int
    page: int
    page_size: int
    total_pages: int


class ArchiveStatsResponse(BaseModel):
    """Archiv-Statistiken"""
    tenant_id: uuid.UUID
    zeiteintrag_count: int
    antrag_count: int
    arbeitszeitkonto_count: int
    oldest_entry: Optional[datetime] = None
    newest_entry: Optional[datetime] = None
    total_size_mb: Optional[float] = None


class TriggerArchivingResponse(BaseModel):
    """Response für manuelle Archivierung"""
    status: str
    tables: List[dict]
    timestamp: datetime


class IntegrityCheckResponse(BaseModel):
    """Response für Integritätsprüfung"""
    is_valid: bool
    expected_checksum: Optional[str] = None
    actual_checksum: Optional[str] = None
    message: str


# =============================================================================
# ARCHIVE ENDPOINTS
# =============================================================================

@router.get("/zeiterfassung", response_model=PaginatedResponse)
@limiter.limit(RATE_LIMITS["default"])
async def get_archived_zeiterfassung(
    request: Request,
    von_datum: Optional[date] = Query(None, description="Filter: Von Datum"),
    bis_datum: Optional[date] = Query(None, description="Filter: Bis Datum"),
    user_id: Optional[uuid.UUID] = Query(None, description="Filter: User ID"),
    page: int = Query(1, ge=1, description="Seite (1-basiert)"),
    page_size: int = Query(100, ge=1, le=1000, description="Einträge pro Seite"),
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """
    Archivierte Zeiteinträge abrufen (nur Admin)

    Security:
    - Nur Admins haben Zugriff
    - Read-Only (keine Modifikation möglich)
    - Tenant-Isolation über den tenant_id-Filter aus dem JWT; die
      Datenbank-Policy (RLS) greift erst für eine Rolle ohne BYPASSRLS (#282)
    - Rate Limiting

    Verwendung:
    - Steuerprüfung
    - Compliance-Checks
    - Historische Analysen
    """
    logger.info(
        "archive_access",
        user_id=str(current_user.user_id),
        tenant_id=str(tenant_id),
        table="zeiteintrag_archive",
        von_datum=str(von_datum) if von_datum else None,
        bis_datum=str(bis_datum) if bis_datum else None,
    )

    try:
        conditions = ["tenant_id = :tenant_id"]
        params = {"tenant_id": tenant_id}

        if von_datum:
            conditions.append("timestamp >= :von_datum")
            params["von_datum"] = von_datum

        if bis_datum:
            # Inklusiver Kalendertag: 'bis_datum=2026-01-31' muss den
            # ganzen 31.01. einschliessen. Als Datum auf die Timestamp-Spalte
            # gereicht ist 00:00 - der letzte Tag faellt sonst weg.
            conditions.append("timestamp <= :bis_datum")
            params["bis_datum"] = bis_datum + timedelta(days=1) - timedelta(microseconds=1)

        if user_id:
            conditions.append("user_id = :user_id")
            params["user_id"] = user_id

        where_clause = " AND ".join(conditions)

        result = await db.execute(
            text(f"SELECT COUNT(*) FROM zeiteintrag_archive WHERE {where_clause}"),
            params,
        )
        total = result.scalar_one()

        # Fetch paginated data
        result = await db.execute(
            text(f"""
                SELECT * FROM zeiteintrag_archive
                WHERE {where_clause}
                ORDER BY timestamp DESC
                LIMIT :page_size OFFSET :offset
            """),
            {**params, "page_size": page_size, "offset": (page - 1) * page_size},
        )
        rows = result.mappings().all()

        items = [dict(row) for row in rows]
        total_pages = (total + page_size - 1) // page_size

        return PaginatedResponse(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages
        )

    except Exception as e:
        logger.error("archive_access_error", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Fehler beim Abrufen der Archiv-Daten: {str(e)}"
        )


@router.get("/antraege", response_model=PaginatedResponse)
@limiter.limit(RATE_LIMITS["default"])
async def get_archived_antraege(
    request: Request,
    von_datum: Optional[date] = Query(None),
    bis_datum: Optional[date] = Query(None),
    user_id: Optional[uuid.UUID] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(100, ge=1, le=1000),
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Archivierte Anträge abrufen (nur Admin)"""
    logger.info(
        "archive_access",
        user_id=str(current_user.user_id),
        tenant_id=str(tenant_id),
        table="antrag_archive"
    )

    try:
        conditions = ["tenant_id = :tenant_id"]
        params = {"tenant_id": tenant_id}

        if von_datum:
            conditions.append("von_datum >= :von_datum")
            params["von_datum"] = von_datum

        if bis_datum:
            conditions.append("bis_datum <= :bis_datum")
            params["bis_datum"] = bis_datum

        if user_id:
            conditions.append("user_id = :user_id")
            params["user_id"] = user_id

        where_clause = " AND ".join(conditions)

        result = await db.execute(
            text(f"SELECT COUNT(*) FROM antrag_archive WHERE {where_clause}"),
            params,
        )
        total = result.scalar_one()

        result = await db.execute(
            text(f"""
                SELECT * FROM antrag_archive
                WHERE {where_clause}
                ORDER BY von_datum DESC
                LIMIT :page_size OFFSET :offset
            """),
            {**params, "page_size": page_size, "offset": (page - 1) * page_size},
        )
        rows = result.mappings().all()

        items = [dict(row) for row in rows]
        total_pages = (total + page_size - 1) // page_size

        return PaginatedResponse(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages
        )

    except Exception as e:
        logger.error("archive_access_error", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Fehler beim Abrufen der Archiv-Daten: {str(e)}"
        )


@router.get("/stats", response_model=ArchiveStatsResponse)
@limiter.limit(RATE_LIMITS["default"])
async def get_archive_stats(
    request: Request,
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """
    Archiv-Statistiken abrufen

    Zeigt:
    - Anzahl archivierter Datensätze pro Tabelle
    - Ältester/Neuester Eintrag
    - Geschätzte Archiv-Größe
    """
    logger.info(
        "archive_stats_request",
        user_id=str(current_user.user_id),
        tenant_id=str(tenant_id)
    )

    try:
        params = {"tenant_id": tenant_id}

        # Count zeiteinträge
        result = await db.execute(
            text("SELECT COUNT(*) FROM zeiteintrag_archive WHERE tenant_id = :tenant_id"),
            params,
        )
        zeiteintrag_count = result.scalar_one_or_none()

        # Count anträge
        result = await db.execute(
            text("SELECT COUNT(*) FROM antrag_archive WHERE tenant_id = :tenant_id"),
            params,
        )
        antrag_count = result.scalar_one_or_none()

        # Count arbeitszeitkonten
        result = await db.execute(
            text("SELECT COUNT(*) FROM arbeitszeitkonto_archive WHERE tenant_id = :tenant_id"),
            params,
        )
        arbeitszeitkonto_count = result.scalar_one_or_none()

        # Oldest/Newest entry
        result = await db.execute(
            text("SELECT MIN(timestamp) FROM zeiteintrag_archive WHERE tenant_id = :tenant_id"),
            params,
        )
        oldest = result.scalar_one_or_none()

        result = await db.execute(
            text("SELECT MAX(timestamp) FROM zeiteintrag_archive WHERE tenant_id = :tenant_id"),
            params,
        )
        newest = result.scalar_one_or_none()

        return ArchiveStatsResponse(
            tenant_id=tenant_id,
            zeiteintrag_count=zeiteintrag_count or 0,
            antrag_count=antrag_count or 0,
            arbeitszeitkonto_count=arbeitszeitkonto_count or 0,
            oldest_entry=oldest,
            newest_entry=newest,
            total_size_mb=None  # TODO: Calculate actual size
        )

    except Exception as e:
        logger.error("archive_stats_error", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Fehler beim Abrufen der Statistiken: {str(e)}"
        )


@router.get("/metadata", response_model=List[ArchiveMetadataResponse])
@limiter.limit(RATE_LIMITS["default"])
async def get_archive_metadata(
    request: Request,
    table_name: Optional[str] = Query(None, description="Filter nach Tabelle"),
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """
    Archivierungs-Metadaten abrufen

    Zeigt:
    - Wann wurde archiviert?
    - Wie viele Datensätze?
    - Checksummen für Integritätsprüfung
    - Status (completed/failed)
    """
    logger.info(
        "archive_metadata_request",
        user_id=str(current_user.user_id),
        tenant_id=str(tenant_id)
    )

    try:
        if table_name:
            result = await db.execute(
                text("""
                    SELECT * FROM archive_metadata
                    WHERE tenant_id = :tenant_id AND table_name = :table_name
                    ORDER BY archive_date DESC
                    LIMIT 100
                """),
                {"tenant_id": tenant_id, "table_name": table_name},
            )
        else:
            result = await db.execute(
                text("""
                    SELECT * FROM archive_metadata
                    WHERE tenant_id = :tenant_id
                    ORDER BY archive_date DESC
                    LIMIT 100
                """),
                {"tenant_id": tenant_id},
            )
        rows = result.mappings().all()

        return [ArchiveMetadataResponse(**dict(row)) for row in rows]

    except Exception as e:
        logger.error("archive_metadata_error", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Fehler beim Abrufen der Metadaten: {str(e)}"
        )


# =============================================================================
# EXPORT ENDPOINTS
# =============================================================================

@router.get("/export/{year}/csv")
@limiter.limit("5/hour")  # Strikteres Limit für Exports
async def export_year_csv(
    request: Request,
    year: int = Path(..., ge=2000, le=2100),
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """
    Exportiere gesamtes Jahr als CSV (für Steuerprüfung)

    Format: CSV mit allen Zeiteinträgen
    Verwendung: Steuerprüfung, Wirtschaftsprüfung
    """
    logger.info(
        "archive_export_csv",
        user_id=str(current_user.user_id),
        tenant_id=str(tenant_id),
        year=year
    )

    try:
        # Query für gesamtes Jahr
        result = await db.execute(
            text("""
                SELECT
                    z.id, z.user_id, m.name as user_name,
                    z.typ, z.timestamp, z.auftrag_id, z.notiz,
                    z.created_at, z.archived_at
                FROM zeiteintrag_archive z
                LEFT JOIN mitarbeiter m ON z.user_id = m.id
                WHERE z.tenant_id = :tenant_id
                  AND EXTRACT(YEAR FROM z.timestamp) = :year
                ORDER BY z.timestamp
            """),
            {"tenant_id": tenant_id, "year": year},
        )
        rows = result.mappings().all()

        # CSV erstellen (Semikolon + BOM wie die uebrigen Exporte, damit
        # Excel die Umlaute richtig liest)
        output = io.StringIO()
        writer = csv.writer(output, delimiter=";")

        # Header
        writer.writerow([
            'ID', 'User ID', 'Name', 'Typ', 'Timestamp',
            'Auftrag ID', 'Notiz', 'Erstellt am', 'Archiviert am'
        ])

        # Daten: Name/Notiz/Typ sind benutzerkontrolliert -> Formula-
        # Injection-Schutz (Excel/DDE) wie in export_generators.
        for row in rows:
            writer.writerow([
                str(row['id']),
                str(row['user_id']),
                sanitize_csv_value(str(row['user_name'] or '')),
                sanitize_csv_value(str(row['typ'] or '')),
                row['timestamp'].isoformat(),
                str(row['auftrag_id']) if row['auftrag_id'] else '',
                sanitize_csv_value(str(row['notiz'] or '')),
                row['created_at'].isoformat(),
                row['archived_at'].isoformat()
            ])

        csv_content = output.getvalue()
        output.close()

        # Return as downloadable file
        return Response(
            content=csv_content.encode("utf-8-sig"),
            media_type="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": f"attachment; filename=timestamps_archive_{year}.csv"
            }
        )

    except Exception as e:
        logger.error("export_csv_error", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Fehler beim Export: {str(e)}"
        )


@router.get("/export/{year}/pdf")
@limiter.limit("5/hour")
async def export_year_pdf(
    request: Request,
    year: int = Path(..., ge=2000, le=2100),
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
):
    """
    Exportiere gesamtes Jahr als PDF (für Steuerprüfung)

    Format: PDF mit Zusammenfassung
    Verwendung: Archivierung, Behörden-Anfragen
    """
    logger.info(
        "archive_export_pdf",
        user_id=str(current_user.user_id),
        tenant_id=str(tenant_id),
        year=year
    )

    # TODO: PDF-Generierung implementieren
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="PDF-Export noch nicht implementiert"
    )


# =============================================================================
# ADMIN ACTIONS
# =============================================================================

@router.post("/trigger-archiving", response_model=TriggerArchivingResponse)
@limiter.limit("1/hour")  # Nur 1x pro Stunde
async def trigger_manual_archiving(
    request: Request,
    cutoff_date: Optional[date] = Query(None, description="Cutoff-Datum (Standard: 1 Jahr)"),
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """
    Starte manuelle Archivierung (Admin only)

    WICHTIG:
    - Nur für Tests oder On-Demand
    - Normalerweise läuft Archivierung automatisch via Cron
    - Rate Limit: 1x pro Stunde
    """
    logger.warning(
        "manual_archiving_triggered",
        user_id=str(current_user.user_id),
        tenant_id=str(tenant_id),
        cutoff_date=str(cutoff_date) if cutoff_date else None
    )

    try:
        # Default: 1 Jahr
        if not cutoff_date:
            from datetime import timedelta
            cutoff_date = (datetime.now(timezone.utc) - timedelta(days=365)).date()

        # Rufe Archivierungs-Funktion auf
        result = await db.execute(
            text("SELECT * FROM archive_old_data(:tenant_id, :cutoff_date)"),
            {"tenant_id": tenant_id, "cutoff_date": cutoff_date},
        )
        results = result.mappings().all()

        tables = []
        for row in results:
            tables.append({
                'table_name': row['table_name'],
                'archived_count': row['archived_count'],
                'status': row['status'],
                'error_message': row['error_message']
            })

        return TriggerArchivingResponse(
            status='completed',
            tables=tables,
            timestamp=datetime.now(timezone.utc)
        )

    except Exception as e:
        logger.error("manual_archiving_error", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Fehler bei manueller Archivierung: {str(e)}"
        )


@router.get("/verify-integrity", response_model=IntegrityCheckResponse)
@limiter.limit(RATE_LIMITS["default"])
async def verify_archive_integrity(
    request: Request,
    table_name: str = Query("zeiteintrag", description="Zu prüfende Tabelle"),
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """
    Prüfe Archiv-Integrität via Checksumme

    Verwendung:
    - Quartalsmäßige Integritätsprüfung
    - Nach Restore-Tests
    - Bei Verdacht auf Datenverlust
    """
    logger.info(
        "integrity_check",
        user_id=str(current_user.user_id),
        tenant_id=str(tenant_id),
        table_name=table_name
    )

    try:
        result = await db.execute(
            text("SELECT * FROM verify_archive_integrity(:tenant_id, :table_name)"),
            {"tenant_id": tenant_id, "table_name": table_name},
        )
        row = result.mappings().first()

        return IntegrityCheckResponse(
            is_valid=row['is_valid'],
            expected_checksum=row['expected_checksum'],
            actual_checksum=row['actual_checksum'],
            message=row['message']
        )

    except Exception as e:
        logger.error("integrity_check_error", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Fehler bei Integritätsprüfung: {str(e)}"
        )
