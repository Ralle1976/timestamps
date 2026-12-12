"""
TimeStamps Backend - Hinweis Service (MS 13)

Proactive notices of a tenant: forgotten clock-outs, requests waiting too long,
expiring certificates, order budgets and account balances beyond the amber
threshold. The hints are computed on every read (no job, no stale state); only
the quittungen are stored.

Visibility follows the role: the backoffice sees everything, everyone else only
their own stamps, requests and account.
"""
from dataclasses import asdict
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Dict, List, Optional, Tuple
from uuid import UUID

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.audit_repo import AuditRepo
from app.repositories.hinweis_repo import HinweisRepo
from app.repositories.tenant_settings_repo import TenantSettingsRepo
from app.schemas.hinweise import (
    HinweisItem,
    HinweisRegelnPutRequest,
    HinweisZaehler,
    validiere_regeln,
    wirksame_regeln,
)
from app.services import hinweis_regeln as regeln_modul
from app.services.hinweis_regeln import (
    Auftragsbudget,
    Hinweis,
    HinweisDaten,
    Kontosaldo,
)
from app.utils.schichtpaarung import LOKALE_ZEITZONE

logger = structlog.get_logger()

ENTITAET = "tenant_settings"
BACKOFFICE_ROLLEN = ("admin", "kolonnenführer")
# Rows younger than this can never carry a hint (the smallest threshold is 1 h).
MINDESTALTER = timedelta(hours=1)


def ist_backoffice(rolle: Optional[str]) -> bool:
    return rolle in BACKOFFICE_ROLLEN


class HinweisService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repo = HinweisRepo(session)
        self.settings = TenantSettingsRepo(session)
        self.audit = AuditRepo(session)

    # --- rules ------------------------------------------------------------

    async def regeln(self, tenant_id: UUID) -> Dict[str, int]:
        row = await self.settings.get(tenant_id=tenant_id)
        return wirksame_regeln(row.hinweis_regeln if row is not None else None)

    async def speichere_regeln(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        data: HinweisRegelnPutRequest,
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> Dict[str, int]:
        regeln = validiere_regeln(data.regeln)
        row = await self.settings.get_or_create(tenant_id=tenant_id)
        alt = wirksame_regeln(row.hinweis_regeln)
        row.hinweis_regeln = regeln
        await self.session.flush()
        await self.audit.log(
            tenant_id=tenant_id,
            user_id=user_id,
            aktion="hinweis_regeln_update",
            entitaet_typ=ENTITAET,
            entitaet_id=row.id,
            alt_wert=alt,
            neuer_wert=regeln,
            ip_adresse=ip_adresse,
            user_agent=user_agent,
        )
        return regeln

    # --- evaluation -------------------------------------------------------

    async def sammle(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        rolle: Optional[str],
        jetzt: Optional[datetime] = None,
    ) -> Tuple[List[Hinweis], Dict[str, int]]:
        """Hints of the caller after role filter and quittungen, plus the rules."""
        jetzt = jetzt or datetime.now(LOKALE_ZEITZONE)
        regeln = await self.regeln(tenant_id)
        daten = await self._daten(tenant_id, regeln, jetzt)
        hinweise = regeln_modul.bewerte_hinweise(daten, regeln=regeln, jetzt=jetzt)
        sichtbar = regeln_modul.filtere_nach_rolle(
            hinweise, user_id=user_id, ist_backoffice=ist_backoffice(rolle)
        )
        quittiert = await self.repo.quittierte_schluessel(tenant_id=tenant_id, jetzt=jetzt)
        return regeln_modul.ohne_quittierte(sichtbar, quittiert), regeln

    async def liste(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        rolle: Optional[str],
        jetzt: Optional[datetime] = None,
    ) -> Tuple[List[Hinweis], Dict[str, int], Dict[str, int], datetime]:
        jetzt = jetzt or datetime.now(LOKALE_ZEITZONE)
        hinweise, regeln = await self.sammle(
            tenant_id=tenant_id, user_id=user_id, rolle=rolle, jetzt=jetzt
        )
        return hinweise, regeln_modul.zaehle_hinweise(hinweise), regeln, jetzt

    async def zaehler(
        self, *, tenant_id: UUID, user_id: UUID, rolle: Optional[str]
    ) -> Dict[str, int]:
        hinweise, _ = await self.sammle(tenant_id=tenant_id, user_id=user_id, rolle=rolle)
        return regeln_modul.zaehle_hinweise(hinweise)

    async def _daten(
        self, tenant_id: UUID, regeln: Dict[str, int], jetzt: datetime
    ) -> HinweisDaten:
        vor = jetzt - MINDESTALTER
        heute = jetzt.astimezone(LOKALE_ZEITZONE).date()
        stempel = await self.repo.stempel_kandidaten(tenant_id=tenant_id, jetzt=jetzt)
        antraege = await self.repo.offene_antraege(tenant_id=tenant_id, vor=vor)
        korrekturen = await self.repo.offene_korrekturantraege(tenant_id=tenant_id, vor=vor)
        zertifikate = await self.repo.ablaufende_zertifikate(
            tenant_id=tenant_id,
            bis=heute + timedelta(days=regeln["zertifikat_tage"]),
        )
        budgets = await self._budgets(tenant_id)
        konten = [
            Kontosaldo(user_id=user_id, saldo=saldo)
            for user_id, saldo in await self.repo.kontosalden(tenant_id=tenant_id)
        ]
        beteiligte = {eintrag.user_id for eintrag in stempel}
        beteiligte |= {row.user_id for row in antraege}
        beteiligte |= {row.user_id for row in korrekturen}
        beteiligte |= {row.mitarbeiter_id for row in zertifikate}
        beteiligte |= {konto.user_id for konto in konten}
        return HinweisDaten(
            stempel=stempel,
            antraege=antraege,
            korrektur_antraege=korrekturen,
            zertifikate=zertifikate,
            auftragsbudgets=budgets,
            kontosalden=konten,
            namen=await self.repo.mitarbeiter_namen(
                tenant_id=tenant_id, user_ids=list(beteiligte)
            ),
        )

    async def _budgets(self, tenant_id: UUID) -> List[Auftragsbudget]:
        auftraege = await self.repo.auftraege_mit_budget(tenant_id=tenant_id)
        ist = await self.repo.ist_stunden_je_auftrag(
            tenant_id=tenant_id, auftrag_ids=[auftrag.id for auftrag in auftraege]
        )
        return [
            Auftragsbudget(
                auftrag_id=auftrag.id,
                nummer=auftrag.nummer,
                name=auftrag.name,
                budget_stunden=auftrag.budget_stunden,
                ist_stunden=ist.get(auftrag.id, Decimal("0")),
            )
            for auftrag in auftraege
        ]

    # --- quittung ---------------------------------------------------------

    async def quittiere(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        rolle: Optional[str],
        schluessel: str,
        grund: Optional[str] = None,
    ) -> None:
        """Hides one hint for seven days. Only a hint the caller can see may be
        quittiert - an unknown or foreign key is 404, not a silent insert."""
        jetzt = datetime.now(LOKALE_ZEITZONE)
        hinweise, _ = await self.sammle(
            tenant_id=tenant_id, user_id=user_id, rolle=rolle, jetzt=jetzt
        )
        passend = next((h for h in hinweise if h.schluessel == schluessel), None)
        if passend is None:
            raise LookupError("Der Hinweis ist nicht mehr aktuell.")
        await self.repo.quittierung_speichern(
            tenant_id=tenant_id,
            schluessel=schluessel,
            regel=passend.regel,
            schwere=passend.schwere,
            entitaet_typ=passend.entitaet_typ,
            entitaet_id=passend.entitaet_id,
            quittiert_von=user_id,
            grund=grund,
            jetzt=jetzt,
            gueltig_bis=regeln_modul.quittierung_gueltig_bis(jetzt),
        )
        await self.audit.log(
            tenant_id=tenant_id,
            user_id=user_id,
            aktion="hinweis_quittiert",
            entitaet_typ=passend.entitaet_typ,
            entitaet_id=passend.entitaet_id,
            neuer_wert={"schluessel": schluessel, "grund": grund},
        )


def als_items(hinweise: List[Hinweis]) -> List[HinweisItem]:
    return [HinweisItem(**asdict(hinweis)) for hinweis in hinweise]


def zaehler_view(zaehler: Dict[str, int]) -> HinweisZaehler:
    return HinweisZaehler(warnung=zaehler["warnung"], kritisch=zaehler["kritisch"])
