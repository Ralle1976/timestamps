"""Kalender- und Team-Matrix-API (MS3).

Die Matrix beantwortet die Sachbearbeiter-Frage „Welcher Mitarbeiter hat an
welchem Tag welchen Zustand?" — inklusive Fehlbuchungen und Export-Sperre.
Sie ist bewusst serverseitig: die Statuslogik (Schichtpaarung, ArbZG,
Abwesenheiten, offene Korrekturen) ist zu wichtig, um sie im Browser zu
duplizieren.

Export-Sperre in MS3: Ein Tag ist gesperrt, solange zu einem seiner
Eintraege ein offener Korrekturantrag laeuft. Damit exportiert niemand
einen Stand, der sich durch die Freigabe noch aendert. (Der Export-Lock
aus MS5 erweitert dieselbe Zelle spaeter um weitere Gruende.)
"""
from datetime import date, datetime, timedelta, timezone
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.abteilung_rbac import (
    load_allowed_kolonne_ids,
    load_scoped_user_ids,
    resolve_department_scope,
)
from app.core.auth import (
    TokenPayload,
    get_current_tenant_id,
    require_planer,
    require_planer_oder_backoffice,
)
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.models.antrag import Antrag
from app.models.arbeitszeitkalender import Feiertag
from app.models.kolonne import Kolonne
from app.models.mitarbeiter import Mitarbeiter
from app.repositories.korrektur_repo import KorrekturRepo
from app.repositories.zeiteintrag_repo import ZeiteintragRepo
from app.schemas.kalender import (
    MatrixLegendeEintrag,
    MatrixMitarbeiter,
    MatrixTag,
    MatrixZelle,
    TeamMatrixResponse,
)
from app.services.tagesstatus import (
    STATUS_LEGENDE,
    abwesenheit_fuer_tag,
    bewerte_tag,
)
from app.utils.schichtpaarung import lokales_datum
from app.utils.zeitfenster import lokale_mitternacht
import structlog

logger = structlog.get_logger()

router = APIRouter(prefix="/kalender", tags=["Kalender"])

# Ein Quartal ist die groesste sinnvolle Matrix (Zellen = Mitarbeiter x Tage).
MAX_TAGE = 92

_WOCHENTAGE = ("Mo", "Di", "Mi", "Do", "Fr", "Sa", "So")


def _tage(von: date, bis: date) -> list[date]:
    return [von + timedelta(days=i) for i in range((bis - von).days + 1)]


def _gruppiere_nach_stempeltag(entries) -> dict:
    """{user_id: {lokales_datum: [eintraege]}} — Stempeltag, nicht Schichttag."""
    gruppe: dict[uuid.UUID, dict[date, list]] = {}
    for entry in entries:
        tag = lokales_datum(entry.timestamp)
        gruppe.setdefault(entry.user_id, {}).setdefault(tag, []).append(entry)
    return gruppe


@router.get("/mitarbeiter")
@limiter.limit(RATE_LIMITS["history"])
async def mitarbeiter_liste(
    request: Request,
    current_user: TokenPayload = Depends(require_planer_oder_backoffice),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Aktive Mitarbeiter fuer Auswahlfelder (Klon-Ziel, Matrix-Filter), department/crew scoped."""
    scope = await resolve_department_scope(db, current_user)
    allowed_ids = await load_scoped_user_ids(db, scope)
    if allowed_ids is not None and not allowed_ids:
        return []
    stmt = (
        select(Mitarbeiter.id, Mitarbeiter.name, Mitarbeiter.kolonne_id)
        .where(
            Mitarbeiter.tenant_id == tenant_id,
            Mitarbeiter.is_active.is_(True),
        )
        .order_by(Mitarbeiter.name.asc())
    )
    if allowed_ids is not None:
        stmt = stmt.where(Mitarbeiter.id.in_(list(allowed_ids)))
    rows = (await db.execute(stmt)).all()
    return [
        {"id": str(mid), "name": name, "kolonne_id": str(kid) if kid else None}
        for mid, name, kid in rows
    ]


@router.get("/matrix", response_model=TeamMatrixResponse)
@limiter.limit(RATE_LIMITS["admin"])
async def team_matrix(
    request: Request,
    von_datum: date = Query(..., description="Erster Tag (inklusive)"),
    bis_datum: date = Query(..., description="Letzter Tag (inklusive)"),
    kolonne_id: uuid.UUID | None = Query(default=None),
    current_user: TokenPayload = Depends(require_planer),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Team-/Kolonnen-Matrix fuer einen beliebigen Zeitraum (max. 92 Tage)."""
    if bis_datum < von_datum:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "bis_datum muss nach von_datum liegen",
        )
    if (bis_datum - von_datum).days + 1 > MAX_TAGE:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            f"Der Zeitraum darf maximal {MAX_TAGE} Tage umfassen",
        )

    tage = _tage(von_datum, bis_datum)
    heute = datetime.now(timezone.utc).astimezone().date()

    scope = await resolve_department_scope(db, current_user)
    allowed_ids = await load_scoped_user_ids(db, scope)
    allowed_kols: set[uuid.UUID] | None = None
    if not scope.is_tenant_wide:
        primary_kol = getattr(getattr(current_user, "mitarbeiter", None), "kolonne_id", None)
        allowed_kols = await load_allowed_kolonne_ids(db, scope, primary_kol)
        if kolonne_id is not None and (allowed_kols is None or kolonne_id not in allowed_kols):
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                "Zugriff außerhalb der eigenen Abteilung oder Kolonne nicht erlaubt",
            )

    # --- Mitarbeiter ---
    if allowed_ids is not None and not allowed_ids:
        mitarbeiter = []
    else:
        mitarbeiter_stmt = (
            select(Mitarbeiter)
            .where(
                Mitarbeiter.tenant_id == tenant_id,
                Mitarbeiter.is_active.is_(True),
            )
            .order_by(Mitarbeiter.name.asc())
        )
        if allowed_ids is not None:
            mitarbeiter_stmt = mitarbeiter_stmt.where(
                Mitarbeiter.id.in_(list(allowed_ids))
            )
        if kolonne_id is not None:
            mitarbeiter_stmt = mitarbeiter_stmt.where(
                Mitarbeiter.kolonne_id == kolonne_id
            )
        mitarbeiter = list((await db.execute(mitarbeiter_stmt)).scalars().all())
    user_ids = [m.id for m in mitarbeiter]

    kolonnen = {
        k.id: k.name
        for k in (
            await db.execute(
                select(Kolonne).where(Kolonne.tenant_id == tenant_id)
            )
        ).scalars().all()
        if allowed_kols is None or k.id in allowed_kols
    }

    # --- Feiertage ---
    feiertage = {
        f.datum: f.bezeichnung
        for f in (
            await db.execute(
                select(Feiertag).where(
                    Feiertag.tenant_id == tenant_id,
                    Feiertag.datum >= von_datum,
                    Feiertag.datum <= bis_datum,
                )
            )
        ).scalars().all()
    }

    # --- Eintraege (inkl. Vortag fuer Nachtschicht-Paarung) ---
    eintraege_start = lokale_mitternacht(von_datum - timedelta(days=1))
    eintraege_ende = lokale_mitternacht(bis_datum + timedelta(days=1)) - timedelta(
        microseconds=1
    )
    entries = (
        await ZeiteintragRepo(db).list_for_tenant_range(
            tenant_id=tenant_id,
            von_datum=eintraege_start,
            bis_datum=eintraege_ende,
            user_ids=user_ids,
        )
        if user_ids
        else []
    )
    nach_tag = _gruppiere_nach_stempeltag(entries)

    # --- Abwesenheiten ---
    antraege = list(
        (
            await db.execute(
                select(Antrag).where(
                    Antrag.tenant_id == tenant_id,
                    Antrag.user_id.in_(user_ids),
                    Antrag.status.in_(("genehmigt", "angezeigt")),
                    Antrag.von_datum <= bis_datum,
                    Antrag.bis_datum >= von_datum,
                )
            )
        ).scalars().all()
    ) if user_ids else []
    antraege_je_user: dict[uuid.UUID, list] = {}
    for antrag in antraege:
        antraege_je_user.setdefault(antrag.user_id, []).append(antrag)

    # --- Offene Korrekturantraege je Eintrag (Export-Sperre) ---
    offene_antraege = await KorrekturRepo(db).offene_fuer_eintraege(
        tenant_id=tenant_id, entry_ids=[e.id for e in entries]
    )
    offene_je_eintrag: dict[uuid.UUID, int] = {}
    for antrag in offene_antraege:
        if antrag.zeiteintrag_id is not None:
            offene_je_eintrag[antrag.zeiteintrag_id] = (
                offene_je_eintrag.get(antrag.zeiteintrag_id, 0) + 1
            )

    zeilen: list[MatrixMitarbeiter] = []
    for m in mitarbeiter:
        stempel_je_tag = nach_tag.get(m.id, {})
        zellen: dict[str, MatrixZelle] = {}
        for tag in tage:
            tages_eintraege = stempel_je_tag.get(tag, [])
            pairing = list(stempel_je_tag.get(tag - timedelta(days=1), [])) + list(
                tages_eintraege
            )
            offene = sum(
                offene_je_eintrag.get(e.id, 0) for e in tages_eintraege
            )
            bewertung = bewerte_tag(
                tag=tag,
                heute=heute,
                eintraege_des_tages=tages_eintraege,
                eintraege_fuer_pairing=pairing,
                ist_feiertag=tag in feiertage,
                abwesenheit=abwesenheit_fuer_tag(
                    antraege_je_user.get(m.id, []), tag
                ),
                offene_korrekturen=offene,
            )
            zellen[tag.isoformat()] = MatrixZelle(
                status=bewertung["status"],
                netto_stunden=round(bewertung["netto_sekunden"] / 3600, 2),
                pausen_minuten=bewertung["pausen_sekunden"] // 60,
                fehlbuchungen=bewertung["fehlbuchungen"],
                hinweise=bewertung["hinweise"],
                export_gesperrt=bewertung["export_gesperrt"],
                export_sperre_grund=bewertung["export_sperre_grund"],
                korrektur_offen=bewertung["korrektur_offen"],
            )
        zeilen.append(
            MatrixMitarbeiter(
                id=m.id,
                name=m.name,
                kolonne_id=m.kolonne_id,
                kolonne_name=kolonnen.get(m.kolonne_id) if m.kolonne_id else None,
                tage=zellen,
            )
        )

    logger.info(
        "team_matrix",
        tenant_id=str(tenant_id),
        von=str(von_datum),
        bis=str(bis_datum),
        mitarbeiter=len(zeilen),
    )

    return TeamMatrixResponse(
        von_datum=von_datum,
        bis_datum=bis_datum,
        tage=[
            MatrixTag(
                datum=tag,
                wochentag=_WOCHENTAGE[tag.weekday()],
                ist_wochenende=tag.weekday() >= 5,
                ist_feiertag=tag in feiertage,
                feiertag=feiertage.get(tag),
                ist_heute=tag == heute,
            )
            for tag in tage
        ],
        mitarbeiter=zeilen,
        legende={
            key: MatrixLegendeEintrag(**value)
            for key, value in STATUS_LEGENDE.items()
        },
        generiert_am=datetime.now(timezone.utc),
    )
