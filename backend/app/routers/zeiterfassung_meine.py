"""
TimeStamps Backend - Selbst-Stempeln Einstellungen & Status (/zeiterfassung/meine/*)

Endpunkt-Segregation (K-3, D-R1):
- GET /zeiterfassung/meine/status       Eigener Stempel-Status (nur current_user)
- PUT /zeiterfassung/meine/einstellungen Eigenes Flag erfasst_eigene_zeit
  ein-/ausschalten (nur fuer sich selbst, nie fuer Fremd-IDs, pruefer_readonly -> 403,
  AuditLog atomar in derselben Transaktion).
"""
from datetime import datetime, timedelta, timezone
from typing import Literal, Optional
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
import structlog

from app.core.auth import TokenPayload, get_current_tenant_id, get_current_user
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.db.database import get_db
from app.models.mitarbeiter import Mitarbeiter
from app.models.rollen import MitarbeiterRolle, darf_stempeln
from app.repositories.audit_repo import AuditRepo
from app.repositories.zeiteintrag_repo import ZeiteintragRepo
from app.services.arbzg_kontext import lade_arbzg_zeitzone
from app.services.arbzg_service import MIN_RUHEZEIT, letztes_schichtende
from app.services.clockin_service import letzter_stempel_im_fenster
from app.services.ist_abgleich_tag import tageszeitraum
from app.services.tenant_rundung import lade_mandanten_rundung
from app.utils.schichtpaarung import (
    LOKALE_ZEITZONE,
    SCHICHTGRENZEN_TYPEN,
    resolve_zeitzone,
)

logger = structlog.get_logger()

router = APIRouter(prefix="/zeiterfassung/meine", tags=["Zeiterfassung"])


# Stempel, die eine Arbeitszeit oder Pause oeffnen; ohne folgenden Schluss bleibt der Tag offen.
_OFFENE_TYPEN = ("kommen", "pause_start", "pause_ende", "dienstgang")


class MeineStempelEinstellungenRequest(BaseModel):
    """Self-service toggle fuer das eigene Stempel-Recht (kein user_id-Feld: K-7)."""

    erfasst_eigene_zeit: bool


class MeineStempelEinstellungenResponse(BaseModel):
    erfasst_eigene_zeit: bool
    darf_stempeln: bool
    ist_readonly: bool


class MeineZeitStatusResponse(BaseModel):
    erfasst_eigene_zeit: bool
    darf_stempeln: bool
    ist_readonly: bool
    status: Literal["ruht", "laeuft", "pause"]
    letzter_eintrag_typ: Optional[str] = None
    letzter_eintrag_am: Optional[datetime] = None
    heute_eintraege: int = 0
    offener_vortag_eintrag_id: Optional[uuid.UUID] = None
    offener_vortag_am: Optional[datetime] = None
    rundung_einstellung: str = "5_min"
    ruhezeit_aktiv: bool = False
    letztes_schichtende_am: Optional[datetime] = None
    ruhezeit_frei_ab: Optional[datetime] = None
    arbzg_zeitzone: str = "Europe/Berlin"


def _status_aus_letztem_typ(typ: Optional[str]) -> Literal["ruht", "laeuft", "pause"]:
    if typ in ("kommen", "pause_ende", "dienstgang"):
        return "laeuft"
    if typ == "pause_start":
        return "pause"
    return "ruht"


@router.get("/status", response_model=MeineZeitStatusResponse)
@limiter.limit(RATE_LIMITS["history"])
async def meine_zeit_status(
    request: Request,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Eigener Stempel-Status fuer Header-Widget & Cockpit-Panel (K-3: nur eigene Daten)."""
    m = current_user.mitarbeiter
    if m is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Mitarbeiterprofil nicht gefunden")

    ist_readonly = m.rolle == MitarbeiterRolle.PRUEFER_READONLY.value
    flag = bool(m.erfasst_eigene_zeit)
    erlaubt = darf_stempeln(m.rolle, flag)

    heute_lokal = datetime.now(LOKALE_ZEITZONE).date()
    von_utc, bis_utc = tageszeitraum(heute_lokal, heute_lokal)
    repo = ZeiteintragRepo(db)
    eintraege = await repo.list_for_user(
        tenant_id=tenant_id,
        user_id=current_user.user_id,
        von_datum=von_utc,
        bis_datum=bis_utc,
        limit=100,
    )
    # Der Stempel-Status ist der Blick des Stempelfolge-Gates (#92): letzter
    # Stempel seit gestern, nicht nur die Eintraege von heute. Die Karte
    # spiegelt ihn und bietet damit genau die Knöpfe, die das Gate annimmt.
    letzter = await letzter_stempel_im_fenster(
        repo, heute=heute_lokal, tenant_id=tenant_id, user_id=current_user.user_id
    )
    aktueller_status = _status_aus_letztem_typ(letzter.typ if letzter else None)

    # Letzter Stempel vor heute, egal wie alt: ist er offen (vergessenes
    # Ausstempeln -> Selbst-Erklaerendes Nachhol-Banner), bleibt der Hinweis bis
    # zur Korrektur (#92: vorher sieben Tage, aeltere Stempel blieben unsichtbar).
    offener_vortag_id: Optional[uuid.UUID] = None
    offener_vortag_am: Optional[datetime] = None
    _, vortag_bis = tageszeitraum(None, heute_lokal - timedelta(days=1))
    vor_heute = await repo.list_for_user(
        tenant_id=tenant_id,
        user_id=current_user.user_id,
        bis_datum=vortag_bis,
        limit=1,
    )
    offener = vor_heute[0] if vor_heute else None
    if offener is not None and getattr(offener, "typ", None) in _OFFENE_TYPEN:
        offener_vortag_id = getattr(offener, "id", None)
        offener_vortag_am = getattr(offener, "timestamp", None)

    raw_rundung = await lade_mandanten_rundung(db, tenant_id)
    rundung_einstellung = str(getattr(raw_rundung, "value", raw_rundung))

    raw_tz = await lade_arbzg_zeitzone(db, tenant_id)
    effektive_tz = raw_tz if isinstance(raw_tz, str) and raw_tz.strip() else LOKALE_ZEITZONE.key
    tz_obj = resolve_zeitzone(effektive_tz, fallback_on_invalid=True)

    ruhezeit_aktiv = False
    letztes_schichtende_am: Optional[datetime] = None
    ruhezeit_frei_ab: Optional[datetime] = None

    # Auch im Status "pause" (Gehen, danach Pause starten): die Ruhezeit haftet
    # am Schichtende, nicht am Statuswort (#38). Gleiche Abfrage wie das
    # Stempel-Gate: die zwei neuesten Schichtgrenzen.
    schichtgrenzen = await repo.list_for_user(
        tenant_id=tenant_id,
        user_id=current_user.user_id,
        typen=SCHICHTGRENZEN_TYPEN,
        limit=2,
    )
    gehen_ts = letztes_schichtende(schichtgrenzen)
    if isinstance(gehen_ts, datetime):
        ende_utc = (
            gehen_ts.replace(tzinfo=timezone.utc)
            if gehen_ts.tzinfo is None
            else gehen_ts.astimezone(timezone.utc)
        )
        now_utc = datetime.now(timezone.utc)
        frei_ab_utc = ende_utc + timedelta(seconds=MIN_RUHEZEIT)
        if now_utc < frei_ab_utc:
            ruhezeit_aktiv = True
            letztes_schichtende_am = ende_utc.astimezone(tz_obj)
            ruhezeit_frei_ab = frei_ab_utc.astimezone(tz_obj)

    return MeineZeitStatusResponse(
        erfasst_eigene_zeit=flag,
        darf_stempeln=erlaubt,
        ist_readonly=ist_readonly,
        status=aktueller_status,
        letzter_eintrag_typ=letzter.typ if letzter else None,
        letzter_eintrag_am=letzter.timestamp if letzter else None,
        heute_eintraege=len(eintraege),
        offener_vortag_eintrag_id=offener_vortag_id,
        offener_vortag_am=offener_vortag_am,
        rundung_einstellung=rundung_einstellung,
        ruhezeit_aktiv=ruhezeit_aktiv,
        letztes_schichtende_am=letztes_schichtende_am,
        ruhezeit_frei_ab=ruhezeit_frei_ab,
        arbzg_zeitzone=tz_obj.key,
    )


@router.put("/einstellungen", response_model=MeineStempelEinstellungenResponse)
@limiter.limit(RATE_LIMITS["update"])
async def meine_stempel_einstellungen_setzen(
    request: Request,
    data: MeineStempelEinstellungenRequest,
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Aktiviert oder deaktiviert das eigene Selbst-Stempeln (nur eigenes Konto, K-6).

    pruefer_readonly wird strikt mit 403 SELBST_STEMPELN_NICHT_FREIGEGEBEN abgelehnt.
    Jede Aenderung wird atomar im AuditLog protokolliert.
    """
    m = current_user.mitarbeiter
    if m is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Mitarbeiterprofil nicht gefunden")

    if m.rolle in (MitarbeiterRolle.ADMIN.value, MitarbeiterRolle.PRUEFER_READONLY.value):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            detail={
                "fehler_code": "SELBST_STEMPELN_NICHT_FREIGEGEBEN",
                "message": (
                    "Administratoren stempeln nicht im Admin-Konto."
                    if m.rolle == MitarbeiterRolle.ADMIN.value
                    else "Pruefer-Konten (read-only) koennen das Selbst-Stempeln nicht aktivieren."
                ),
                "hinweis": (
                    "Nutzen Sie fuer eigene Arbeitszeiten ein eigenstaendiges Mitarbeiter-Konto."
                    if m.rolle == MitarbeiterRolle.ADMIN.value
                    else "Reine Lese-Konten besitzen dauerhaft keinen Stempel-Zugang."
                ),
            },
        )

    result = await db.execute(
        select(Mitarbeiter).where(
            Mitarbeiter.id == current_user.user_id,
            Mitarbeiter.tenant_id == tenant_id,
        )
    )
    row = result.scalar_one_or_none()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Mitarbeiterprofil nicht gefunden")

    alt_wert = bool(row.erfasst_eigene_zeit)
    neu_wert = bool(data.erfasst_eigene_zeit)

    if alt_wert != neu_wert:
        row.erfasst_eigene_zeit = neu_wert
        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="stempel_recht_geaendert",
            entitaet_typ="mitarbeiter",
            entitaet_id=row.id,
            alt_wert={"erfasst_eigene_zeit": alt_wert},
            neuer_wert={
                "erfasst_eigene_zeit": neu_wert,
                "geaendert_am": datetime.now(timezone.utc).isoformat(),
            },
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        try:
            await db.commit()
        except Exception:
            await db.rollback()
            logger.error(
                "stempel_recht_persist_failed",
                tenant_id=str(tenant_id),
                user_id=str(current_user.user_id),
            )
            raise

    return MeineStempelEinstellungenResponse(
        erfasst_eigene_zeit=neu_wert,
        darf_stempeln=darf_stempeln(row.rolle, neu_wert),
        ist_readonly=False,
    )
