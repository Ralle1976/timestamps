"""
TimeStamps Backend - Lohn-Export Router (MS 5)

Administrator-Endpunkte fuer Exportlaeufe mit Festschreibung:

  GET    /lohn-export/profile          Profile + Spaltenvorschau
  POST   /lohn-export/vorschau         Dry-Run-Pruefbericht (bucht nichts)
  POST   /lohn-export/laeufe           Lauf festschreiben
  GET    /lohn-export/laeufe           Historie
  GET    /lohn-export/laeufe/{id}      Lauf + Positionen
  GET    /lohn-export/laeufe/{id}/datei  Datei-Download (Pruefsummen-Kontrolle)
  GET/PUT /lohn-export/mappings        Mandanten-Mapping

Alle Endpunkte sind admin-only und strikt mandantengetrennt.
"""
from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import TokenPayload, get_current_tenant_id, require_tenant_admin
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.repositories.audit_repo import AuditRepo
from app.repositories.export_batch_repo import ExportBatchRepo
from app.schemas.lohn_export import (
    ExportBatchKurz,
    LohnExportLauf,
    LohnExportRequest,
    LohnExportVorschau,
    MappingListe,
)
from app.services import dach_csv
from app.services.lohn_export_profile import (
    FormatUngueltig,
    get_profil,
    profil_katalog,
)
from app.services.lohn_export_service import LohnExportService
from app.services.lohnart_mapping import MappingZeile, datev_standard_mapping, validiere_mapping
from app.utils.download_headers import content_disposition

router = APIRouter(prefix="/lohn-export", tags=["Lohn-Export"])


def _service(db: AsyncSession = Depends(get_db)) -> LohnExportService:
    return LohnExportService(db)


def _profil(request: LohnExportRequest):
    profil = get_profil(request.profil)
    if profil is None:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            detail=f"Unbekanntes Exportprofil {request.profil!r}",
        )
    return profil


def _custom_profil(request: LohnExportRequest):
    if request.custom_profil is None:
        return None
    config = request.custom_profil
    return dach_csv.baue_profil(
        code="CUSTOM_CSV",
        name=config.name,
        encoding=config.encoding,
        trennzeichen=config.trennzeichen,
        dezimal=config.dezimal,
        datum_format=config.datum_format,
        kopfzeile=config.kopfzeile,
        spalten=[(spalte.kopf, spalte.feld) for spalte in config.spalten],
    )


def _kopfdaten(request: LohnExportRequest):
    from app.services.lohn_export_profile import Kopfdaten

    return Kopfdaten(
        beraternummer=request.beraternummer or "0",
        mandantennummer=request.mandantennummer or "0",
        mandant=request.mandant or "",
    )


def _batch_kurz(batch) -> ExportBatchKurz:
    return ExportBatchKurz(
        id=str(batch.id),
        batch_nummer=batch.batch_nummer,
        profil_code=batch.profil_code,
        format_code=batch.format_code,
        zeitraum_von=batch.zeitraum_von.isoformat(),
        zeitraum_bis=batch.zeitraum_bis.isoformat(),
        lauf_typ=batch.lauf_typ,
        status=batch.status,
        positionen_anzahl=batch.positionen_anzahl,
        summe_wert=str(batch.summe_wert),
        datei_name=batch.datei_name,
        pruefsumme_sha256=batch.pruefsumme_sha256,
        erstellt_am=batch.erstellt_am.isoformat(),
    )


@router.get("/profile")
@limiter.limit(RATE_LIMITS["history"])
async def profile(
    request: Request,
    current_user: TokenPayload = Depends(require_tenant_admin),
):
    """Verfuegbare Profile inkl. CSV-Spalten (fuer die Oberflaeche)."""
    return {"profile": profil_katalog(), "api_version": "v1"}


@router.post("/vorschau", response_model=LohnExportVorschau)
@limiter.limit(RATE_LIMITS["export"])
async def vorschau(
    request: Request,
    data: LohnExportRequest,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: UUID = Depends(get_current_tenant_id),
    service: LohnExportService = Depends(_service),
):
    """Dry-Run: zeigt Delta und Formatpruefung, ohne festzuschreiben."""
    profil = _profil(data)
    try:
        return await service.vorschau(
            tenant_id=tenant_id,
            current_user=current_user,
            profil=profil,
            zeitraum_typ=data.zeitraum,
            stichtag=data.stichtag,
            user_id=data.user_id,
            kolonne_id=data.kolonne_id,
            modus=data.modus,
            mit_abwesenheiten=data.mit_abwesenheiten,
            kopf=_kopfdaten(data),
            custom_profil=_custom_profil(data),
        )
    except LookupError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status.HTTP_403_FORBIDDEN, str(exc)) from exc


@router.post("/laeufe", response_model=LohnExportLauf, status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["export"])
async def lauf_festschreiben(
    request: Request,
    data: LohnExportRequest,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
    service: LohnExportService = Depends(_service),
):
    """Festschreibung: erzeugt die Datei und bucht das Ledger (atomar)."""
    profil = _profil(data)
    try:
        batch, ergebnis = await service.lauf(
            tenant_id=tenant_id,
            current_user=current_user,
            profil=profil,
            zeitraum_typ=data.zeitraum,
            stichtag=data.stichtag,
            user_id=data.user_id,
            kolonne_id=data.kolonne_id,
            modus=data.modus,
            mit_abwesenheiten=data.mit_abwesenheiten,
            kopf=_kopfdaten(data),
            custom_profil=_custom_profil(data),
            notiz=data.notiz,
        )
    except FormatUngueltig as exc:
        await db.rollback()
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            detail={"meldung": "Formatpruefung fehlgeschlagen", "fehler": exc.fehler},
        ) from exc
    except LookupError as exc:
        await db.rollback()
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except PermissionError as exc:
        await db.rollback()
        raise HTTPException(status.HTTP_403_FORBIDDEN, str(exc)) from exc

    if batch is not None:
        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="lohn_export_festgeschrieben",
            entitaet_typ="export_batch",
            entitaet_id=batch.id,
            neuer_wert={
                "profil": batch.profil_code,
                "zeitraum_von": batch.zeitraum_von.isoformat(),
                "zeitraum_bis": batch.zeitraum_bis.isoformat(),
                "lauf_typ": batch.lauf_typ,
                "positionen": batch.positionen_anzahl,
                "summe_wert": str(batch.summe_wert),
                "pruefsumme": batch.pruefsumme_sha256,
            },
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
    await db.commit()
    return ergebnis


@router.get("/laeufe", response_model=List[ExportBatchKurz])
@limiter.limit(RATE_LIMITS["history"])
async def laeufe(
    request: Request,
    limit: int = 50,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Export-Historie des Mandanten (neueste zuerst)."""
    rows = await ExportBatchRepo(db).liste(tenant_id, limit=max(1, min(limit, 200)))
    return [_batch_kurz(batch) for batch in rows]


@router.get("/laeufe/{batch_id}")
@limiter.limit(RATE_LIMITS["history"])
async def lauf_detail(
    request: Request,
    batch_id: UUID,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Lauf mit allen festgeschriebenen Positionen."""
    batch = await ExportBatchRepo(db).hole_batch(tenant_id, batch_id)
    if batch is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Exportlauf nicht gefunden")
    items = await ExportBatchRepo(db).hole_items(tenant_id, batch_id)
    return {
        "batch": _batch_kurz(batch),
        "positionen": [
            {
                "personalnummer": item.personalnummer,
                "lohnart": item.lohnart,
                "bezeichnung": item.bezeichnung,
                "kostenstelle": item.kostenstelle,
                "wert": str(item.wert),
                "voll_wert": str(item.voll_wert),
                "korrektur_typ": item.korrektur_typ,
            }
            for item in items
        ],
    }


@router.get("/laeufe/{batch_id}/datei")
@limiter.limit(RATE_LIMITS["download"])
async def lauf_datei(
    request: Request,
    batch_id: UUID,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: UUID = Depends(get_current_tenant_id),
    service: LohnExportService = Depends(_service),
):
    """Ausgelieferte Datei; die Pruefsumme muss zur Festschreibung passen."""
    try:
        batch, inhalt = await service.datei(tenant_id, batch_id)
    except LookupError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status.HTTP_410_GONE, str(exc)) from exc
    except FormatUngueltig as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, "; ".join(exc.fehler)) from exc

    return Response(
        content=inhalt,
        media_type="application/octet-stream",
        headers={
            "Content-Disposition": content_disposition(batch.datei_name or "export.dat"),
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store, private",
        },
    )


@router.get("/laeufe/{batch_id}/standard-ini")
@limiter.limit(RATE_LIMITS["download"])
async def lauf_standard_ini(
    request: Request,
    batch_id: UUID,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: UUID = Depends(get_current_tenant_id),
    service: LohnExportService = Depends(_service),
):
    """Steuerdatei eines DATEV-LuG-Laufs (Standard.ini)."""
    try:
        _, inhalt = await service.standard_ini(tenant_id, batch_id)
    except LookupError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status.HTTP_410_GONE, str(exc)) from exc

    return Response(
        content=inhalt,
        media_type="text/plain; charset=windows-1252",
        headers={
            "Content-Disposition": content_disposition("Standard.ini"),
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store, private",
        },
    )


@router.get("/mappings")
@limiter.limit(RATE_LIMITS["history"])
async def mappings_lesen(
    request: Request,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Mandantenregeln plus DATEV-Standard (Transparenz fuer die Buchhaltung)."""
    rows = await ExportBatchRepo(db).hole_mandant_mappings(tenant_id)
    return {
        "mandant": [
            {
                "quelle": row.quelle,
                "ziel_schluessel": row.ziel_schluessel,
                "ziel_bezeichnung": row.ziel_bezeichnung,
                "kostenstelle": row.kostenstelle,
                "gueltig_ab": row.gueltig_ab.isoformat() if row.gueltig_ab else None,
                "gueltig_bis": row.gueltig_bis.isoformat() if row.gueltig_bis else None,
                "aktiv": row.aktiv,
            }
            for row in rows
        ],
        "standard": [
            {
                "quelle": zeile.quelle,
                "ziel_schluessel": zeile.ziel_schluessel,
                "ziel_bezeichnung": zeile.ziel_bezeichnung,
                "kostenstelle": zeile.kostenstelle,
            }
            for zeile in datev_standard_mapping()
        ],
    }


@router.put("/mappings")
@limiter.limit(RATE_LIMITS["update"])
async def mappings_schreiben(
    request: Request,
    data: MappingListe,
    current_user: TokenPayload = Depends(require_tenant_admin),
    tenant_id: UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Ersetzt die Mandantenregeln vollstaendig (PUT-Semantik)."""
    regeln = [
        MappingZeile(
            quelle=eintrag.quelle,
            ziel_schluessel=eintrag.ziel_schluessel,
            ziel_bezeichnung=eintrag.ziel_bezeichnung,
            kostenstelle=eintrag.kostenstelle,
            gueltig_ab=eintrag.gueltig_ab,
            gueltig_bis=eintrag.gueltig_bis,
            aktiv=eintrag.aktiv,
        )
        for eintrag in data.regeln
    ]
    fehler = [
        f"{regel.quelle}: {meldung}"
        for regel in regeln
        for meldung in validiere_mapping(regel)
    ]
    if fehler:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"meldung": "Mapping ungueltig", "fehler": fehler},
        )

    repo = ExportBatchRepo(db)
    bestehende = await repo.hole_mandant_mappings(tenant_id)
    alt = [{"quelle": row.quelle, "ziel": row.ziel_schluessel} for row in bestehende]
    await repo.ersetze_mandant_mapping(tenant_id, regeln)

    await AuditRepo(db).log(
        tenant_id=tenant_id,
        user_id=current_user.user_id,
        aktion="lohnart_mapping_aktualisiert",
        entitaet_typ="lohnart_mapping",
        entitaet_id=tenant_id,
        alt_wert={"regeln": alt},
        neuer_wert={"regeln": [{"quelle": r.quelle, "ziel": r.ziel_schluessel} for r in regeln]},
        ip_adresse=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent"),
    )
    await db.commit()
    return {"ok": True, "regeln": len(regeln)}
