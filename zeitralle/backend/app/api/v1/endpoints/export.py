"""
TimeStamps Backend - Export Endpoints (Betriebsprüfung, GoBD)

Async-Port auf die reale ExportService-API. Sicherheit:
- alle Endpunkte admin-only (mandantenweite Personendaten)
- Jobs strikt tenant-scoped (Cross-Tenant-IDOR verhindert)
- Integritätsfelder (Status, datei_pfad, pruefsumme) NUR serverseitig
- Dateien unter settings.EXPORT_DIR (persistent, mandantengetrennt)

Nicht implementierte Teile (Templates, manuelle Protokolle) antworten
ehrlich mit 501 — falsche Daten sind schlimmer als ein ehrlicher Fehler.
"""
from datetime import date, datetime, timezone
from pathlib import Path
from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import require_lohn_oder_pruefer, require_tenant_admin, TokenPayload
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.core.config import settings
from app.db.database import get_db
from app.models.export_models import ExportJob, ExportProtokoll, ArchivierterExport
from app.models.tenant import Tenant
from app.repositories.audit_repo import AuditRepo
from app.schemas.export import (
    ExportJobCreate,
    ExportJobResponse,
    ExportJobDetailResponse,
    ExportJobStatusResponse,
    ExportProtokollResponse,
    ArchivierterExportResponse,
    EXPORT_TYPEN,
    EXPORT_FORMATE,
)
from app.services.export_service import ExportService
from app.services.gobd_z_export import erstelle_gobd_z_zip
from app.services.vier_augen_service import verbrauchen_export_freigabe
from app.utils.download_headers import content_disposition

router = APIRouter(tags=["Export"])


def get_export_service(db: AsyncSession = Depends(get_db)) -> ExportService:
    return ExportService(db)


async def _get_own_job(
    service: ExportService, tenant_id: UUID, job_id: UUID
) -> ExportJob:
    job = await service.get_job(tenant_id, job_id)
    if not job:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Export-Job nicht gefunden")
    return job


@router.post("/jobs", response_model=ExportJobResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["export"])
async def create_export_job(
    request: Request,
    data: ExportJobCreate,
    service: ExportService = Depends(get_export_service),
    current_user: TokenPayload = Depends(require_tenant_admin),
    db: AsyncSession = Depends(get_db),
):
    """Legt einen Export-Job an (Status PENDING). Verarbeitung via /jobs/{id}/process."""
    if data.export_typ not in EXPORT_TYPEN:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail=f"export_typ muss einer von {EXPORT_TYPEN} sein")
    if data.format not in EXPORT_FORMATE:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail=f"format muss einer von {EXPORT_FORMATE} sein")
    if data.zeitraum_bis < data.zeitraum_von:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="zeitraum_bis liegt vor zeitraum_von")

    # Vier-Augen-Gate (MS 4): ein abgeschlossener Export eines ueberlappenden
    # Zeitraums ist gesperrt; nur eine freigegebene, unbenutzte Freigabe
    # (aktion export_wiedereroeffnung) oeffnet ihn wieder und wird verbraucht.
    abgeschlossen = await db.scalar(
        select(ExportJob.id).where(
            ExportJob.tenant_id == current_user.tenant_id,
            ExportJob.export_typ == data.export_typ,
            ExportJob.status == "COMPLETED",
            ExportJob.zeitraum_von <= data.zeitraum_bis,
            ExportJob.zeitraum_bis >= data.zeitraum_von,
        ).limit(1)
    )
    if abgeschlossen is not None:
        freigabe = await verbrauchen_export_freigabe(
            db, current_user.tenant_id, data.export_typ,
            data.zeitraum_von, data.zeitraum_bis,
        )
        if freigabe is None:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                detail={
                    "code": "vier_augen_erforderlich",
                    "message": (
                        "Fuer diesen Export-Typ existiert bereits ein "
                        "abgeschlossener Export mit ueberlappendem Zeitraum. "
                        "Wiedereroeffnung erfordert eine Vier-Augen-Freigabe "
                        "(aktion export_wiedereroeffnung)."
                    ),
                },
            )

    job = await service.create_export_job(
        tenant_id=current_user.tenant_id,
        export_type=data.export_typ,
        from_date=data.zeitraum_von,
        to_date=data.zeitraum_bis,
        format=data.format,
    )
    await db.commit()  # verbrauchte Wiedereroeffnungs-Freigabe persistieren
    return job


@router.get("/jobs", response_model=List[ExportJobResponse])
@limiter.limit(RATE_LIMITS["history"])
async def list_export_jobs(
    request: Request,
    service: ExportService = Depends(get_export_service),
    current_user: TokenPayload = Depends(require_tenant_admin),
):
    """Export-Historie des eigenen Mandanten."""
    return await service.get_export_history(current_user.tenant_id)


@router.get("/jobs/{job_id}", response_model=ExportJobDetailResponse)
@limiter.limit(RATE_LIMITS["history"])
async def get_export_job(
    request: Request,
    job_id: UUID,
    service: ExportService = Depends(get_export_service),
    current_user: TokenPayload = Depends(require_tenant_admin),
    db: AsyncSession = Depends(get_db),
):
    """Job-Details inkl. Protokoll und Archivierung (tenant-scoped)."""
    job = await _get_own_job(service, current_user.tenant_id, job_id)

    protokolle = (await db.execute(
        select(ExportProtokoll)
        .where(ExportProtokoll.export_job_id == job.id)
        .order_by(ExportProtokoll.zeitstempel)
    )).scalars().all()
    archiv = (await db.execute(
        select(ArchivierterExport).where(ArchivierterExport.export_job_id == job.id)
    )).scalar_one_or_none()

    base = ExportJobResponse.model_validate(job)
    return ExportJobDetailResponse(
        **base.model_dump(),
        protokolle=[ExportProtokollResponse.model_validate(p) for p in protokolle],
        archivierung=ArchivierterExportResponse.model_validate(archiv) if archiv else None,
    )


@router.post("/jobs/{job_id}/process", response_model=ExportJobStatusResponse)
@limiter.limit(RATE_LIMITS["export"])
async def process_export_job(
    request: Request,
    job_id: UUID,
    service: ExportService = Depends(get_export_service),
    current_user: TokenPayload = Depends(require_tenant_admin),
    db: AsyncSession = Depends(get_db),
):
    """Verarbeitet den Job synchron (Datei + SHA256 unter EXPORT_DIR)."""
    job = await _get_own_job(service, current_user.tenant_id, job_id)

    processors = {
        "SV_PRUEFUNG": service.export_sv_pruefung,
        "LOHNSTEUER": service.export_lohnsteuer,
        "FKS_ZOLL": service.export_fks_zoll,
    }
    processor = processors.get(job.export_typ)
    if not processor:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail=f"Unbekannter Exporttyp {job.export_typ}")

    try:
        await processor(job.id)
    except Exception:
        raise HTTPException(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Exportverarbeitung fehlgeschlagen (Job-Status FAILED)",
        )

    job.status = "COMPLETED"
    job.abgeschlossen_am = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(job)

    return ExportJobStatusResponse(
        job_id=job.id,
        status=job.status,
        message="Export verarbeitet",
        datei_pfad=job.datei_pfad,
        pruefsumme_sha256=job.pruefsumme_sha256,
        abgeschlossen_am=job.abgeschlossen_am,
    )


@router.get("/jobs/{job_id}/download")
@limiter.limit(RATE_LIMITS["download"])
async def download_export(
    request: Request,
    job_id: UUID,
    service: ExportService = Depends(get_export_service),
    current_user: TokenPayload = Depends(require_tenant_admin),
):
    """Lädt die Exportdatei herunter (Pfad muss unter EXPORT_DIR liegen)."""
    job = await _get_own_job(service, current_user.tenant_id, job_id)
    if not job.datei_pfad:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Export noch nicht verarbeitet")

    path = Path(job.datei_pfad).resolve()
    export_root = Path(settings.EXPORT_DIR).resolve()
    if not path.is_relative_to(export_root):
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Ungültiger Exportpfad")
    if not path.is_file():
        raise HTTPException(status.HTTP_410_GONE, detail="Exportdatei nicht mehr vorhanden")

    return FileResponse(path, filename=path.name)


@router.patch("/jobs/{job_id}", response_model=ExportJobResponse)
async def update_export_job(
    job_id: UUID,
    current_user: TokenPayload = Depends(require_tenant_admin),
):
    """Integritätsfelder werden ausschließlich serverseitig gesetzt (GoBD)."""
    raise HTTPException(
        status.HTTP_501_NOT_IMPLEMENTED,
        detail="Job-Updates sind deaktiviert: Status, datei_pfad und pruefsumme_sha256 werden nur serverseitig gesetzt.",
    )


@router.post("/templates", status_code=status.HTTP_501_NOT_IMPLEMENTED)
async def create_export_template(current_user: TokenPayload = Depends(require_tenant_admin)):
    raise HTTPException(status.HTTP_501_NOT_IMPLEMENTED, detail="Export-Templates sind nicht implementiert (CSV/XML wird ohne Template generiert).")


@router.get("/templates", status_code=status.HTTP_501_NOT_IMPLEMENTED)
async def list_export_templates(current_user: TokenPayload = Depends(require_tenant_admin)):
    raise HTTPException(status.HTTP_501_NOT_IMPLEMENTED, detail="Export-Templates sind nicht implementiert.")


@router.patch("/templates/{template_id}", status_code=status.HTTP_501_NOT_IMPLEMENTED)
async def update_export_template(template_id: UUID, current_user: TokenPayload = Depends(require_tenant_admin)):
    raise HTTPException(status.HTTP_501_NOT_IMPLEMENTED, detail="Export-Templates sind nicht implementiert.")


@router.post("/protokoll", status_code=status.HTTP_501_NOT_IMPLEMENTED)
async def create_export_protokoll(current_user: TokenPayload = Depends(require_tenant_admin)):
    raise HTTPException(status.HTTP_501_NOT_IMPLEMENTED, detail="Protokoll-Einträge werden ausschließlich systemseitig erzeugt (GoBD).")


@router.post("/archive", response_model=ArchivierterExportResponse)
@limiter.limit(RATE_LIMITS["export"])
async def archive_export(
    request: Request,
    job_id: UUID,
    service: ExportService = Depends(get_export_service),
    current_user: TokenPayload = Depends(require_tenant_admin),
):
    """Archiviert einen verarbeiteten Export (10 Jahre Aufbewahrung, GoBD).

    Der Archivpfad kommt serverseitig vom Job — nicht vom Client.
    """
    job = await _get_own_job(service, current_user.tenant_id, job_id)
    if not job.datei_pfad:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Export noch nicht verarbeitet")
    return await service.archive_export(job.id, filepath=job.datei_pfad)


@router.get("/gobd-z1z2z3")
@limiter.limit(RATE_LIMITS["export"])
async def download_gobd_z1z2z3_zip(
    request: Request,
    von: date = Query(..., description="Prüfungszeitraum ab (YYYY-MM-DD)"),
    bis: date = Query(..., description="Prüfungszeitraum bis (YYYY-MM-DD)"),
    current_user: TokenPayload = Depends(require_lohn_oder_pruefer),
    db: AsyncSession = Depends(get_db),
):
    """GoBD Z1/Z2/Z3 Betriebsprüfungs-ZIP (GDPdU index.xml + CSVs + SHA-256-Prüfprotokoll)."""
    if bis < von:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="bis liegt vor von")

    tenant_row = (
        await db.execute(select(Tenant.name).where(Tenant.id == current_user.tenant_id))
    ).scalar_one_or_none()
    mandant = str(tenant_row or "Mandant")

    zip_bytes, digest, row_count = await erstelle_gobd_z_zip(
        db,
        tenant_id=current_user.tenant_id,
        mandant=mandant,
        von=von,
        bis=bis,
    )
    await AuditRepo(db).log(
        tenant_id=current_user.tenant_id,
        user_id=current_user.user_id,
        aktion="gobd_z1z2z3_export",
        entitaet_typ="export",
        entitaet_id=current_user.tenant_id,
        neuer_wert={
            "von": von.isoformat(),
            "bis": bis.isoformat(),
            "sha256": digest,
            "stempel_anzahl": row_count,
        },
        ip_adresse=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent"),
    )
    await db.commit()

    dateiname = f"TimeStamps_GoBD_Z1Z2Z3_{von.isoformat()}_{bis.isoformat()}.zip"
    return Response(
        content=zip_bytes,
        media_type="application/zip",
        headers={
            "Content-Disposition": content_disposition(dateiname),
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store, private",
        },
    )
