"""
TimeStamps Backend - Analytics-Router (Wochen-/Monatsauswertung)

GET /analytics/uebersicht liefert Soll/Ist/Saldo, kumulativen Saldo,
Zuschlagsstunden und ArbZG-Ampel je Mitarbeiter plus die Verlaufsserie.

Sichtbarkeit (im Service erzwungen): admin = Mandant, kolonnenfuehrer =
eigene Kolonne + selbst, mitarbeiter = selbst. Die Mitarbeiterliste ist
paginiert (limit/offset); Summe und Serie umfassen immer den gesamten
erlaubten Bereich, damit die Kennzahlen nicht von der Seitengroesse
abhaengen.
"""
from datetime import date, datetime, timezone
from typing import Literal, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import TokenPayload, get_current_tenant_id, get_current_user
from app.core.berechtigungen import has_override, resolve_berechtigungen
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.repositories.audit_repo import AuditRepo
from app.schemas.analytics import (
    AnalyticsMitarbeiterResponse,
    AnalyticsSerienPunktResponse,
    AnalyticsSummeResponse,
    AnalyticsUebersichtResponse,
    AnalyticsZeitraumResponse,
    ZeitkarteResponse,
)
from app.services.analytics_service import AnalyticsService
from app.services.auswertung_portfolio_service import (
    export_arbeitsnachweis,
    export_fehlzeitenstatistik,
    export_leistungsnachweis,
    lade_arbeitsnachweis,
    lade_fehlzeitenstatistik,
    lade_leistungsnachweis,
)
from app.services.zeitkarte_pdf import zeitkarte_pdf
from app.services.zeitkarte_service import lade_zeitkarte
from app.routers.analytics_common import lade_bericht
from app.utils.download_headers import content_disposition

router = APIRouter(prefix="/analytics", tags=["Analytics"])


def get_analytics_service(db: AsyncSession = Depends(get_db)) -> AnalyticsService:
    return AnalyticsService(db)


def _check_analytics_permission(current_user: TokenPayload, *, need_export: bool = False) -> None:
    actor = getattr(current_user, "mitarbeiter", None)
    if actor is None:
        return
    perms = resolve_berechtigungen(actor)
    if has_override(actor, "auswertung_sichtbarkeit") and perms.auswertung_sichtbarkeit == "keine":
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Keine Auswertungs-Berechtigung")
    if need_export and has_override(actor, "auswertung_export") and not perms.auswertung_export:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Keine Export-Berechtigung")


@router.get("/uebersicht", response_model=AnalyticsUebersichtResponse)
@limiter.limit(RATE_LIMITS["history"])
async def get_uebersicht(
    request: Request,
    zeitraum: Literal["woche", "monat"] = Query(
        "monat", description="Auswertungsraster"
    ),
    stichtag: Optional[date] = Query(
        None, description="Bezugstag (Default: heute, Europe/Berlin)"
    ),
    user_id: Optional[UUID] = Query(
        None, description="mitarbeiter.id; ohne Angabe der erlaubte Bereich"
    ),
    kolonne_id: Optional[UUID] = Query(None, description="auf eine Kolonne begrenzen"),
    limit: int = Query(50, ge=1, le=200, description="Seitengroesse der Mitarbeiterliste"),
    offset: int = Query(0, ge=0, description="Offset der Mitarbeiterliste"),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: UUID = Depends(get_current_tenant_id),
    service: AnalyticsService = Depends(get_analytics_service),
):
    """KPI-Kennzahlen + Verlaufsserie fuer Woche oder Monat."""
    _check_analytics_permission(current_user)
    bericht = await lade_bericht(
        service,
        tenant_id=tenant_id,
        current_user=current_user,
        zeitraum_typ=zeitraum,
        stichtag=stichtag,
        user_id=user_id,
        kolonne_id=kolonne_id,
    )
    seite = bericht.kennzahlen[offset:offset + limit]
    return AnalyticsUebersichtResponse(
        zeitraum=AnalyticsZeitraumResponse(
            typ=bericht.zeitraum_typ,
            label=bericht.zeitraum_label,
            von=bericht.von,
            bis=bericht.bis,
        ),
        kennzahlen=[AnalyticsMitarbeiterResponse.model_validate(k) for k in seite],
        summe=AnalyticsSummeResponse.model_validate(bericht.summe),
        serie=[AnalyticsSerienPunktResponse.model_validate(p) for p in bericht.serie],
        hinweise=list(bericht.hinweise),
        gesamt_mitarbeiter=bericht.gesamt_mitarbeiter,
        limit=limit,
        offset=offset,
    )


@router.get("/zeitkarte", response_model=ZeitkarteResponse)
@limiter.limit(RATE_LIMITS["history"])
async def get_zeitkarte(
    request: Request,
    zeitraum: Literal["woche", "monat"] = Query(
        "monat", description="Wochenzeitkarte oder Monatszeitkarte"
    ),
    stichtag: Optional[date] = Query(
        None, description="Bezugstag (Default: heute, Europe/Berlin)"
    ),
    user_id: Optional[UUID] = Query(
        None, description="Mitarbeiter-ID (Admin/Kolonnenfuehrer im Scope; Mitarbeiter nur selbst)"
    ),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Wochenzeitkarte oder Monatszeitkarte pro Mitarbeiter inkl. Lohn-Vorbereitungs-Summen."""
    _check_analytics_permission(current_user)
    try:
        daten = await lade_zeitkarte(
            db,
            tenant_id=tenant_id,
            current_user=current_user,
            zeitraum_typ=zeitraum,
            stichtag=stichtag,
            user_id=user_id,
        )
    except LookupError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=str(exc))
    except PermissionError as exc:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(exc))
    return ZeitkarteResponse.model_validate(daten)


@router.get("/zeitkarte/pdf")
@limiter.limit(RATE_LIMITS["export"])
async def get_zeitkarte_pdf(
    request: Request,
    zeitraum: Literal["woche", "monat"] = Query("monat"),
    stichtag: Optional[date] = Query(None),
    user_id: Optional[UUID] = Query(None),
    modus: Literal["bewertet", "rohstempel"] = Query("bewertet"),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: UUID = Depends(get_current_tenant_id),
    service: AnalyticsService = Depends(get_analytics_service),
    db: AsyncSession = Depends(get_db),
):
    """Druckfertiges A4-PDF der Zeitkarte (Rohstempel oder Bewertet) inkl. Unterschriftszeilen."""
    _check_analytics_permission(current_user, need_export=True)
    try:
        daten = await lade_zeitkarte(
            db,
            tenant_id=tenant_id,
            current_user=current_user,
            zeitraum_typ=zeitraum,
            stichtag=stichtag,
            user_id=user_id,
        )
    except LookupError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=str(exc))
    except PermissionError as exc:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(exc))

    mandant = await service.lade_tenant_name(tenant_id)
    pdf_bytes = zeitkarte_pdf(
        daten,
        mandant=mandant,
        modus=modus,
        erstellt_am=datetime.now(timezone.utc),
    )
    ma_slug = (daten["mitarbeiter"].get("name") or "Mitarbeiter").replace(" ", "_")
    dateiname = f"TimeStamps_Zeitkarte_{ma_slug}_{daten['zeitraum']['von']}_{modus}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": content_disposition(dateiname),
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store, private",
        },
    )


def _portfolio_export_response(
    inhalt: bytes, fmt: str, prefix: str, von: str, bis: str
) -> Response:
    media = {
        "csv": "text/csv; charset=utf-8",
        "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "pdf": "application/pdf",
    }[fmt]
    return Response(
        content=inhalt,
        media_type=media,
        headers={
            "Content-Disposition": content_disposition(f"{prefix}_{von}_{bis}.{fmt}"),
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store, private",
        },
    )


@router.get("/arbeitsnachweis")
@limiter.limit(RATE_LIMITS["history"])
async def get_arbeitsnachweis(
    request: Request,
    von_datum: Optional[date] = Query(None),
    bis_datum: Optional[date] = Query(None),
    user_id: Optional[UUID] = Query(None),
    kolonne_id: Optional[UUID] = Query(None),
    format: Literal["json", "csv", "xlsx", "pdf"] = Query("json"),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Arbeitsnachweis ueber freien Datumsbereich (1 oder alle Mitarbeiter) in JSON/CSV/XLSX/PDF."""
    _check_analytics_permission(current_user, need_export=(format != "json"))
    try:
        daten = await lade_arbeitsnachweis(
            db,
            tenant_id=tenant_id,
            current_user=current_user,
            von_datum=von_datum,
            bis_datum=bis_datum,
            user_id=user_id,
            kolonne_id=kolonne_id,
        )
    except LookupError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=str(exc))
    except PermissionError as exc:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(exc))
    if format == "json":
        return daten
    inhalt = export_arbeitsnachweis(daten, format)
    await AuditRepo(db).log(
        tenant_id=tenant_id,
        user_id=current_user.user_id,
        aktion="arbeitsnachweis_export",
        entitaet_typ="analytics",
        entitaet_id=current_user.user_id,
        neuer_wert={"format": format, **daten["zeitraum"]},
    )
    await db.commit()
    return _portfolio_export_response(
        inhalt, format, "TimeStamps_Arbeitsnachweis", daten["zeitraum"]["von"], daten["zeitraum"]["bis"]
    )


@router.get("/leistungsnachweis")
@limiter.limit(RATE_LIMITS["history"])
async def get_leistungsnachweis(
    request: Request,
    von_datum: Optional[date] = Query(None),
    bis_datum: Optional[date] = Query(None),
    bereich: Literal["laufend", "abgeschlossen", "alle"] = Query("laufend"),
    auftrag_id: Optional[UUID] = Query(None),
    kolonne_id: Optional[UUID] = Query(None),
    user_id: Optional[UUID] = Query(None),
    modus: Literal["kompakt", "detail"] = Query("detail"),
    format: Literal["json", "csv", "xlsx", "pdf"] = Query("json"),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Auftragsbezogener Leistungsnachweis (Kompakt/Detail) inkl. Budget-Ist, Bautagesberichten & VMA."""
    _check_analytics_permission(current_user, need_export=(format != "json"))
    try:
        daten = await lade_leistungsnachweis(
            db,
            tenant_id=tenant_id,
            current_user=current_user,
            von_datum=von_datum,
            bis_datum=bis_datum,
            bereich=bereich,
            auftrag_id=auftrag_id,
            kolonne_id=kolonne_id,
            user_id=user_id,
            modus=modus,
        )
    except LookupError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=str(exc))
    except PermissionError as exc:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(exc))
    if format == "json":
        return daten
    inhalt = export_leistungsnachweis(daten, format)
    await AuditRepo(db).log(
        tenant_id=tenant_id,
        user_id=current_user.user_id,
        aktion="leistungsnachweis_export",
        entitaet_typ="auftrag",
        entitaet_id=auftrag_id or current_user.user_id,
        neuer_wert={"format": format, "bereich": bereich, **daten["zeitraum"]},
    )
    await db.commit()
    return _portfolio_export_response(
        inhalt, format, "TimeStamps_Leistungsnachweis", daten["zeitraum"]["von"], daten["zeitraum"]["bis"]
    )


@router.get("/fehlzeiten")
@limiter.limit(RATE_LIMITS["history"])
async def get_fehlzeitenstatistik(
    request: Request,
    von_datum: Optional[date] = Query(None),
    bis_datum: Optional[date] = Query(None),
    user_id: Optional[UUID] = Query(None),
    kolonne_id: Optional[UUID] = Query(None),
    kategorie: Literal["alle", "urlaub", "krank", "ausgleich", "sonstige"] = Query("alle"),
    format: Literal["json", "csv", "xlsx", "pdf"] = Query("json"),
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Fehlzeitenstatistik (Urlaub, Krank LFZ/ohne LFZ, ÜA, Quote, Bradford-Faktor, Zeitreihe)."""
    _check_analytics_permission(current_user, need_export=(format != "json"))
    try:
        daten = await lade_fehlzeitenstatistik(
            db,
            tenant_id=tenant_id,
            current_user=current_user,
            von_datum=von_datum,
            bis_datum=bis_datum,
            user_id=user_id,
            kolonne_id=kolonne_id,
            kategorie=kategorie,
        )
    except LookupError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=str(exc))
    except PermissionError as exc:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(exc))
    if format == "json":
        return daten
    inhalt = export_fehlzeitenstatistik(daten, format)
    await AuditRepo(db).log(
        tenant_id=tenant_id,
        user_id=current_user.user_id,
        aktion="fehlzeitenstatistik_export",
        entitaet_typ="antrag",
        entitaet_id=user_id or current_user.user_id,
        neuer_wert={"format": format, "kategorie": kategorie, **daten["zeitraum"]},
    )
    await db.commit()
    return _portfolio_export_response(
        inhalt, format, "TimeStamps_Fehlzeitenstatistik", daten["zeitraum"]["von"], daten["zeitraum"]["bis"]
    )
