"""GoBD-konformes Klonen von Zeiteintraegen (MS3).

Ein Klon ist ein NEUER Eintrag, nie eine Kopie in-place:
  herkunft='geklont'
  geklont_von_zeiteintrag_id=<Quelle>
  erstellt_von_user_id=<wer geklont hat>
  herkunft_grund=<Pflichtgrund>
Der Original-Eintrag bleibt unveraendert. Vor dem Schreiben liefert
`POST .../klonen/vorschau` (oder `dry_run=true`) die Konflikte; blockierende
Konflikte verhindern das Schreiben mit 409.
"""
from datetime import date, datetime, time, timedelta, timezone
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import (
    ADMIN_ROLES,
    TokenPayload,
    get_current_tenant_id,
    get_current_user,
)
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.models.mitarbeiter import Mitarbeiter
from app.models.zeiteintrag import Zeiteintrag
from app.repositories.audit_repo import AuditRepo
from app.repositories.zeiteintrag_repo import ZeiteintragRepo
from app.schemas.klonen import KlonKonflikt, KlonRequest, KlonResponse, KlonVorschau
from app.services.tenant_rundung import lade_mandanten_rundung
from app.utils.rundung import rundung_service
from app.utils.schichtpaarung import LOKALE_ZEITZONE, lokales_datum
from app.utils.zeitfenster import lokale_mitternacht
import structlog

logger = structlog.get_logger()

router = APIRouter(prefix="/zeiterfassung", tags=["Zeiterfassung"])

# Doppelte Stempel innerhalb dieses Fensters gelten als versehentlicher Klon.
_DUPLIKAT_FENSTER = timedelta(minutes=5)


def _als_datetime(value) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def _ist_sachbearbeiter(current_user: TokenPayload) -> bool:
    mitarbeiter = current_user.mitarbeiter
    return bool(
        mitarbeiter and mitarbeiter.is_active and mitarbeiter.rolle in ADMIN_ROLES
    )


async def _lade_ziel(
    db: AsyncSession, *, tenant_id: uuid.UUID, ziel_user_id: uuid.UUID
) -> Mitarbeiter:
    ziel = (
        await db.execute(
            select(Mitarbeiter).where(
                Mitarbeiter.id == ziel_user_id,
                Mitarbeiter.tenant_id == tenant_id,
            )
        )
    ).scalar_one_or_none()
    if ziel is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Ziel-Mitarbeiter nicht gefunden")
    if not ziel.is_active:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Ziel-Mitarbeiter ist deaktiviert"
        )
    return ziel


async def _eintraege_am_tag(
    db: AsyncSession, *, tenant_id: uuid.UUID, user_id: uuid.UUID, tag: date
) -> list[Zeiteintrag]:
    repo = ZeiteintragRepo(db)
    return await repo.list_for_user(
        tenant_id=tenant_id,
        user_id=user_id,
        von_datum=lokale_mitternacht(tag),
        bis_datum=lokale_mitternacht(tag + timedelta(days=1)) - timedelta(microseconds=1),
        limit=500,
    )


def _neuer_timestamp(quelle: Zeiteintrag, ziel_datum: date) -> datetime:
    """Uhrzeit der Quelle auf das Zieldatum setzen (Europe/Berlin)."""
    quelle_ts = _als_datetime(quelle.timestamp)
    lokal = quelle_ts.astimezone(LOKALE_ZEITZONE)
    ziel_lokal = datetime.combine(
        ziel_datum, time(lokal.hour, lokal.minute, lokal.second), tzinfo=LOKALE_ZEITZONE
    )
    return ziel_lokal.astimezone(timezone.utc)


def _konflikte(
    *,
    quelle: Zeiteintrag,
    ziel_tag: date,
    neuer_ts: datetime,
    bestehende: list[Zeiteintrag],
) -> list[KlonKonflikt]:
    konflikte: list[KlonKonflikt] = []

    # 1. Idempotenz: derselbe Quell-Eintrag schon am selben Tag geklont
    for eintrag in bestehende:
        if (
            eintrag.herkunft == "geklont"
            and eintrag.geklont_von_zeiteintrag_id == quelle.id
            and lokales_datum(eintrag.timestamp) == ziel_tag
        ):
            konflikte.append(
                KlonKonflikt(
                    schwere="blockierend",
                    code="bereits_geklont",
                    text="Dieser Eintrag wurde am Zieldatum bereits geklont.",
                )
            )
            break

    # 2. Doppelter Stempel am selben Tag (gleiche Art, wenige Minuten Abstand)
    for eintrag in bestehende:
        if eintrag.typ != quelle.typ:
            continue
        ts = _als_datetime(eintrag.timestamp)
        if ts is None:
            continue
        if abs((ts - neuer_ts).total_seconds()) <= _DUPLIKAT_FENSTER.total_seconds():
            schwere = "hinweis" if quelle.typ == "dienstgang" else "blockierend"
            konflikte.append(
                KlonKonflikt(
                    schwere=schwere,
                    code="doppelter_stempel",
                    text=(
                        f"Am Zieldatum existiert bereits ein '{quelle.typ}'-Eintrag "
                        f"um {ts.astimezone(LOKALE_ZEITZONE):%H:%M}."
                    ),
                )
            )
            break

    # 3. Tagesbild: offene Schicht am Zieldatum
    kommt = [e for e in bestehende if e.typ == "kommen"]
    geht = [e for e in bestehende if e.typ == "gehen"]
    if quelle.typ == "gehen" and len(geht) >= len(kommt):
        konflikte.append(
            KlonKonflikt(
                schwere="hinweis",
                code="gehen_ohne_kommen",
                text="Am Zieldatum gibt es kein offenes 'kommen' — der Klon erzeugt ein 'gehen ohne kommen'.",
            )
        )

    return konflikte


async def _vorschau(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    quelle: Zeiteintrag,
    ziel: Mitarbeiter,
    ziel_tag: date,
) -> KlonVorschau:
    neuer_ts = _neuer_timestamp(quelle, ziel_tag)
    bestehende = await _eintraege_am_tag(
        db, tenant_id=tenant_id, user_id=ziel.id, tag=ziel_tag
    )
    konflikte = _konflikte(
        quelle=quelle,
        ziel_tag=ziel_tag,
        neuer_ts=neuer_ts,
        bestehende=bestehende,
    )
    return KlonVorschau(
        quelle_id=quelle.id,
        quelle_user_id=quelle.user_id,
        ziel_user_id=ziel.id,
        ziel_user_name=ziel.name,
        ziel_datum=ziel_tag,
        neuer_timestamp=neuer_ts,
        blockiert=any(k.schwere == "blockierend" for k in konflikte),
        konflikte=konflikte,
    )


async def _pruefe_und_lade(
    *, entry_id: uuid.UUID, data: KlonRequest, current_user: TokenPayload, tenant_id: uuid.UUID, db: AsyncSession
) -> tuple[Zeiteintrag, Mitarbeiter]:
    zeiteintrag_repo = ZeiteintragRepo(db)

    ziel_user_id = data.ziel_user_id or current_user.user_id
    fremder_ziel = ziel_user_id != current_user.user_id
    if fremder_ziel and not _ist_sachbearbeiter(current_user):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Eintraege auf Kollegen zu klonen ist Sachbearbeitern vorbehalten",
        )

    # Eigene Quelle nur mit eigenem User-Scope; Sachbearbeiter duerfen jede
    # Quelle des Mandanten klonen (dafuer wurde die Rolle oben geprueft).
    quelle = await zeiteintrag_repo.get(
        tenant_id=tenant_id,
        entry_id=entry_id,
        user_id=None if _ist_sachbearbeiter(current_user) else current_user.user_id,
    )
    if quelle is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Zeiteintrag nicht gefunden")
    if quelle.is_storniert:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Ein stornierter Eintrag kann nicht geklont werden"
        )

    ziel = await _lade_ziel(db, tenant_id=tenant_id, ziel_user_id=ziel_user_id)

    ziel_tag = data.ziel_datum or lokales_datum(quelle.timestamp)
    if ziel_tag > datetime.now(LOKALE_ZEITZONE).date():
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "Klonen in die Zukunft ist nicht zulaessig",
        )
    return quelle, ziel


@router.post("/entries/{entry_id}/klonen/vorschau", response_model=KlonVorschau)
@limiter.limit(RATE_LIMITS["admin"])
async def klonen_vorschau(
    request: Request,
    entry_id: uuid.UUID,
    data: KlonRequest,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Konflikt-Vorschau ohne zu schreiben (Pflichtschritt vor dem Klonen)."""
    quelle, ziel = await _pruefe_und_lade(
        entry_id=entry_id,
        data=data,
        current_user=current_user,
        tenant_id=tenant_id,
        db=db,
    )
    ziel_tag = data.ziel_datum or lokales_datum(quelle.timestamp)
    return await _vorschau(
        db, tenant_id=tenant_id, quelle=quelle, ziel=ziel, ziel_tag=ziel_tag
    )


@router.post("/entries/{entry_id}/klonen", response_model=KlonResponse)
@limiter.limit(RATE_LIMITS["create"])
async def klonen(
    request: Request,
    entry_id: uuid.UUID,
    data: KlonRequest,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Eintrag GoBD-konform auf einen Kollegen/einen anderen Tag klonen."""
    zeiteintrag_repo = ZeiteintragRepo(db)
    audit_repo = AuditRepo(db)

    quelle, ziel = await _pruefe_und_lade(
        entry_id=entry_id,
        data=data,
        current_user=current_user,
        tenant_id=tenant_id,
        db=db,
    )
    ziel_tag = data.ziel_datum or lokales_datum(quelle.timestamp)

    vorschau = await _vorschau(
        db, tenant_id=tenant_id, quelle=quelle, ziel=ziel, ziel_tag=ziel_tag
    )
    if data.dry_run:
        return KlonResponse(**vorschau.model_dump())

    if vorschau.blockiert:
        blockierend = [k.text for k in vorschau.konflikte if k.schwere == "blockierend"]
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail={
                "message": "Klonen durch Konflikte blockiert",
                "konflikte": blockierend,
            },
        )

    rundung = await lade_mandanten_rundung(db, tenant_id)
    gerundet = rundung_service.runde_zeit(
        timestamp=vorschau.neuer_timestamp, rundung=rundung, richtung="mathematisch"
    )

    try:
        # Klon-Zeitpunkt liegt ggf. in der Vergangenheit: der Server setzt
        # ihn bewusst (transaktionslokales Flag, nie aus dem Request).
        await db.execute(
            text("SET LOCAL app.erlaube_historischen_stempel = 'on'")
        )

        neuer_eintrag = await zeiteintrag_repo.create(
            tenant_id=tenant_id,
            user_id=ziel.id,
            typ=quelle.typ,
            timestamp=vorschau.neuer_timestamp,
            timestamp_gerundet=gerundet,
            notiz=quelle.notiz,
            auftrag_id=quelle.auftrag_id,
            kolonne_id=quelle.kolonne_id,
            device_info=quelle.device_info,
            is_manual=True,
            herkunft="geklont",
            geklont_von_zeiteintrag_id=quelle.id,
            erstellt_von_user_id=current_user.user_id,
            herkunft_grund=data.grund,
        )

        await audit_repo.log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="klonen",
            entitaet_typ="zeiteintrag",
            entitaet_id=neuer_eintrag.id,
            alt_wert={
                "quelle_id": str(quelle.id),
                "quelle_user_id": str(quelle.user_id),
                "typ": quelle.typ,
                "timestamp": quelle.timestamp.isoformat(),
            },
            neuer_wert={
                "ziel_user_id": str(ziel.id),
                "ziel_user_name": ziel.name,
                "typ": quelle.typ,
                "timestamp": vorschau.neuer_timestamp.isoformat(),
                "timestamp_gerundet": gerundet.isoformat(),
                "herkunft": "geklont",
                "geklont_von_zeiteintrag_id": str(quelle.id),
                "erstellt_von_user_id": str(current_user.user_id),
                "grund": data.grund,
                "konflikte": [k.model_dump() for k in vorschau.konflikte],
            },
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await db.commit()
    except Exception:
        await db.rollback()
        logger.error(
            "klonen_failed",
            tenant_id=str(tenant_id),
            quelle_id=str(entry_id),
            ziel_user_id=str(ziel.id),
        )
        raise

    logger.info(
        "zeiteintrag_geklont",
        tenant_id=str(tenant_id),
        quelle_id=str(quelle.id),
        neuer_eintrag_id=str(neuer_eintrag.id),
        ziel_user_id=str(ziel.id),
    )
    return KlonResponse(
        **vorschau.model_dump(),
        entry_id=neuer_eintrag.id,
        herkunft="geklont",
    )
