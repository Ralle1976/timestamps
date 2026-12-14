"""
TimeStamps Backend - Kiosk Service (MS 13)

Identity at the shared wall device: prove who is standing there with a PIN or
a badge and hand out a short-lived kiosk token. Nothing here ever logs a PIN
or a badge token.

Login lock: the PIN alone names no employee, so a wrong PIN cannot be blamed
on one access. Failed attempts are counted per tenant in kiosk_login_sperre
(one UPSERT, so parallel attempts of several workers cannot get lost): five in
a row pause the login for 60 seconds.
"""
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple
from uuid import UUID

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.kiosk_auth import kiosk_token_erstellen
from app.models.mitarbeiter import Mitarbeiter
from app.repositories.audit_repo import AuditRepo
from app.repositories.kiosk_repo import KioskRepo
from app.repositories.zeiteintrag_repo import ZeiteintragRepo
from app.services import kiosk_pin
from app.utils.schichtpaarung import lokales_datum
from app.utils.zeitfenster import lokale_mitternacht

logger = structlog.get_logger()

NICHT_ERKANNT = "PIN oder Badge nicht erkannt."
GESPERRT = "Zu viele Fehlversuche. Bitte 60 Sekunden warten."
STEMPEL_SEITE = 500


class KioskFehler(Exception):
    """Domain error of the terminal; the router maps it to its HTTP status."""

    def __init__(self, status_code: int, message: str, **details: Any):
        super().__init__(message)
        self.status_code = status_code
        self.message = message
        self.details = details


def jetzt_utc() -> datetime:
    return datetime.now(timezone.utc)


def mitarbeiter_kurz(mitarbeiter: Mitarbeiter) -> Dict[str, Any]:
    return {
        "id": mitarbeiter.id,
        "vorname": mitarbeiter.vorname or "",
        "nachname": mitarbeiter.nachname or mitarbeiter.name or "",
        "hat_foto": bool(getattr(mitarbeiter, "foto_storage_key", None)),
    }


class KioskService:
    """Session and shared helpers; the terminal reads and stamping live in
    kiosk_terminal_service."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.repo = KioskRepo(session)
        self.zeit_repo = ZeiteintragRepo(session)
        self.audit = AuditRepo(session)

    async def oeffne_session(
        self,
        tenant_id: UUID,
        *,
        pin: Optional[str] = None,
        badge: Optional[str] = None,
        jetzt: Optional[datetime] = None,
    ) -> Tuple[Mitarbeiter, str]:
        """Identifies the employee at the terminal; returns (employee, token)."""
        jetzt = jetzt or jetzt_utc()
        if bool(pin) == bool(badge):
            raise KioskFehler(422, "Bitte genau eine Angabe machen: PIN oder Badge.")
        sperre = await self.repo.login_sperre(tenant_id=tenant_id)
        if sperre is not None and kiosk_pin.sperre_aktiv(
            kiosk_pin.SperreZustand(sperre.fehlversuche, sperre.gesperrt_bis), jetzt
        ):
            # the lock answers before any PIN is compared or counted
            raise KioskFehler(429, GESPERRT, gesperrt_bis=sperre.gesperrt_bis)

        treffer = await self._suche(tenant_id, pin=pin, badge=badge)
        if treffer is None:
            _, gesperrt_bis = await self.repo.zaehle_fehlversuch(
                tenant_id=tenant_id,
                jetzt=jetzt,
                max_fehlversuche=kiosk_pin.MAX_FEHLVERSUCHE,
                sperrdauer=kiosk_pin.SPERRDAUER,
            )
            await self.session.commit()
            if gesperrt_bis is not None:
                await self.log(tenant_id, None, "kiosk_login_gesperrt",
                               {"gesperrt_bis": gesperrt_bis.isoformat()})
                await self.session.commit()
            raise KioskFehler(401, NICHT_ERKANNT)

        zugang, mitarbeiter = treffer
        await self.repo.setze_erfolg(tenant_id=tenant_id, jetzt=jetzt)
        zugang.letzte_anmeldung = jetzt
        if zugang.is_gesperrt:
            raise KioskFehler(
                403, "Dieser Kiosk-Zugang ist gesperrt. Bitte an die Verwaltung wenden."
            )
        if not mitarbeiter.is_active:
            raise KioskFehler(403, "Dieser Mitarbeiter ist nicht mehr aktiv.")
        if not mitarbeiter.erfasst_eigene_zeit:
            raise KioskFehler(
                403, "Für diesen Mitarbeiter ist die eigene Zeiterfassung nicht freigegeben."
            )
        await self.session.commit()
        return mitarbeiter, kiosk_token_erstellen(mitarbeiter)

    async def _suche(self, tenant_id: UUID, *, pin: Optional[str], badge: Optional[str]):
        if badge:
            token = kiosk_pin.badge_token_aus_qr(badge)
            if token is None:
                return None
            return await self.repo.finde_badge(
                tenant_id=tenant_id, badge_hash=kiosk_pin.badge_hash(token)
            )
        for zugang, mitarbeiter in await self.repo.zugaenge_mit_pin(tenant_id=tenant_id):
            if kiosk_pin.pruefe_pin(zugang.pin_hash, tenant_id, zugang.mitarbeiter_id, pin):
                return zugang, mitarbeiter
        return None

    async def stempel_seit_gestern(self, mitarbeiter: Mitarbeiter) -> List[Any]:
        """The stamps the state needs: yesterday and today (local days)."""
        heute = lokales_datum(jetzt_utc())
        return await self.zeit_repo.list_for_user(
            tenant_id=mitarbeiter.tenant_id,
            user_id=mitarbeiter.id,
            von_datum=lokale_mitternacht(heute - timedelta(days=1)),
            bis_datum=lokale_mitternacht(heute + timedelta(days=1)),
            limit=STEMPEL_SEITE,
            offset=0,
        )

    async def log(
        self,
        tenant_id: UUID,
        user_id: Optional[UUID],
        aktion: str,
        neuer_wert: Dict[str, Any],
        *,
        entitaet_id: Optional[UUID] = None,
        entitaet_typ: str = "kiosk_zugang",
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> None:
        await self.audit.log(
            tenant_id=tenant_id,
            user_id=user_id,
            aktion=aktion,
            entitaet_typ=entitaet_typ,
            entitaet_id=entitaet_id or tenant_id,
            neuer_wert=neuer_wert,
            ip_adresse=ip_adresse,
            user_agent=user_agent,
        )
