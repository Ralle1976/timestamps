"""
TimeStamps Backend - Auftrags-Leistungen Router (MS 6)

GAEB-Leistungsverzeichnisse je Auftrag: Ansehen, Import (DA81/DA83/DA86,
Replace-Semantik), Leeren. Eigenstaendiger Router (statt Anhang an
auftraege.py), damit die File-Size-Governance eingehalten bleibt.

Persistenz: Repo-Pattern — AuditLog atomar in derselben Transaktion,
Commit uebernimmt der Router.
"""
import uuid

import structlog
from fastapi import (
    APIRouter, Depends, File, HTTPException, Request, UploadFile, status
)
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import (
    TokenPayload, get_current_tenant_id, get_current_user, require_admin
)
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.repositories.audit_repo import AuditRepo
from app.repositories.leistung_repo import LeistungRepo
from app.routers.auftraege_helfer import pruefe_auftrag_sichtbar
from app.schemas.leistung import AuftragLeistungResponse, GaebImportErgebnis
from app.services.gaeb_import import GaebFormatFehler, GaebPosition, parse_gaeb

logger = structlog.get_logger()

router = APIRouter(prefix="/auftraege/{auftrag_id}/lv", tags=["Auftrags-LV (GAEB)"])


async def _prüfe_auftrag(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    auftrag_id: uuid.UUID,
    current_user: TokenPayload,
) -> None:
    await pruefe_auftrag_sichtbar(
        db, current_user=current_user, tenant_id=tenant_id, auftrag_id=auftrag_id
    )


# =============================================================================
# LIST LEISTUNGEN
# =============================================================================


@router.get("", response_model=list[AuftragLeistungResponse])
@limiter.limit(RATE_LIMITS["history"])
async def list_leistungen(
    request: Request,
    auftrag_id: uuid.UUID,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Leistungsverzeichnis-Zeilen des Auftrags (nach Pos-Nr sortiert)."""
    await _prüfe_auftrag(
        db, tenant_id=tenant_id, auftrag_id=auftrag_id, current_user=current_user
    )
    zeilen = await LeistungRepo(db).list(tenant_id=tenant_id, auftrag_id=auftrag_id)
    return [AuftragLeistungResponse.model_validate(z) for z in zeilen]


# =============================================================================
# GAEB IMPORT (ADMIN ONLY, Replace-Semantik)
# =============================================================================


@router.post("/import", response_model=GaebImportErgebnis)
@limiter.limit(RATE_LIMITS["admin"])
async def import_gaeb(
    request: Request,
    auftrag_id: uuid.UUID,
    datei: UploadFile = File(..., description="GAEB-Datei: .X81/.X83/.X86/.D81/.D83/.D86"),
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """GAEB-Datei in das Leistungsverzeichnis des Auftrags importieren.

    Replace-Semantik: Bestehende Zeilen des Auftrags werden (atomar,
    inkl. Audit-Eintrag) ersetzt. Doppelte Positionsnummern innerhalb
    der Datei fallen auf die erste Zeile zusammen (Warning).
    """
    await _prüfe_auftrag(
        db, tenant_id=tenant_id, auftrag_id=auftrag_id, current_user=current_user
    )

    inhalt = await datei.read()
    try:
        ergebnis = parse_gaeb(inhalt, datei.filename or "")
    except GaebFormatFehler as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))

    zeilen, warnings = _dedupliziere(ergebnis.positionen)
    import_lauf_id = uuid.uuid4()
    repo = LeistungRepo(db)

    try:
        geleert = await repo.leeren(tenant_id=tenant_id, auftrag_id=auftrag_id)
        await repo.einfuegen(
            tenant_id=tenant_id,
            auftrag_id=auftrag_id,
            zeilen=zeilen,
            quelle=ergebnis.quelle,
            gaeb_phase=ergebnis.gaeb_phase,
            import_lauf_id=import_lauf_id,
        )

        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="gaeb_import",
            entitaet_typ="auftrag",
            entitaet_id=auftrag_id,
            neuer_wert={
                "quelle": ergebnis.quelle,
                "gaeb_phase": ergebnis.gaeb_phase,
                "dateiname": datei.filename,
                "importierte_zeilen": len(zeilen),
                "geleert_altbestand": geleert,
                "import_lauf_id": str(import_lauf_id),
            },
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )

        await db.commit()
    except Exception:
        await db.rollback()
        logger.error(
            "gaeb_import_persist_failed",
            tenant_id=str(tenant_id),
            auftrag_id=str(auftrag_id),
            user_id=str(current_user.user_id),
        )
        raise

    logger.info(
        "gaeb_import_done",
        tenant_id=str(tenant_id),
        auftrag_id=str(auftrag_id),
        quelle=ergebnis.quelle,
        phase=ergebnis.gaeb_phase,
        zeilen=len(zeilen),
        warnings=len(warnings),
    )
    return GaebImportErgebnis(
        auftrag_id=auftrag_id,
        quelle=ergebnis.quelle,
        gaeb_phase=ergebnis.gaeb_phase,
        import_lauf_id=import_lauf_id,
        importierte_positionen=sum(1 for z in zeilen if z.art != "titel"),
        importierte_titel=sum(1 for z in zeilen if z.art == "titel"),
        warnings=warnings,
        geleert_altbestand=geleert,
    )


def _dedupliziere(
    positionen: list[GaebPosition],
) -> tuple[list[GaebPosition], list[str]]:
    """Erste Zeile je Positionsnummer gewinnt (Unique-Constraint), Rest
    als Warning — statt den ganzen Import an einem Constraint kappen."""
    gesehen: dict[str, GaebPosition] = {}
    zeilen: list[GaebPosition] = []
    warnings: list[str] = []
    for pos in positionen:
        if pos.pos_nummer is None:
            zeilen.append(pos)
            continue
        if pos.pos_nummer in gesehen:
            warnings.append(
                f"Positionsnummer {pos.pos_nummer} mehrfach in der Datei - "
                "erste Zeile gewinnt."
            )
            continue
        gesehen[pos.pos_nummer] = pos
        zeilen.append(pos)
    return zeilen, warnings


# =============================================================================
# LEEREN (ADMIN ONLY)
# =============================================================================


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit(RATE_LIMITS["delete"])
async def leeren_leistungen(
    request: Request,
    auftrag_id: uuid.UUID,
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Alle Leistungs-Zeilen des Auftrags loeschen (z. B. vor Neu-Import)."""
    await _prüfe_auftrag(
        db, tenant_id=tenant_id, auftrag_id=auftrag_id, current_user=current_user
    )
    repo = LeistungRepo(db)

    try:
        geleert = await repo.leeren(tenant_id=tenant_id, auftrag_id=auftrag_id)

        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="leistung_geleert",
            entitaet_typ="auftrag",
            entitaet_id=auftrag_id,
            alt_wert={"zeilen": geleert},
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )

        await db.commit()
    except Exception:
        await db.rollback()
        logger.error(
            "leistung_geleert_persist_failed",
            tenant_id=str(tenant_id),
            auftrag_id=str(auftrag_id),
        )
        raise

    return None
