"""
TimeStamps Backend - Kiosk Verwaltung (MS 13)

The backoffice side of the terminal: issue and remove PINs and badges, block
an access. A PIN is valid four digits, not all equal and no run up or down;
the same PIN is never issued twice inside a tenant (a PIN names no employee,
so a duplicate would identify the wrong person).

Never write a PIN or a badge token into the audit trail - the badge token is
returned exactly once, when it is issued.
"""
from typing import Any, Dict, List, Optional
from uuid import UUID


from app.models.kiosk_zugang import KioskZugang
from app.services import kiosk_pin
from app.services.kiosk_service import KioskFehler, KioskService, jetzt_utc

ANLEITUNG_PIN = (
    "Die PIN muss aus genau vier Ziffern bestehen, darf nicht aus lauter "
    "gleichen Ziffern bestehen und keine Folge auf- oder absteigender Ziffern sein."
)


def _mitarbeiter_name(mitarbeiter) -> Dict[str, Any]:
    return {
        "vorname": mitarbeiter.vorname or "",
        "nachname": mitarbeiter.nachname or mitarbeiter.name or "",
    }


class KioskVerwaltungService(KioskService):
    async def zugaenge(self, tenant_id: UUID) -> Dict[str, Any]:
        zeilen: List[Dict[str, Any]] = []
        for mitarbeiter, zugang in await self.repo.verwaltung_zeilen(tenant_id=tenant_id):
            zeilen.append({
                "mitarbeiter_id": mitarbeiter.id,
                **_mitarbeiter_name(mitarbeiter),
                "pin_gesetzt": bool(zugang is not None and zugang.pin_hash),
                "badge_ausgestellt_am": (
                    zugang.badge_ausgestellt_am if zugang is not None else None
                ),
                "is_gesperrt": bool(zugang is not None and zugang.is_gesperrt),
                "letzte_anmeldung": (
                    zugang.letzte_anmeldung if zugang is not None else None
                ),
            })
        sperre = await self.repo.login_sperre(tenant_id=tenant_id)
        return {
            "zugaenge": zeilen,
            "login_sperre": (
                {"fehlversuche": sperre.fehlversuche, "gesperrt_bis": sperre.gesperrt_bis}
                if sperre is not None
                else None
            ),
        }

    async def setze_pin(
        self,
        *,
        tenant_id: UUID,
        mitarbeiter_id: UUID,
        pin: str,
        admin_id: UUID,
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> None:
        if not kiosk_pin.pin_zulaessig(pin):
            raise KioskFehler(422, ANLEITUNG_PIN)
        await self._mitarbeiter_oder_404(tenant_id, mitarbeiter_id)
        for zugang, _ in await self.repo.zugaenge_mit_pin(tenant_id=tenant_id):
            if zugang.mitarbeiter_id == mitarbeiter_id:
                continue
            if kiosk_pin.pruefe_pin(
                zugang.pin_hash, tenant_id, zugang.mitarbeiter_id, pin
            ):
                raise KioskFehler(422, "Diese PIN ist bereits vergeben.")

        zugang = await self._zugang_oder_anlegen(tenant_id, mitarbeiter_id)
        zugang.pin_hash = kiosk_pin.pin_hash(tenant_id, mitarbeiter_id, pin)
        zugang.pin_gesetzt_am = jetzt_utc()
        # the audit entry names the access, never the value
        await self.log(
            tenant_id, admin_id, "kiosk_pin_gesetzt",
            {"mitarbeiter_id": str(mitarbeiter_id)},
            entitaet_id=zugang.id, ip_adresse=ip_adresse, user_agent=user_agent,
        )

    async def entferne_pin(
        self,
        *,
        tenant_id: UUID,
        mitarbeiter_id: UUID,
        admin_id: UUID,
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> None:
        zugang = await self._zugang_oder_404(tenant_id, mitarbeiter_id)
        zugang.pin_hash = None
        zugang.pin_gesetzt_am = None
        await self.log(
            tenant_id, admin_id, "kiosk_pin_entfernt",
            {"mitarbeiter_id": str(mitarbeiter_id)},
            entitaet_id=zugang.id, ip_adresse=ip_adresse, user_agent=user_agent,
        )

    async def stelle_badge_aus(
        self,
        *,
        tenant_id: UUID,
        mitarbeiter_id: UUID,
        admin_id: UUID,
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> Dict[str, str]:
        """Replaces an existing badge; the plain token is returned once."""
        await self._mitarbeiter_oder_404(tenant_id, mitarbeiter_id)
        token = kiosk_pin.neuer_badge_token()
        zugang = await self._zugang_oder_anlegen(tenant_id, mitarbeiter_id)
        zugang.badge_hash = kiosk_pin.badge_hash(token)
        zugang.badge_ausgestellt_am = jetzt_utc()
        await self.log(
            tenant_id, admin_id, "kiosk_badge_ausgestellt",
            {"mitarbeiter_id": str(mitarbeiter_id)},
            entitaet_id=zugang.id, ip_adresse=ip_adresse, user_agent=user_agent,
        )
        return {"badge_token": token, "qr_inhalt": kiosk_pin.qr_inhalt(token)}

    async def widerrufe_badge(
        self,
        *,
        tenant_id: UUID,
        mitarbeiter_id: UUID,
        admin_id: UUID,
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> None:
        zugang = await self._zugang_oder_404(tenant_id, mitarbeiter_id)
        zugang.badge_hash = None
        zugang.badge_ausgestellt_am = None
        await self.log(
            tenant_id, admin_id, "kiosk_badge_widerrufen",
            {"mitarbeiter_id": str(mitarbeiter_id)},
            entitaet_id=zugang.id, ip_adresse=ip_adresse, user_agent=user_agent,
        )

    async def sperre_zugang(
        self,
        *,
        tenant_id: UUID,
        mitarbeiter_id: UUID,
        admin_id: UUID,
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> None:
        zugang = await self._zugang_oder_404(tenant_id, mitarbeiter_id)
        zugang.is_gesperrt = True
        await self.log(
            tenant_id, admin_id, "kiosk_zugang_gesperrt",
            {"mitarbeiter_id": str(mitarbeiter_id)},
            entitaet_id=zugang.id, ip_adresse=ip_adresse, user_agent=user_agent,
        )

    async def entsperre_zugang(
        self,
        *,
        tenant_id: UUID,
        mitarbeiter_id: UUID,
        admin_id: UUID,
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> None:
        zugang = await self._zugang_oder_404(tenant_id, mitarbeiter_id)
        zugang.is_gesperrt = False
        await self.log(
            tenant_id, admin_id, "kiosk_zugang_entsperrt",
            {"mitarbeiter_id": str(mitarbeiter_id)},
            entitaet_id=zugang.id, ip_adresse=ip_adresse, user_agent=user_agent,
        )

    # --- helpers ----------------------------------------------------------

    async def _mitarbeiter_oder_404(self, tenant_id: UUID, mitarbeiter_id: UUID):
        mitarbeiter = await self.repo.get_mitarbeiter(
            tenant_id=tenant_id, mitarbeiter_id=mitarbeiter_id
        )
        if mitarbeiter is None:
            raise KioskFehler(404, "Der Mitarbeiter wurde nicht gefunden.")
        return mitarbeiter

    async def _zugang_oder_404(self, tenant_id: UUID, mitarbeiter_id: UUID) -> KioskZugang:
        zugang = await self.repo.get_zugang(
            tenant_id=tenant_id, mitarbeiter_id=mitarbeiter_id
        )
        if zugang is None:
            raise KioskFehler(
                404, "Für diesen Mitarbeiter ist kein Kiosk-Zugang angelegt."
            )
        return zugang

    async def _zugang_oder_anlegen(self, tenant_id: UUID, mitarbeiter_id: UUID) -> KioskZugang:
        zugang = await self.repo.get_zugang(
            tenant_id=tenant_id, mitarbeiter_id=mitarbeiter_id
        )
        if zugang is None:
            zugang = self.repo.erzeuge_zugang(
                tenant_id=tenant_id, mitarbeiter_id=mitarbeiter_id
            )
            await self.session.flush()
        return zugang
