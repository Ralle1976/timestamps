"""
TimeStamps Backend - Temporale Saetze (MS 4) - /api/v1/saetze

Verwaltung der versionierten Lohn-/Kosten-/Verrechnungs-/Zuschlags-
saetze. Rueckwirkende Aenderungen (gueltig_von < heute) antworten mit
409 vier_augen_erforderlich - sie laufen nur ueber das Vier-Augen-
Prinzip. Nur Mandanten-Admins: Saetze betreffen Entgelte.
"""
import uuid
from contextlib import asynccontextmanager
from decimal import Decimal
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import (
    require_admin_oder_pruefer,
    require_tenant_admin,
    TokenPayload,
)
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.models.saetze import (
    MitarbeiterStundensatz,
    Verrechnungssatz,
    Zuschlagssatz,
)
from app.models.qualifikation import Qualifikation, QualifikationSatz
from app.repositories.audit_repo import AuditRepo
from app.schemas.saetze import (
    MitarbeiterStundensatzCreate,
    MitarbeiterStundensatzResponse,
    QualifikationCreate,
    QualifikationResponse,
    QualifikationSatzCreate,
    QualifikationSatzResponse,
    QualifikationUpdate,
    SatzZeitraumUpdate,
    SatzListeResponse,
    VerrechnungssatzCreate,
    VerrechnungssatzResponse,
    ZuschlagssatzCreate,
    ZuschlagssatzResponse,
)
from app.services import satz_service
from app.services.audit_history_helper import (
    actor_role_for,
    record_change_history,
    sanitize_audit_dict,
)
from app.services.satz_service import (
    RueckwirkendeSatzAenderung,
    SatzAuftragNichtGefunden,
    SatzMitarbeiterNichtGefunden,
    SatzQualifikationNichtGefunden,
    SatzUeberschneidung,
)

router = APIRouter(prefix="/saetze", tags=["Saetze"])


@asynccontextmanager
async def satz_fehler(db: AsyncSession):
    """DB-Fehler der Satz-Service-Aufrufe in HTTP-Fehler uebersetzen."""
    try:
        yield
    except RueckwirkendeSatzAenderung as f:
        await db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail={
                "code": "vier_augen_erforderlich",
                "message": (
                    f"Rueckwirkende Satz-Aenderung ab {f.anfang}: "
                    "Vier-Augen-Freigabe erforderlich"
                ),
                "zeitraum_von": str(f.anfang),
            },
        ) from f
    except SatzUeberschneidung as f:
        await db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail={"code": "satz_ueberschneidung", "message": str(f) or
                    "Gueltigkeitszeitraeume ueberschneiden sich"},
        ) from f
    except (
        SatzMitarbeiterNichtGefunden,
        SatzQualifikationNichtGefunden,
        SatzAuftragNichtGefunden,
    ) as f:
        await db.rollback()
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            detail={"code": "ziel_nicht_gefunden", "message": str(f)},
        ) from f


def _g(wert: Optional[Decimal]) -> Optional[str]:
    return None if wert is None else str(Decimal(wert).quantize(Decimal("0.01")))


def _basis_daten(row) -> dict:
    """Gemeinsame Felder aller Satz-Versionen (Decimal -> str mit 2 NK)."""
    return {
        "id": row.id,
        "lohnsatz_eur": _g(getattr(row, "lohnsatz_eur", None)),
        "kostensatz_eur": _g(getattr(row, "kostensatz_eur", None)),
        "satz_eur": _g(getattr(row, "satz_eur", None)),
        "prozent": _g(getattr(row, "prozent", None)),
        "fix_eur": _g(getattr(row, "fix_eur", None)),
        "gueltig_von": row.gueltig_von,
        "gueltig_bis": row.gueltig_bis,
        "erstellt_von": row.erstellt_von,
        "grund": row.grund,
        "created_at": row.created_at.isoformat(),
    }


def _stundensatz_antwort(row: MitarbeiterStundensatz) -> MitarbeiterStundensatzResponse:
    return MitarbeiterStundensatzResponse(
        **_basis_daten(row), mitarbeiter_id=row.mitarbeiter_id
    )


def _qual_satz_antwort(row: QualifikationSatz) -> QualifikationSatzResponse:
    return QualifikationSatzResponse(
        **_basis_daten(row), qualifikation_id=row.qualifikation_id
    )


def _verrechnung_antwort(row: Verrechnungssatz) -> VerrechnungssatzResponse:
    return VerrechnungssatzResponse(
        **_basis_daten(row), auftrag_id=row.auftrag_id, leistung=row.leistung
    )


def _zuschlag_antwort(row: Zuschlagssatz) -> ZuschlagssatzResponse:
    return ZuschlagssatzResponse(
        **_basis_daten(row), typ=row.typ, qualifikation_id=row.qualifikation_id
    )


def _qualifikation_audit(q) -> Optional[dict]:
    if q is None or not isinstance(getattr(q, "name", None), str):
        return None
    return {
        "name": q.name,
        "beschreibung": getattr(q, "beschreibung", None),
        "is_active": getattr(q, "is_active", True),
    }


def _satz_audit(row, *extra_fields: str) -> dict:
    data = {
        "lohnsatz_eur": getattr(row, "lohnsatz_eur", None),
        "kostensatz_eur": getattr(row, "kostensatz_eur", None),
        "satz_eur": getattr(row, "satz_eur", None),
        "prozent": getattr(row, "prozent", None),
        "fix_eur": getattr(row, "fix_eur", None),
        "gueltig_von": getattr(row, "gueltig_von", None),
        "gueltig_bis": getattr(row, "gueltig_bis", None),
        "grund": getattr(row, "grund", None),
    }
    for field in extra_fields:
        data[field] = getattr(row, field, None)
    return {k: v for k, v in data.items() if v is not None or k == "gueltig_bis"}


_SATZ_EXTRA_FIELDS = {
    "mitarbeiter_stundensatz": ("mitarbeiter_id",),
    "qualifikation_satz": ("qualifikation_id",),
    "verrechnungssatz": ("auftrag_id", "leistung"),
    "zuschlagssatz": ("typ", "qualifikation_id"),
}

_SATZ_MODELS = {
    "mitarbeiter_stundensatz": MitarbeiterStundensatz,
    "qualifikation_satz": QualifikationSatz,
    "verrechnungssatz": Verrechnungssatz,
    "zuschlagssatz": Zuschlagssatz,
}


async def _audit_satz_event(
    db: AsyncSession, *, request: Request, current_user: TokenPayload, aktion: str,
    entity_type: str, entity_id: uuid.UUID, action: str, before_dict: Optional[dict],
    after_dict: Optional[dict], valid_from_date=None, reason: Optional[str] = None,
) -> None:
    # Satz rows carry Decimal/date/UUID values, which the audit_log JSONB
    # column cannot bind. Both sinks get the same JSON-safe snapshot.
    before_json = sanitize_audit_dict(before_dict)
    after_json = sanitize_audit_dict(after_dict)
    await AuditRepo(db).log(
        tenant_id=current_user.tenant_id, user_id=current_user.user_id, aktion=aktion,
        entitaet_typ=entity_type, entitaet_id=entity_id, alt_wert=before_json, neuer_wert=after_json,
        ip_adresse=request.client.host if request.client else None, user_agent=request.headers.get("User-Agent"),
    )
    await record_change_history(
        db, tenant_id=current_user.tenant_id, entity_type=entity_type, entity_id=entity_id,
        action=action, actor_user_id=current_user.user_id, actor_role=actor_role_for(current_user),
        valid_from_date=valid_from_date, reason=reason, before_dict=before_json, after_dict=after_json,
    )


@router.get("/qualifikationen", response_model=List[QualifikationResponse])
@limiter.limit(RATE_LIMITS["admin"])
async def qualifikationen_lesen(
    request: Request,
    current_user: TokenPayload = Depends(require_admin_oder_pruefer),
    db: AsyncSession = Depends(get_db),
):
    return [
        QualifikationResponse.model_validate(q, from_attributes=True)
        for q in await satz_service.qualifikationen_auflisten(
            db, current_user.tenant_id
        )
    ]


@router.post(
    "/qualifikationen",
    response_model=QualifikationResponse,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit(RATE_LIMITS["update"])
async def qualifikation_erstellen(
    request: Request,
    data: QualifikationCreate,
    current_user: TokenPayload = Depends(require_tenant_admin),
    db: AsyncSession = Depends(get_db),
):
    q = await satz_service.qualifikation_anlegen(db, current_user.tenant_id, data)
    await _audit_satz_event(
        db, request=request, current_user=current_user, aktion="qualifikation_erstellt",
        entity_type="qualifikation", entity_id=q.id, action="CREATE",
        before_dict=None, after_dict=_qualifikation_audit(q),
    )
    await db.commit()
    return QualifikationResponse.model_validate(q, from_attributes=True)


@router.put("/qualifikationen/{qualifikation_id}", response_model=Optional[QualifikationResponse])
@limiter.limit(RATE_LIMITS["update"])
async def qualifikation_aendern(
    request: Request,
    qualifikation_id: uuid.UUID,
    data: QualifikationUpdate,
    current_user: TokenPayload = Depends(require_tenant_admin),
    db: AsyncSession = Depends(get_db),
):
    existing = await db.scalar(
        select(Qualifikation).where(
            Qualifikation.id == qualifikation_id, Qualifikation.tenant_id == current_user.tenant_id,
        )
    )
    before_dict = _qualifikation_audit(existing)
    q = await satz_service.qualifikation_aktualisieren(db, current_user.tenant_id, qualifikation_id, data)
    if q is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Qualifikation nicht gefunden")
    after_dict = _qualifikation_audit(q)
    action = "DEACTIVATE" if before_dict and before_dict.get("is_active") and after_dict and not after_dict.get("is_active") else "UPDATE"
    await _audit_satz_event(
        db, request=request, current_user=current_user, aktion="qualifikation_geaendert",
        entity_type="qualifikation", entity_id=q.id, action=action,
        before_dict=before_dict, after_dict=after_dict,
    )
    await db.commit()
    return QualifikationResponse.model_validate(q, from_attributes=True)


async def _versionen_laden(
    db: AsyncSession, tenant_id: uuid.UUID, modell, feld_name: str, wert
) -> list:
    rows = (
        await db.scalars(
            select(modell)
            .where(modell.tenant_id == tenant_id, getattr(modell, feld_name) == wert)
            .order_by(modell.gueltig_von.desc(), modell.created_at.desc())
        )
    ).all()
    return list(rows)


@router.post("/qualifikation-saetze", response_model=QualifikationSatzResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["update"])
async def qualifikation_satz_erstellen(
    request: Request, data: QualifikationSatzCreate,
    current_user: TokenPayload = Depends(require_tenant_admin), db: AsyncSession = Depends(get_db),
):
    async with satz_fehler(db):
        satz = await satz_service.qualifikation_satz_anlegen(db, current_user.tenant_id, current_user.user_id, data)
        await _audit_satz_event(
            db, request=request, current_user=current_user, aktion="qualifikation_satz_erstellt",
            entity_type="qualifikation_satz", entity_id=satz.id, action="CREATE",
            valid_from_date=satz.gueltig_von, reason=satz.grund,
            before_dict=None, after_dict=_satz_audit(satz, "qualifikation_id"),
        )
        await db.commit()
    return _qual_satz_antwort(satz)


@router.get("/qualifikation-saetze/{qualifikation_id}", response_model=SatzListeResponse)
@limiter.limit(RATE_LIMITS["admin"])
async def qualifikation_saetze_lesen(
    request: Request, qualifikation_id: uuid.UUID,
    current_user: TokenPayload = Depends(require_admin_oder_pruefer), db: AsyncSession = Depends(get_db),
):
    rows = await _versionen_laden(db, current_user.tenant_id, QualifikationSatz, "qualifikation_id", qualifikation_id)
    return SatzListeResponse(versionen=[_qual_satz_antwort(r) for r in rows])


@router.post("/mitarbeiter-stundensaetze", response_model=MitarbeiterStundensatzResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["update"])
async def stundensatz_erstellen(
    request: Request, data: MitarbeiterStundensatzCreate,
    current_user: TokenPayload = Depends(require_tenant_admin), db: AsyncSession = Depends(get_db),
):
    async with satz_fehler(db):
        satz = await satz_service.mitarbeiter_stundensatz_anlegen(db, current_user.tenant_id, current_user.user_id, data)
        await _audit_satz_event(
            db, request=request, current_user=current_user, aktion="mitarbeiter_stundensatz_erstellt",
            entity_type="mitarbeiter_stundensatz", entity_id=satz.id, action="CREATE",
            valid_from_date=satz.gueltig_von, reason=satz.grund,
            before_dict=None, after_dict=_satz_audit(satz, "mitarbeiter_id"),
        )
        await db.commit()
    return _stundensatz_antwort(satz)


@router.get("/mitarbeiter-stundensaetze/{mitarbeiter_id}", response_model=SatzListeResponse)
@limiter.limit(RATE_LIMITS["admin"])
async def stundensaetze_lesen(
    request: Request, mitarbeiter_id: uuid.UUID,
    current_user: TokenPayload = Depends(require_admin_oder_pruefer), db: AsyncSession = Depends(get_db),
):
    rows = await _versionen_laden(db, current_user.tenant_id, MitarbeiterStundensatz, "mitarbeiter_id", mitarbeiter_id)
    return SatzListeResponse(versionen=[_stundensatz_antwort(r) for r in rows])


@router.post("/verrechnungssaetze", response_model=VerrechnungssatzResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["update"])
async def verrechnungssatz_erstellen(
    request: Request, data: VerrechnungssatzCreate,
    current_user: TokenPayload = Depends(require_tenant_admin), db: AsyncSession = Depends(get_db),
):
    async with satz_fehler(db):
        satz = await satz_service.verrechnungssatz_anlegen(db, current_user.tenant_id, current_user.user_id, data)
        await _audit_satz_event(
            db, request=request, current_user=current_user, aktion="verrechnungssatz_erstellt",
            entity_type="verrechnungssatz", entity_id=satz.id, action="CREATE",
            valid_from_date=satz.gueltig_von, reason=satz.grund,
            before_dict=None, after_dict=_satz_audit(satz, "auftrag_id", "leistung"),
        )
        await db.commit()
    return _verrechnung_antwort(satz)


@router.get("/verrechnungssaetze", response_model=SatzListeResponse)
@limiter.limit(RATE_LIMITS["admin"])
async def verrechnungssaetze_lesen(
    request: Request,
    current_user: TokenPayload = Depends(require_admin_oder_pruefer), db: AsyncSession = Depends(get_db),
):
    rows = await _versionen_laden(db, current_user.tenant_id, Verrechnungssatz, "tenant_id", current_user.tenant_id)
    return SatzListeResponse(versionen=[_verrechnung_antwort(r) for r in rows])


@router.post("/zuschlagssaetze", response_model=ZuschlagssatzResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["update"])
async def zuschlagssatz_erstellen(
    request: Request, data: ZuschlagssatzCreate,
    current_user: TokenPayload = Depends(require_tenant_admin), db: AsyncSession = Depends(get_db),
):
    async with satz_fehler(db):
        satz = await satz_service.zuschlagssatz_anlegen(db, current_user.tenant_id, current_user.user_id, data)
        await _audit_satz_event(
            db, request=request, current_user=current_user, aktion="zuschlagssatz_erstellt",
            entity_type="zuschlagssatz", entity_id=satz.id, action="CREATE",
            valid_from_date=satz.gueltig_von, reason=satz.grund,
            before_dict=None, after_dict=_satz_audit(satz, "typ", "qualifikation_id"),
        )
        await db.commit()
    return _zuschlag_antwort(satz)


@router.get("/zuschlagssaetze", response_model=SatzListeResponse)
@limiter.limit(RATE_LIMITS["admin"])
async def zuschlagssaetze_lesen(
    request: Request,
    current_user: TokenPayload = Depends(require_admin_oder_pruefer), db: AsyncSession = Depends(get_db),
):
    rows = await _versionen_laden(db, current_user.tenant_id, Zuschlagssatz, "tenant_id", current_user.tenant_id)
    return SatzListeResponse(versionen=[_zuschlag_antwort(r) for r in rows])


@router.put("/saetze/{satz_typ}/{satz_id}", response_model=SatzListeResponse)
@limiter.limit(RATE_LIMITS["update"])
async def satz_zeitraum_aendern(
    request: Request,
    satz_typ: str,
    satz_id: uuid.UUID,
    data: SatzZeitraumUpdate,
    current_user: TokenPayload = Depends(require_tenant_admin),
    db: AsyncSession = Depends(get_db),
):
    """gueltig_bis einer bestehenden Version setzen (Schliessen)."""
    async with satz_fehler(db):
        model_cls = _SATZ_MODELS.get(satz_typ)
        before_dict = None
        if model_cls is not None:
            existing = await db.scalar(
                select(model_cls).where(
                    model_cls.id == satz_id, model_cls.tenant_id == current_user.tenant_id,
                )
            )
            if existing is not None and isinstance(getattr(existing, "grund", None), str):
                before_dict = _satz_audit(existing, *_SATZ_EXTRA_FIELDS.get(satz_typ, ()))
                if data.gueltig_bis is not None and data.gueltig_bis < existing.gueltig_von:
                    raise SatzUeberschneidung("gueltig_bis vor gueltig_von")
                if satz_typ in ("mitarbeiter_stundensatz", "qualifikation_satz"):
                    scope_col = "mitarbeiter_id" if satz_typ == "mitarbeiter_stundensatz" else "qualifikation_id"
                    scope_val = getattr(existing, scope_col, None)
                    if scope_val is not None:
                        siblings = (
                            await db.execute(
                                select(model_cls).where(
                                    model_cls.tenant_id == current_user.tenant_id,
                                    getattr(model_cls, scope_col) == scope_val,
                                    model_cls.id != satz_id,
                                )
                            )
                        ).scalars().all()
                        for sib in siblings:
                            if data.gueltig_bis is None and sib.gueltig_von >= existing.gueltig_von:
                                raise SatzUeberschneidung("Offenes Ende ueberschneidet Folgeversion")
                            if data.gueltig_bis is not None and sib.gueltig_von >= existing.gueltig_von and sib.gueltig_von <= data.gueltig_bis:
                                raise SatzUeberschneidung("gueltig_bis ueberschneidet Folgeversion")
        row = await satz_service.satz_zeitraum_update(
            db, current_user.tenant_id, satz_typ, satz_id, data
        )
        if row is None:
            raise HTTPException(
                status.HTTP_404_NOT_FOUND,
                detail={"code": "satz_nicht_gefunden", "message": f"Unbekannter satz_typ oder keine Version: {satz_typ}/{satz_id}"},
            )
        await _audit_satz_event(
            db, request=request, current_user=current_user, aktion="satz_zeitraum_geaendert",
            entity_type=satz_typ, entity_id=row.id, action="UPDATE",
            valid_from_date=getattr(row, "gueltig_von", None), reason=data.grund,
            before_dict=before_dict, after_dict=_satz_audit(row, *_SATZ_EXTRA_FIELDS.get(satz_typ, ())),
        )
        await db.commit()
    modell_map = {
        "mitarbeiter_stundensatz": _stundensatz_antwort,
        "qualifikation_satz": _qual_satz_antwort,
        "verrechnungssatz": _verrechnung_antwort,
        "zuschlagssatz": _zuschlag_antwort,
    }
    mapper = modell_map.get(satz_typ)
    return SatzListeResponse(versionen=[mapper(row)])
