"""
TimeStamps Backend - Planung: Ressourcen-Details (MS 9)

Qualifications with expiry dates, time-valid hourly rates and blocked days
of one resource. The resource itself belongs to planung_stammdaten_service.
"""
from typing import Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ressource_details import (
    RessourceQualifikation,
    RessourceSperrzeit,
    RessourceStundensatz,
)
from app.repositories.audit_repo import AuditRepo
from app.repositories.planung_ressource_repo import PlanungRessourceRepo
from app.repositories.planung_stammdaten_repo import PlanungStammdatenRepo
from app.schemas.planung_ressource import (
    RessourceQualifikationIn,
    RessourceSperrzeitIn,
    RessourceStundensatzIn,
)
from app.services.planung_fehler import NichtGefunden, RegelVerletzt, Ungueltig
from app.services.planung_mapping import ressource_out, sperrzeit_out, stundensatz_out
from app.services.planung_saetze import ueberlappt_satz
from app.services.planung_stammdaten_common import audit_wert, pruefe_qualifikation


class PlanungRessourceDetailsService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repo = PlanungStammdatenRepo(session)
        self.ressourcen = PlanungRessourceRepo(session)
        self.audit = AuditRepo(session)

    async def _ressource(self, tenant_id: UUID, ressource_id: UUID):
        ressource = await self.ressourcen.get(tenant_id=tenant_id, ressource_id=ressource_id)
        if ressource is None:
            raise NichtGefunden("Ressource nicht gefunden")
        return ressource

    async def detail(self, *, tenant_id: UUID, ressource_id: UUID) -> dict:
        ressource = await self._ressource(tenant_id, ressource_id)
        saetze = await self.repo.liste_saetze(tenant_id=tenant_id, ressource_id=ressource_id)
        sperrzeiten = await self.repo.liste_sperrzeiten(
            tenant_id=tenant_id, ressource_id=ressource_id
        )
        return {
            **ressource_out(ressource),
            "stundensaetze": [stundensatz_out(satz) for satz in saetze],
            "sperrzeiten": [sperrzeit_out(sperrzeit) for sperrzeit in sperrzeiten],
        }

    # ===== Qualifikationen =====

    async def nachweis_anlegen(
        self,
        *,
        tenant_id: UUID,
        ressource_id: UUID,
        data: RessourceQualifikationIn,
        user_id: UUID,
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> RessourceQualifikation:
        await self._ressource(tenant_id, ressource_id)
        qualifikation_id = await pruefe_qualifikation(
            self.repo, tenant_id, data.qualifikation_id, feld="qualifikation_id"
        )
        if await self.repo.get_nachweis(
            tenant_id=tenant_id,
            ressource_id=ressource_id,
            qualifikation_id=qualifikation_id,
        ):
            raise RegelVerletzt("Qualifikation ist dieser Ressource bereits zugewiesen")
        nachweis = RessourceQualifikation(
            tenant_id=tenant_id,
            ressource_id=ressource_id,
            qualifikation_id=qualifikation_id,
            ausgestellt_am=data.ausgestellt_am,
            gueltig_bis=data.gueltig_bis,
        )
        # the response carries the ticket code, so the relationship is filled
        nachweis.qualifikation = await self.repo.get_qualifikation(
            tenant_id=tenant_id, qualifikation_id=qualifikation_id
        )
        self.repo.add_nachweis(nachweis)
        await self.session.flush()
        await self.audit.log(
            tenant_id=tenant_id,
            user_id=user_id,
            aktion="planung_qualifikation_zuweisen",
            entitaet_typ="ressource",
            entitaet_id=ressource_id,
            neuer_wert=audit_wert(
                qualifikation_id=qualifikation_id, gueltig_bis=data.gueltig_bis
            ),
            ip_adresse=ip_adresse,
            user_agent=user_agent,
        )
        return nachweis

    async def nachweis_entfernen(
        self,
        *,
        tenant_id: UUID,
        ressource_id: UUID,
        qualifikation_id: UUID,
        user_id: UUID,
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> None:
        await self._ressource(tenant_id, ressource_id)
        nachweis = await self.repo.get_nachweis(
            tenant_id=tenant_id,
            ressource_id=ressource_id,
            qualifikation_id=qualifikation_id,
        )
        if nachweis is None:
            raise Ungueltig("Qualifikation ist dieser Ressource nicht zugewiesen")
        await self.repo.delete_nachweis(nachweis)
        await self.audit.log(
            tenant_id=tenant_id,
            user_id=user_id,
            aktion="planung_qualifikation_entfernen",
            entitaet_typ="ressource",
            entitaet_id=ressource_id,
            alt_wert={"qualifikation_id": str(qualifikation_id)},
            ip_adresse=ip_adresse,
            user_agent=user_agent,
        )

    # ===== Stundensätze =====

    async def satz_anlegen(
        self,
        *,
        tenant_id: UUID,
        ressource_id: UUID,
        data: RessourceStundensatzIn,
        user_id: UUID,
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> RessourceStundensatz:
        await self._ressource(tenant_id, ressource_id)
        vorhandene = await self.repo.liste_saetze(tenant_id=tenant_id, ressource_id=ressource_id)
        if ueberlappt_satz(vorhandene, data.gueltig_von, data.gueltig_bis):
            raise RegelVerletzt("Stundensatz überschneidet sich mit einem bestehenden Zeitraum")
        satz = RessourceStundensatz(
            tenant_id=tenant_id,
            ressource_id=ressource_id,
            satz_eur=data.satz_eur,
            gueltig_von=data.gueltig_von,
            gueltig_bis=data.gueltig_bis,
        )
        self.repo.add_satz(satz)
        await self.session.flush()
        await self.audit.log(
            tenant_id=tenant_id,
            user_id=user_id,
            aktion="planung_stundensatz_anlegen",
            entitaet_typ="ressource",
            entitaet_id=ressource_id,
            neuer_wert=audit_wert(
                satz_eur=data.satz_eur,
                gueltig_von=data.gueltig_von,
                gueltig_bis=data.gueltig_bis,
            ),
            ip_adresse=ip_adresse,
            user_agent=user_agent,
        )
        return satz

    async def satz_entfernen(
        self,
        *,
        tenant_id: UUID,
        ressource_id: UUID,
        satz_id: UUID,
        user_id: UUID,
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> None:
        await self._ressource(tenant_id, ressource_id)
        satz = await self.repo.get_satz(
            tenant_id=tenant_id, ressource_id=ressource_id, satz_id=satz_id
        )
        if satz is None:
            raise Ungueltig("Stundensatz nicht gefunden")
        await self.repo.delete_satz(satz)
        await self.audit.log(
            tenant_id=tenant_id,
            user_id=user_id,
            aktion="planung_stundensatz_entfernen",
            entitaet_typ="ressource",
            entitaet_id=ressource_id,
            alt_wert=audit_wert(satz_id=satz_id, satz_eur=satz.satz_eur),
            ip_adresse=ip_adresse,
            user_agent=user_agent,
        )

    # ===== Sperrzeiten =====

    async def sperrzeit_anlegen(
        self,
        *,
        tenant_id: UUID,
        ressource_id: UUID,
        data: RessourceSperrzeitIn,
        user_id: UUID,
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> RessourceSperrzeit:
        await self._ressource(tenant_id, ressource_id)
        sperrzeit = RessourceSperrzeit(
            tenant_id=tenant_id,
            ressource_id=ressource_id,
            typ=data.typ.value,
            von=data.von,
            bis=data.bis,
            bezeichnung=data.bezeichnung,
        )
        self.repo.add_sperrzeit(sperrzeit)
        await self.session.flush()
        await self.audit.log(
            tenant_id=tenant_id,
            user_id=user_id,
            aktion="planung_sperrzeit_anlegen",
            entitaet_typ="ressource",
            entitaet_id=ressource_id,
            neuer_wert=audit_wert(typ=sperrzeit.typ, von=data.von, bis=data.bis),
            ip_adresse=ip_adresse,
            user_agent=user_agent,
        )
        return sperrzeit

    async def sperrzeit_entfernen(
        self,
        *,
        tenant_id: UUID,
        ressource_id: UUID,
        sperrzeit_id: UUID,
        user_id: UUID,
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> None:
        await self._ressource(tenant_id, ressource_id)
        sperrzeit = await self.repo.get_sperrzeit(
            tenant_id=tenant_id, ressource_id=ressource_id, sperrzeit_id=sperrzeit_id
        )
        if sperrzeit is None:
            raise Ungueltig("Sperrzeit nicht gefunden")
        await self.repo.delete_sperrzeit(sperrzeit)
        await self.audit.log(
            tenant_id=tenant_id,
            user_id=user_id,
            aktion="planung_sperrzeit_entfernen",
            entitaet_typ="ressource",
            entitaet_id=ressource_id,
            alt_wert=audit_wert(typ=sperrzeit.typ, von=sperrzeit.von, bis=sperrzeit.bis),
            ip_adresse=ip_adresse,
            user_agent=user_agent,
        )
