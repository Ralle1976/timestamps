"""
TimeStamps Backend - Planung: wirksamer Sichtbarkeits-Horizont (MS 9)

A crew row wins over the tenant row, which wins over the default of 28 days.
Only the tenant's role 'admin' writes the setting; planners may read it.
"""
from datetime import datetime, timedelta, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.planung_einstellung import STANDARD_HORIZONT_TAGE, PlanEinstellung
from app.repositories.audit_repo import AuditRepo
from app.repositories.planung_einstellung_repo import PlanungEinstellungRepo
from app.repositories.planung_stammdaten_repo import PlanungStammdatenRepo
from app.services.planung_fehler import Ungueltig


class PlanungEinstellungService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repo = PlanungEinstellungRepo(session)
        self.stammdaten = PlanungStammdatenRepo(session)

    async def wirksam(self, *, tenant_id: UUID, kolonne_id: Optional[UUID]) -> int:
        """Effective horizon: crew row, else tenant row, else 28 days."""
        if kolonne_id is not None:
            zeile = await self.repo.get_kolonne(tenant_id=tenant_id, kolonne_id=kolonne_id)
            if zeile is not None:
                return zeile.sichtbarkeits_horizont_tage
        zeile = await self.repo.get_mandant(tenant_id=tenant_id)
        return zeile.sichtbarkeits_horizont_tage if zeile is not None else STANDARD_HORIZONT_TAGE

    async def lesen(self, *, tenant_id: UUID, kolonne_id: Optional[UUID]) -> dict:
        """Answer shape of GET /planung/einstellungen."""
        mandant = await self.repo.get_mandant(tenant_id=tenant_id)
        mandant_tage = (
            mandant.sichtbarkeits_horizont_tage if mandant is not None else STANDARD_HORIZONT_TAGE
        )
        if kolonne_id is None:
            return {"horizont_tage": mandant_tage, "kolonne_id": None, "geerbt": False}
        zeile = await self.repo.get_kolonne(tenant_id=tenant_id, kolonne_id=kolonne_id)
        if zeile is None:
            return {"horizont_tage": mandant_tage, "kolonne_id": kolonne_id, "geerbt": True}
        return {
            "horizont_tage": zeile.sichtbarkeits_horizont_tage,
            "kolonne_id": kolonne_id,
            "geerbt": False,
        }

    async def speichern(
        self,
        *,
        tenant_id: UUID,
        kolonne_id: Optional[UUID],
        horizont_tage: int,
        updated_by: UUID,
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> dict:
        if kolonne_id is not None:
            kolonne = await self.stammdaten.get_kolonne(tenant_id=tenant_id, kolonne_id=kolonne_id)
            if kolonne is None:
                raise Ungueltig("kolonne_id verweist auf kein Objekt dieses Mandanten")
            zeile = await self.repo.get_kolonne(tenant_id=tenant_id, kolonne_id=kolonne_id)
        else:
            zeile = await self.repo.get_mandant(tenant_id=tenant_id)

        alt_wert = None
        if zeile is None:
            zeile = PlanEinstellung(
                tenant_id=tenant_id,
                kolonne_id=kolonne_id,
                sichtbarkeits_horizont_tage=horizont_tage,
                updated_by=updated_by,
            )
            self.repo.add(zeile)
        else:
            alt_wert = {"sichtbarkeits_horizont_tage": zeile.sichtbarkeits_horizont_tage}
            zeile.sichtbarkeits_horizont_tage = horizont_tage
            zeile.updated_by = updated_by
        await self.session.flush()

        await AuditRepo(self.session).log(
            tenant_id=tenant_id,
            user_id=updated_by,
            aktion="planung_einstellung_aendern",
            entitaet_typ="plan_einstellung",
            entitaet_id=zeile.id,
            alt_wert=alt_wert,
            neuer_wert={
                "sichtbarkeits_horizont_tage": horizont_tage,
                "kolonne_id": str(kolonne_id) if kolonne_id else None,
            },
            ip_adresse=ip_adresse,
            user_agent=user_agent,
        )
        return await self.lesen(tenant_id=tenant_id, kolonne_id=kolonne_id)


def sichtbar_bis_iso(horizont_tage: int, jetzt: Optional[datetime] = None) -> str:
    """Upper edge of the horizon as ISO timestamp (response of GET /horizont)."""
    jetzt = jetzt or datetime.now(timezone.utc)
    return (jetzt + timedelta(days=horizont_tage)).isoformat()
