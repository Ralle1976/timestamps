"""TimeStamps Backend - Kolonnen-Sammelstempeln & Demo-Vortag-Simulation.

Erlaubt Kolonnenfuehrern (fuer die eigene Kolonne) und Administratoren, mehrere
oder alle Mitglieder einer Kolonne geschlossen ein-/auszustempeln oder gezielt
einzelne Mitglieder in den Feierabend zu schicken — inklusive ArbZG-Pruefung,
Auto-Abschluss offener Auftragsbuchungen bei Feierabend und GoBD-Audit.
"""
from __future__ import annotations

from datetime import datetime, time, timedelta, timezone
from typing import List, Literal, Optional
import uuid
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import TokenPayload, get_current_tenant_id, get_current_user
from app.core.config import settings
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.core.stempel_gate import require_stempel_berechtigung
from app.db.database import get_db
from app.models.auftrag import Auftrag
from app.models.kolonne import Kolonne
from app.models.kolonne_mitglied import KolonneMitglied
from app.models.mitarbeiter import Mitarbeiter
from app.models.rollen import darf_stempeln
from app.models.zeiteintrag import Zeiteintrag
from app.repositories.audit_repo import AuditRepo
from app.repositories.zeitbuchung_repo import ZeitbuchungRepo
from app.repositories.zeiteintrag_repo import ZeiteintragRepo
from app.services.arbzg_service import ArbZGService, ArbZGViolation
from app.services.clockin_service import _assert_tenant_reference, letzter_stempel_im_fenster
from app.services.tenant_rundung import lade_mandanten_rundung
from app.utils.rundung import rundung_service

router = APIRouter(prefix="/zeiterfassung", tags=["Zeiterfassung"])
BERLIN_TZ = ZoneInfo("Europe/Berlin")


class KolonneStempelRequest(BaseModel):
    kolonne_id: uuid.UUID
    typ: Literal["kommen", "gehen", "pause_start", "pause_ende", "dienstgang"]
    mitglieder_ids: Optional[List[uuid.UUID]] = None
    alle_mitglieder: bool = False
    auftrag_id: Optional[uuid.UUID] = None
    notiz: Optional[str] = Field(None, max_length=500)


class KolonneStempelErgebnisItem(BaseModel):
    mitarbeiter_id: uuid.UUID
    name: str
    ergebnis: Literal["gebucht", "uebersprungen", "abgelehnt"]
    grund: Optional[str] = None


class KolonneStempelResponse(BaseModel):
    kolonne_id: uuid.UUID
    typ: str
    gebucht_anzahl: int
    uebersprungen_anzahl: int
    abgelehnt_anzahl: int
    details: List[KolonneStempelErgebnisItem]


class DemoSimulateForgottenResponse(BaseModel):
    zeiteintrag_id: uuid.UUID
    datum_lokal: str
    hinweis: str


@router.post("/kolonne-stempeln", response_model=KolonneStempelResponse)
@limiter.limit(RATE_LIMITS["clockin"])
async def kolonne_stempeln(
    request: Request,
    data: KolonneStempelRequest,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Stempelt ausgewählte Mitglieder oder die ganze Kolonne in Arbeitszeit / Feierabend."""
    actor = current_user.mitarbeiter
    rolle = actor.rolle if actor else None
    if actor is None or not actor.is_active or rolle not in ("admin", "kolonnenführer"):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            detail="Kolonnen-Stempeln erfordert die Rolle kolonnenführer oder admin.",
        )

    kol = (
        await db.execute(
            select(Kolonne).where(Kolonne.tenant_id == tenant_id, Kolonne.id == data.kolonne_id)
        )
    ).scalar_one_or_none()
    if kol is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Kolonne nicht gefunden")
    if rolle == "kolonnenführer" and kol.kolonnenfuehrer_id != current_user.user_id:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            detail="Sie dürfen nur Ihre eigene zugewiesene Kolonne stempeln.",
        )
    # the order on the stamp is a reference like in the own gate (clockin_service)
    await _assert_tenant_reference(db, Auftrag, data.auftrag_id, tenant_id, "Auftrag")

    member_ids = list(
        (
            await db.execute(
                select(KolonneMitglied.user_id).where(
                    KolonneMitglied.tenant_id == tenant_id,
                    KolonneMitglied.kolonne_id == kol.id,
                )
            )
        ).scalars().all()
    )
    allowed_set = set(member_ids)
    if data.alle_mitglieder or not data.mitglieder_ids:
        target_ids = list(dict.fromkeys(member_ids))
    else:
        invalid = [mid for mid in data.mitglieder_ids if mid not in allowed_set]
        if invalid:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Mindestens ein gewählter Mitarbeiter gehört nicht zu dieser Kolonne.",
            )
        target_ids = list(dict.fromkeys(data.mitglieder_ids))

    if not target_ids:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Diese Kolonne enthält noch keine zugewiesenen Mitglieder.",
        )

    emps = (
        await db.execute(
            select(Mitarbeiter).where(
                Mitarbeiter.tenant_id == tenant_id,
                Mitarbeiter.id.in_(target_ids),
                Mitarbeiter.is_active.is_(True),
            )
        )
    ).scalars().all()
    emp_map = {e.id: e for e in emps}

    server_time = datetime.now(timezone.utc)
    tenant_rounding = await lade_mandanten_rundung(db, tenant_id)
    gerundete_zeit = rundung_service.runde_zeit(
        timestamp=server_time, rundung=tenant_rounding, richtung="mathematisch"
    )
    zeiteintrag_repo = ZeiteintragRepo(db)
    buchung_repo = ZeitbuchungRepo(db)
    audit_repo = AuditRepo(db)
    arbzg = ArbZGService(db)
    heute_lokal = server_time.astimezone(BERLIN_TZ).date()

    details: List[KolonneStempelErgebnisItem] = []
    gebucht = 0
    uebersprungen = 0
    abgelehnt = 0

    for mid in target_ids:
        emp = emp_map.get(mid)
        if emp is None:
            uebersprungen += 1
            details.append(
                KolonneStempelErgebnisItem(
                    mitarbeiter_id=mid, name=str(mid)[:8], ergebnis="uebersprungen", grund="Inaktiv"
                )
            )
            continue
        if not darf_stempeln(emp.rolle, bool(emp.erfasst_eigene_zeit)):
            uebersprungen += 1
            details.append(
                KolonneStempelErgebnisItem(
                    mitarbeiter_id=mid,
                    name=emp.name,
                    ergebnis="uebersprungen",
                    grund="Verwaltungs-/Prüferkonto ohne Stempelrecht",
                )
            )
            continue

        # Status-Konsistenz: doppelten identischen Zustand sauber ueberspringen.
        # Gleiches Fenster wie das eigene Gate (#92).
        letzter = await letzter_stempel_im_fenster(
            zeiteintrag_repo, heute=heute_lokal, tenant_id=tenant_id, user_id=mid
        )
        last_typ = letzter.typ if letzter else None
        if data.typ == "kommen" and last_typ in ("kommen", "pause_ende", "dienstgang"):
            uebersprungen += 1
            details.append(
                KolonneStempelErgebnisItem(
                    mitarbeiter_id=mid,
                    name=emp.name,
                    ergebnis="uebersprungen",
                    grund="Bereits eingestempelt",
                )
            )
            continue
        if data.typ == "gehen" and (last_typ is None or last_typ == "gehen"):
            uebersprungen += 1
            details.append(
                KolonneStempelErgebnisItem(
                    mitarbeiter_id=mid,
                    name=emp.name,
                    ergebnis="uebersprungen",
                    grund="Bereits im Feierabend",
                )
            )
            continue

        try:
            await arbzg.validate_clock_in(
                tenant_id=tenant_id,
                user_id=mid,
                clock_time=server_time,
                typ=data.typ,
                ip_adresse=request.client.host if request.client else None,
                user_agent=request.headers.get("User-Agent"),
            )
        except ArbZGViolation as exc:
            abgelehnt += 1
            details.append(
                KolonneStempelErgebnisItem(
                    mitarbeiter_id=mid,
                    name=emp.name,
                    ergebnis="abgelehnt",
                    grund=str(exc),
                )
            )
            continue

        entry = await zeiteintrag_repo.create(
            tenant_id=tenant_id,
            user_id=mid,
            typ=data.typ,
            timestamp=server_time,
            timestamp_gerundet=gerundete_zeit,
            notiz=data.notiz or f"Kolonnen-Stempel durch {actor.name}",
            auftrag_id=data.auftrag_id,
            kolonne_id=kol.id,
            device_info=request.headers.get("User-Agent"),
            is_manual=False,
            occurred_at_utc=server_time,
            server_received_at_utc=server_time,
            event_timezone="Europe/Berlin",
            client_clock_drift_sec=0,
        )
        entry.erstellt_von_user_id = current_user.user_id

        if data.typ == "gehen":
            open_b = await buchung_repo.offene_buchung_sperrend(
                tenant_id=tenant_id, user_id=mid
            )
            if open_b is not None:
                await buchung_repo.beenden(
                    open_b,
                    end_zeit=server_time,
                )

        await audit_repo.log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="kolonne_stempeln",
            entitaet_typ="zeiteintrag",
            entitaet_id=entry.id,
            neuer_wert={
                "typ": data.typ,
                "ziel_mitarbeiter_id": str(mid),
                "kolonne_id": str(kol.id),
                "timestamp": server_time.isoformat(),
            },
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        gebucht += 1
        details.append(
            KolonneStempelErgebnisItem(
                mitarbeiter_id=mid, name=emp.name, ergebnis="gebucht"
            )
        )

    await db.commit()
    return KolonneStempelResponse(
        kolonne_id=kol.id,
        typ=data.typ,
        gebucht_anzahl=gebucht,
        uebersprungen_anzahl=uebersprungen,
        abgelehnt_anzahl=abgelehnt,
        details=details,
    )


@router.post("/demo/simulate-forgotten-clockout", response_model=DemoSimulateForgottenResponse)
@limiter.limit(RATE_LIMITS["clockin"])
async def demo_simulate_forgotten_clockout(
    request: Request,
    current_user: TokenPayload = Depends(get_current_user),
    _stempel_gate: None = Depends(require_stempel_berechtigung),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Demo-Helfer: erzeugt ein offenes 'Kommen' am letzten Werktag ohne 'Gehen'."""
    if not settings.DEMO_MODE or settings.ENVIRONMENT == "production":
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")

    now_berlin = datetime.now(BERLIN_TZ)
    tag = now_berlin.date() - timedelta(days=1)
    while tag.weekday() >= 5:
        tag -= timedelta(days=1)
    vortag_dt = datetime.combine(tag, time(7, 15), tzinfo=BERLIN_TZ).astimezone(timezone.utc)

    # Vorhandene Eintraege an diesem Vortag stornieren, damit das Szenario sauber offen ist
    vorhandene = (
        await db.execute(
            select(Zeiteintrag).where(
                Zeiteintrag.tenant_id == tenant_id,
                Zeiteintrag.user_id == current_user.user_id,
                Zeiteintrag.is_storniert.is_(False),
                Zeiteintrag.timestamp >= vortag_dt - timedelta(hours=2),
                Zeiteintrag.timestamp < vortag_dt + timedelta(hours=20),
            )
        )
    ).scalars().all()
    for e in vorhandene:
        e.is_storniert = True
        e.storno_grund = "Demo-Szenario: Vergessenes Ausstempeln simulieren"

    bind = getattr(db, "bind", None)
    is_sqlite = getattr(getattr(bind, "dialect", None), "name", "") == "sqlite"
    if not is_sqlite:
        await db.execute(text("SET LOCAL app.erlaube_historischen_stempel = 'on'"))
    neu = Zeiteintrag(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        user_id=current_user.user_id,
        kolonne_id=current_user.mitarbeiter.kolonne_id if current_user.mitarbeiter else None,
        typ="kommen",
        timestamp=vortag_dt,
        timestamp_gerundet=vortag_dt,
        occurred_at_utc=vortag_dt,
        server_received_at_utc=datetime.now(timezone.utc),
        event_timezone="Europe/Berlin",
        notiz="Demo-Simulation: Arbeitsbeginn Vortag (Ausstempeln vergessen)",
        is_manual=False,
    )
    db.add(neu)
    await db.flush()
    if not is_sqlite:
        await db.execute(text("SET LOCAL app.erlaube_historischen_stempel = 'off'"))
    await db.commit()

    return DemoSimulateForgottenResponse(
        zeiteintrag_id=neu.id,
        datum_lokal=tag.isoformat(),
        hinweis="Offenes 'Kommen' vom Vortag erzeugt — UI zeigt jetzt das Nachhol-Banner.",
    )
