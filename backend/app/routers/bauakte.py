"""Wave 3A: Auftrags-Bauakte Router (§5.4) — Stream, Upload, Foto-Annotation/Schwärzung & Raw-Gate."""
from __future__ import annotations

from typing import Any, Dict, Literal, Optional
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    Response,
    UploadFile,
    status,
)
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import TokenPayload, get_current_tenant_id, get_current_user
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.models.wave3a import AuftragDokument
from app.services.bauakte_service import (
    dokument_ordner_aendern,
    dokument_stornieren,
    eintrag_stornieren,
    erstelle_annotation,
    lade_bauakte_uebersicht,
    lade_dokument_bytes,
    lesebestaetigung_hinzufuegen,
    nachricht_erstellen,
    pruefe_auftragszugriff,
    speichere_dokument_direkt,
)
from app.utils.download_headers import content_disposition

router = APIRouter(prefix="/auftraege/{auftrag_id}/bauakte", tags=["Bauakte (Wave 3A)"])


class NachrichtCreate(BaseModel):
    inhalt_text: str = Field(..., min_length=1, max_length=2000)
    sichtbarkeit: Literal["intern", "kundenrelevant"] = "intern"
    titel: Optional[str] = Field(None, max_length=200)


class AnnotationRequest(BaseModel):
    rendered_png_base64: str = Field(..., min_length=32, max_length=16_000_000)
    annotation_json: Dict[str, Any] = Field(default_factory=dict)
    enthaelt_schwaerzung: bool = False


class DokumentOrdnerUpdate(BaseModel):
    ordner: str = Field(..., min_length=1, max_length=80)


@router.get("")
@limiter.limit(RATE_LIMITS["history"])
async def get_bauakte(
    request: Request,
    auftrag_id: UUID,
    include_storniert: bool = Query(False),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Chronologischer Bauakte-Stream (strikt isoliert je Kolonne/Buchung; Lohn/Prüfer 403)."""
    auftrag, is_backoffice = await pruefe_auftragszugriff(
        db, tenant_id=tenant_id, auftrag_id=auftrag_id, current_user=current_user
    )
    rolle = current_user.mitarbeiter.rolle if current_user.mitarbeiter else "mitarbeiter"
    return await lade_bauakte_uebersicht(
        db,
        tenant_id=tenant_id,
        auftrag=auftrag,
        is_backoffice=is_backoffice,
        include_storniert=include_storniert,
        include_audit=True,
        actor_user_id=current_user.user_id,
        actor_role=rolle,
    )


@router.post("/eintraege", status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["create"])
async def post_bauakte_nachricht(
    request: Request,
    auftrag_id: UUID,
    body: NachrichtCreate,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    await pruefe_auftragszugriff(
        db, tenant_id=tenant_id, auftrag_id=auftrag_id, current_user=current_user
    )
    rolle = current_user.mitarbeiter.rolle if current_user.mitarbeiter else "mitarbeiter"
    eintrag = await nachricht_erstellen(
        db,
        tenant_id=tenant_id,
        auftrag_id=auftrag_id,
        actor_user_id=current_user.user_id,
        actor_role=rolle,
        inhalt_text=body.inhalt_text,
        sichtbarkeit=body.sichtbarkeit,
        titel=body.titel,
    )
    await db.commit()
    return {
        "id": str(eintrag.id),
        "typ": eintrag.typ,
        "sichtbarkeit": eintrag.sichtbarkeit,
        "titel": eintrag.titel,
        "inhalt_text": eintrag.inhalt_text,
        "created_at_utc": eintrag.created_at_utc.isoformat(),
    }


@router.delete("/eintraege/{eintrag_id}")
@limiter.limit(RATE_LIMITS["admin"])
async def storno_bauakte_eintrag(
    request: Request,
    auftrag_id: UUID,
    eintrag_id: UUID,
    grund: str = Query(..., min_length=5, max_length=300),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """GoBD Soft-Storno statt physischem Loeschen."""
    _, is_backoffice = await pruefe_auftragszugriff(
        db, tenant_id=tenant_id, auftrag_id=auftrag_id, current_user=current_user
    )
    rolle = current_user.mitarbeiter.rolle if current_user.mitarbeiter else "mitarbeiter"
    eintrag = await eintrag_stornieren(
        db,
        tenant_id=tenant_id,
        auftrag_id=auftrag_id,
        eintrag_id=eintrag_id,
        actor_user_id=current_user.user_id,
        actor_role=rolle,
        is_backoffice=is_backoffice,
        grund=grund,
    )
    await db.commit()
    return {"id": str(eintrag.id), "is_storniert": True, "storno_grund": eintrag.storno_grund}


@router.post("/dokumente", status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["create"])
async def upload_bauakte_dokument(
    request: Request,
    auftrag_id: UUID,
    file: UploadFile = File(...),
    sichtbarkeit: str = Form("intern"),
    titel: Optional[str] = Form(None),
    ordner: str = Form("Allgemein"),
    enthaelt_schwaerzung: bool = Form(False),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Upload von JPEG/PNG/WebP/PDF mit strikter Magic-Byte-Pruefung, Ordner & Pillow-EXIF-Strip."""
    await pruefe_auftragszugriff(
        db, tenant_id=tenant_id, auftrag_id=auftrag_id, current_user=current_user
    )
    rolle = current_user.mitarbeiter.rolle if current_user.mitarbeiter else "mitarbeiter"
    raw_bytes = await file.read()
    dok, eintrag = await speichere_dokument_direkt(
        db,
        tenant_id=tenant_id,
        auftrag_id=auftrag_id,
        uploaded_by=current_user.user_id,
        filename=file.filename or "upload",
        raw_bytes=raw_bytes,
        sichtbarkeit=sichtbarkeit,
        titel=titel,
        ordner=ordner,
        actor_role=rolle,
        enthaelt_schwaerzung=enthaelt_schwaerzung,
    )
    await db.commit()
    return {
        "dokument_id": str(dok.id),
        "eintrag_id": str(eintrag.id),
        "datei_typ": dok.datei_typ,
        "datei_name": dok.datei_name,
        "mime_type": dok.mime_type,
        "ordner": dok.ordner,
        "raw_sha256": dok.raw_sha256,
        "enthaelt_schwaerzung": dok.enthaelt_schwaerzung,
    }


@router.patch("/dokumente/{dok_id}")
@limiter.limit(RATE_LIMITS["create"])
async def patch_bauakte_dokument_ordner(
    request: Request,
    auftrag_id: UUID,
    dok_id: UUID,
    body: DokumentOrdnerUpdate,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Verschiebt ein aktives Bauakte-Dokument GoBD-nachvollziehbar in einen Ordner."""
    _, is_backoffice = await pruefe_auftragszugriff(
        db, tenant_id=tenant_id, auftrag_id=auftrag_id, current_user=current_user
    )
    rolle = current_user.mitarbeiter.rolle if current_user.mitarbeiter else "mitarbeiter"
    dok = await dokument_ordner_aendern(
        db,
        tenant_id=tenant_id,
        auftrag_id=auftrag_id,
        dok_id=dok_id,
        ordner=body.ordner,
        actor_user_id=current_user.user_id,
        actor_role=rolle,
        is_backoffice=is_backoffice,
    )
    await db.commit()
    return {"dokument_id": str(dok.id), "ordner": dok.ordner}


@router.delete("/dokumente/{dok_id}")
@limiter.limit(RATE_LIMITS["admin"])
async def storno_bauakte_dokument(
    request: Request,
    auftrag_id: UUID,
    dok_id: UUID,
    grund: str = Query(..., min_length=5, max_length=300),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """GoBD Soft-Storno eines fehlerhaften Uploads inkl. Audit-Eintrag."""
    _, is_backoffice = await pruefe_auftragszugriff(
        db, tenant_id=tenant_id, auftrag_id=auftrag_id, current_user=current_user
    )
    rolle = current_user.mitarbeiter.rolle if current_user.mitarbeiter else "mitarbeiter"
    dok = await dokument_stornieren(
        db,
        tenant_id=tenant_id,
        auftrag_id=auftrag_id,
        dok_id=dok_id,
        actor_user_id=current_user.user_id,
        actor_role=rolle,
        is_backoffice=is_backoffice,
        grund=grund,
    )
    await db.commit()
    return {
        "id": str(dok.id),
        "is_storniert": True,
        "storno_grund": dok.storno_grund,
        "storniert_am": dok.storniert_am.isoformat() if dok.storniert_am else None,
    }


@router.post("/dokumente/{dok_id}/annotation")
@limiter.limit(RATE_LIMITS["create"])
async def annotate_bauakte_foto(
    request: Request,
    auftrag_id: UUID,
    dok_id: UUID,
    body: AnnotationRequest,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Speichert eingebrannte Foto-Markierungen/DSGVO-Schwaerzung neben unveraendertem Rohbild."""
    await pruefe_auftragszugriff(
        db, tenant_id=tenant_id, auftrag_id=auftrag_id, current_user=current_user
    )
    rolle = current_user.mitarbeiter.rolle if current_user.mitarbeiter else "mitarbeiter"
    dok = await erstelle_annotation(
        db,
        tenant_id=tenant_id,
        auftrag_id=auftrag_id,
        dok_id=dok_id,
        rendered_png_base64=body.rendered_png_base64,
        annotation_json=body.annotation_json,
        enthaelt_schwaerzung=body.enthaelt_schwaerzung,
        actor_user_id=current_user.user_id,
        actor_role=rolle,
    )
    await db.commit()
    return {
        "dokument_id": str(dok.id),
        "preview_sha256": dok.preview_sha256,
        "raw_sha256": dok.raw_sha256,
        "enthaelt_schwaerzung": dok.enthaelt_schwaerzung,
    }


@router.post("/dokumente/{dok_id}/lesebestaetigung")
@limiter.limit(RATE_LIMITS["create"])
async def post_lesebestaetigung(
    request: Request,
    auftrag_id: UUID,
    dok_id: UUID,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    await pruefe_auftragszugriff(
        db, tenant_id=tenant_id, auftrag_id=auftrag_id, current_user=current_user
    )
    name = current_user.mitarbeiter.name if current_user.mitarbeiter else "Mitarbeiter"
    liste = await lesebestaetigung_hinzufuegen(
        db,
        tenant_id=tenant_id,
        auftrag_id=auftrag_id,
        dok_id=dok_id,
        user_id=current_user.user_id,
        user_name=name,
    )
    await db.commit()
    return {"dokument_id": str(dok_id), "lesebestaetigungen": liste}


async def _load_dok(
    db: AsyncSession, tenant_id: UUID, auftrag_id: UUID, dok_id: UUID
) -> AuftragDokument:
    dok = (
        await db.execute(
            select(AuftragDokument).where(
                AuftragDokument.tenant_id == tenant_id,
                AuftragDokument.auftrag_id == auftrag_id,
                AuftragDokument.id == dok_id,
                AuftragDokument.is_storniert.is_(False),
            )
        )
    ).scalar_one_or_none()
    if dok is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Dokument nicht gefunden")
    return dok


@router.get("/dokumente/{dok_id}/file")
@limiter.limit(RATE_LIMITS["download"])
async def download_bauakte_file(
    request: Request,
    auftrag_id: UUID,
    dok_id: UUID,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    await pruefe_auftragszugriff(
        db, tenant_id=tenant_id, auftrag_id=auftrag_id, current_user=current_user
    )
    dok = await _load_dok(db, tenant_id, auftrag_id, dok_id)
    rolle = current_user.mitarbeiter.rolle if current_user.mitarbeiter else "mitarbeiter"
    content, mime, filename = lade_dokument_bytes(dok, variant="file", actor_role=rolle)
    return Response(
        content=content,
        media_type=mime,
        headers={
            "Content-Disposition": content_disposition(filename),
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'none'; sandbox",
            "Cache-Control": "no-store, private",
        },
    )


@router.get("/dokumente/{dok_id}/raw")
@limiter.limit(RATE_LIMITS["download"])
async def download_bauakte_raw(
    request: Request,
    auftrag_id: UUID,
    dok_id: UUID,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Liefert unveraendertes Rohbild (403 fuer Feldrollen sobald DSGVO-Schwaerzung vorliegt)."""
    await pruefe_auftragszugriff(
        db, tenant_id=tenant_id, auftrag_id=auftrag_id, current_user=current_user
    )
    dok = await _load_dok(db, tenant_id, auftrag_id, dok_id)
    rolle = current_user.mitarbeiter.rolle if current_user.mitarbeiter else "mitarbeiter"
    content, mime, filename = lade_dokument_bytes(dok, variant="raw", actor_role=rolle)
    return Response(
        content=content,
        media_type=mime,
        headers={
            "Content-Disposition": content_disposition(f"RAW_{filename}"),
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'none'; sandbox",
            "Cache-Control": "no-store, private",
        },
    )
