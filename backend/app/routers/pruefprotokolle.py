"""Handwerker-Checklisten & Prüfprotokolle Router (TRBS 2121, Brandschutz, BGB/VOB, DGUV V3)."""
from __future__ import annotations

from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status

from app.core.auth import TokenPayload, get_current_tenant_id, get_current_user
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.services.pruefprotokoll_pdf import render_pruefprotokoll_pdf
from app.services.pruefprotokoll_vorlagen import (
    KategorieTyp,
    PruefprotokollPruefRequest,
    PruefprotokollPruefResponse,
    PruefprotokollVorlage,
    PruefprotokollVorlagenService,
)
from app.utils.download_headers import content_disposition

router = APIRouter(prefix="/pruefprotokolle", tags=["Prüfprotokolle"])


def _ensure_write_allowed(current_user: TokenPayload) -> None:
    rolle = getattr(getattr(current_user, "mitarbeiter", None), "rolle", None)
    if rolle == "pruefer_readonly":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Read-only role: writes are not permitted",
        )


@router.get("/vorlagen", response_model=List[PruefprotokollVorlage])
@limiter.limit(RATE_LIMITS["history"])
async def list_pruefprotokoll_vorlagen(
    request: Request,
    kategorie: Optional[KategorieTyp] = Query(None),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: UUID = Depends(get_current_tenant_id),
):
    """Liefert alle typisierten Handwerker-Prüfprotokoll-Vorlagen."""
    _ = (current_user, tenant_id)
    service = PruefprotokollVorlagenService()
    return service.liste_vorlagen(kategorie=kategorie)


@router.get("/vorlagen/{schluessel}", response_model=PruefprotokollVorlage)
@limiter.limit(RATE_LIMITS["history"])
async def get_pruefprotokoll_vorlage(
    request: Request,
    schluessel: str,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: UUID = Depends(get_current_tenant_id),
):
    """Liefert eine einzelne Prüfprotokoll-Vorlage anhand ihres Schlüssels."""
    _ = (current_user, tenant_id)
    service = PruefprotokollVorlagenService()
    vorlage = service.hole_vorlage(schluessel)
    if vorlage is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Prüfprotokoll-Vorlage '{schluessel}' nicht gefunden",
        )
    return vorlage


@router.post("/pruefen", response_model=PruefprotokollPruefResponse)
@limiter.limit(RATE_LIMITS["create"])
async def pruefe_pruefprotokoll(
    request: Request,
    body: PruefprotokollPruefRequest,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: UUID = Depends(get_current_tenant_id),
):
    """Validiert Pflichtfelder, Checklisten-Antworten & Sperrvermerke und liefert Export-Strukturen."""
    _ensure_write_allowed(current_user)
    service = PruefprotokollVorlagenService()
    try:
        return service.pruefe_und_exportiere(
            body,
            tenant_id=tenant_id,
            actor_user_id=current_user.user_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/export/pdf")
@limiter.limit(RATE_LIMITS["export"])
async def exportiere_pruefprotokoll_pdf(
    request: Request,
    body: PruefprotokollPruefRequest,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: UUID = Depends(get_current_tenant_id),
):
    """Erzeugt ein deterministisches A4-PDF für das übergebene Prüfprotokoll."""
    _ensure_write_allowed(current_user)
    service = PruefprotokollVorlagenService()
    try:
        body_mit_export = body.model_copy(update={"include_export": True})
        ergebnis = service.pruefe_und_exportiere(
            body_mit_export,
            tenant_id=tenant_id,
            actor_user_id=current_user.user_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    assert ergebnis.exporte is not None
    pdf_bytes = render_pruefprotokoll_pdf(ergebnis.exporte.pdf_struktur)
    dateiname = f"pruefprotokoll_{body.vorlage_schluessel}_{ergebnis.protokoll_id[:8]}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": content_disposition(dateiname)},
    )
