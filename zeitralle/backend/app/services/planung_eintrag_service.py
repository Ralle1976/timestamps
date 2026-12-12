"""
TimeStamps Backend - Planung: Termin-Service (MS 9)

Create, change, status chain and replacement of planned entries. The
conflict guard runs when times or resources change and on every transition
to vorgemerkt/freigegeben; a draft is always saved, anything else needs
force. Each write shares one transaction with its audit entry.
"""
from datetime import datetime
from typing import List, Optional, Sequence, Tuple
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.planung_eintrag import PlanEintrag
from app.models.ressource import Ressource
from app.repositories.audit_repo import AuditRepo
from app.repositories.planung_eintrag_repo import PlanEintragRepo
from app.repositories.planung_ressource_repo import PlanungRessourceRepo
from app.repositories.planung_stammdaten_repo import PlanungStammdatenRepo
from app.schemas.planung_eintrag import TerminIn, TerminPatch, TerminStatusIn
from app.services.planung_fehler import KonfliktBlockiert, Ungueltig
from app.services.planung_arbeitstage import arbzg_hinweise
from app.services.planung_arbeitstage_service import PlanungArbeitstageService
from app.services.planung_konflikt import Konflikt, blockiert, konflikt_meldung
from app.services.planung_konflikt_service import PlanungKonfliktService
from app.services.planung_regeln import VEROEFFENTLICHEND, uebergang_erlaubt
from app.services.planung_stammdaten_common import audit_wert


class PlanungEintragService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.eintraege = PlanEintragRepo(session)
        self.ressourcen = PlanungRessourceRepo(session)
        self.stammdaten = PlanungStammdatenRepo(session)
        self.konflikt = PlanungKonfliktService(session)
        self.arbeitstage_service = PlanungArbeitstageService(session)
        self.audit = AuditRepo(session)

    async def anlegen(
        self,
        *,
        tenant_id: UUID,
        data: TerminIn,
        created_by: UUID,
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> Tuple[PlanEintrag, List[PlanEintrag], List[Konflikt], List[str]]:
        """Create one entry, or one block per allowed day when days are skipped.

        Returns the entry, its additional blocks, the conflicts and the
        ArbZG/§3b-EStG hints for the exceptions in use.
        """
        self._zeitraum_pruefen(data.start, data.ende)
        auftrag, kolonne = await self._referenzen(tenant_id, data.auftrag_id, data.kolonne_id)
        ressourcen = await self._ressourcen_laden(tenant_id, data.ressourcen_ids)
        segmente = await self.arbeitstage_service.segmente(
            tenant_id,
            start=data.start,
            ende=data.ende,
            include_saturdays=data.include_saturdays,
            include_sundays=data.include_sundays,
            include_holidays=data.include_holidays,
        )

        erstellt: List[PlanEintrag] = []
        for segment in segmente:
            eintrag = await self.eintraege.add(
                tenant_id=tenant_id,
                titel=data.titel,
                start=segment.von,
                ende=segment.bis,
                ressourcen=ressourcen,
                status="entwurf",
                auftrag_id=data.auftrag_id,
                kolonne_id=data.kolonne_id,
                notiz=data.notiz,
                ausnahme_grund=data.ausnahme_grund,
                created_by=created_by,
            )
            eintrag.include_saturdays = data.include_saturdays
            eintrag.include_sundays = data.include_sundays
            eintrag.include_holidays = data.include_holidays
            # the response names order and crew, so the relationships are set too
            eintrag.auftrag = auftrag
            eintrag.kolonne = kolonne
            erstellt.append(eintrag)

        konflikte: List[Konflikt] = []
        for eintrag in erstellt:
            konflikte.extend(await self._pruefen(tenant_id, eintrag))

        for eintrag in erstellt:
            await self.audit.log(
                tenant_id=tenant_id,
                user_id=created_by,
                aktion="planung_eintrag_anlegen",
                entitaet_typ="plan_eintrag",
                entitaet_id=eintrag.id,
                neuer_wert=self._wert(eintrag),
                ip_adresse=ip_adresse,
                user_agent=user_agent,
            )
        hinweise = arbzg_hinweise(
            include_sundays=data.include_sundays,
            include_holidays=data.include_holidays,
        )
        return erstellt[0], erstellt[1:], konflikte, hinweise

    async def aendern(
        self,
        *,
        tenant_id: UUID,
        eintrag: PlanEintrag,
        data: TerminPatch,
        force: bool,
        user_id: UUID,
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> Tuple[PlanEintrag, List[Konflikt]]:
        aenderungen = data.model_dump(exclude_unset=True)
        start = aenderungen.get("start") or eintrag.start
        ende = aenderungen.get("ende") or eintrag.ende
        self._zeitraum_pruefen(start, ende)
        auftrag, kolonne = await self._referenzen(
            tenant_id,
            aenderungen.get("auftrag_id") if "auftrag_id" in aenderungen else eintrag.auftrag_id,
            aenderungen.get("kolonne_id") if "kolonne_id" in aenderungen else eintrag.kolonne_id,
        )

        if "ressourcen_ids" in aenderungen:
            eintrag.ressourcen = await self._ressourcen_laden(tenant_id, data.ressourcen_ids or [])
        if "auftrag_id" in aenderungen:
            eintrag.auftrag = auftrag
            eintrag.auftrag_id = auftrag.id if auftrag is not None else None
        if "kolonne_id" in aenderungen:
            eintrag.kolonne = kolonne
            eintrag.kolonne_id = kolonne.id if kolonne is not None else None
        for feld in ("titel", "notiz", "ausnahme_grund"):
            if feld in aenderungen:
                setattr(eintrag, feld, aenderungen[feld])
        for feld in ("include_saturdays", "include_sundays", "include_holidays"):
            if feld in aenderungen and aenderungen[feld] is not None:
                setattr(eintrag, feld, aenderungen[feld])
        if "start" in aenderungen or "ende" in aenderungen:
            await self.arbeitstage_service.pruefe_zeitraum(
                tenant_id,
                start=start,
                ende=ende,
                include_saturdays=eintrag.include_saturdays,
                include_sundays=eintrag.include_sundays,
                include_holidays=eintrag.include_holidays,
            )
        eintrag.start = start
        eintrag.ende = ende
        await self.session.flush()

        neu_pruefen = any(feld in aenderungen for feld in ("start", "ende", "ressourcen_ids"))
        konflikte = await self._pruefen(tenant_id, eintrag) if neu_pruefen else []
        self._blockierung_pruefen(eintrag, konflikte, force)

        await self.audit.log(
            tenant_id=tenant_id,
            user_id=user_id,
            aktion="planung_eintrag_aendern",
            entitaet_typ="plan_eintrag",
            entitaet_id=eintrag.id,
            neuer_wert=audit_wert(force=force, **aenderungen),
            ip_adresse=ip_adresse,
            user_agent=user_agent,
        )
        return eintrag, konflikte

    async def status_aendern(
        self,
        *,
        tenant_id: UUID,
        eintrag: PlanEintrag,
        data: TerminStatusIn,
        force: bool,
        user_id: UUID,
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None,
        aktion: str = "planung_eintrag_status",
    ) -> Tuple[PlanEintrag, List[Konflikt]]:
        ziel = data.status.value
        if not uebergang_erlaubt(eintrag.status, ziel):
            raise Ungueltig(
                f"Statuswechsel von „{eintrag.status}“ nach „{ziel}“ ist nicht erlaubt"
            )
        if ziel == "entfallen" and not (data.grund or "").strip():
            raise Ungueltig("grund ist beim Entfallen erforderlich")

        konflikte = await self._pruefen(tenant_id, eintrag) if ziel in VEROEFFENTLICHEND else []
        self._blockierung_pruefen(eintrag, konflikte, force)

        alt = eintrag.status
        eintrag.status = ziel
        await self.session.flush()
        await self.audit.log(
            tenant_id=tenant_id,
            user_id=user_id,
            aktion=aktion,
            entitaet_typ="plan_eintrag",
            entitaet_id=eintrag.id,
            alt_wert={"status": alt},
            neuer_wert=audit_wert(status=ziel, grund=data.grund, force=force),
            ip_adresse=ip_adresse,
            user_agent=user_agent,
        )
        return eintrag, konflikte

    async def ersetzen(
        self,
        *,
        tenant_id: UUID,
        eintrag: PlanEintrag,
        ressource_id: UUID,
        ersatz_ressource_id: UUID,
        force: bool,
        user_id: UUID,
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> Tuple[PlanEintrag, List[Konflikt]]:
        if ressource_id == ersatz_ressource_id:
            raise Ungueltig("Ersatz ist die zu ersetzende Ressource selbst")
        zuordnung = {r.id for r in eintrag.ressourcen}
        if ressource_id not in zuordnung:
            raise Ungueltig("ressource_id ist diesem Termin nicht zugeordnet")
        if ersatz_ressource_id in zuordnung:
            raise Ungueltig("Ersatz-Ressource ist dem Termin bereits zugeordnet")
        ersatz = await self.ressourcen.get(
            tenant_id=tenant_id, ressource_id=ersatz_ressource_id
        )
        if ersatz is None:
            raise Ungueltig("ersatz_ressource_id verweist auf kein Objekt dieses Mandanten")

        eintrag.ressourcen = [
            ersatz if r.id == ressource_id else r for r in eintrag.ressourcen
        ]
        await self.session.flush()
        konflikte = await self._pruefen(tenant_id, eintrag)
        self._blockierung_pruefen(eintrag, konflikte, force)

        await self.audit.log(
            tenant_id=tenant_id,
            user_id=user_id,
            aktion="planung_eintrag_ersetzen",
            entitaet_typ="plan_eintrag",
            entitaet_id=eintrag.id,
            neuer_wert=audit_wert(
                ressource_id=ressource_id,
                ersatz_ressource_id=ersatz_ressource_id,
                force=force,
            ),
            ip_adresse=ip_adresse,
            user_agent=user_agent,
        )
        return eintrag, konflikte

    async def konflikte(self, *, tenant_id: UUID, eintrag: PlanEintrag) -> List[Konflikt]:
        return await self._pruefen(tenant_id, eintrag)

    # ===== Prüfungen =====

    async def _pruefen(self, tenant_id: UUID, eintrag: PlanEintrag) -> List[Konflikt]:
        return await self.konflikt.pruefen(
            tenant_id=tenant_id,
            start=eintrag.start,
            ende=eintrag.ende,
            ressourcen=list(eintrag.ressourcen),
            ausschluss_id=eintrag.id,
        )

    def _blockierung_pruefen(
        self, eintrag: PlanEintrag, konflikte: Sequence[Konflikt], force: bool
    ) -> None:
        """A draft is always saved; anything else needs force when blocked."""
        if eintrag.status == "entwurf" or force or not blockiert(konflikte):
            return
        raise KonfliktBlockiert(konflikt_meldung(konflikte), konflikte)

    def _zeitraum_pruefen(self, start: datetime, ende: datetime) -> None:
        if ende <= start:
            raise Ungueltig("ende muss nach start liegen")

    async def _referenzen(
        self, tenant_id: UUID, auftrag_id: Optional[UUID], kolonne_id: Optional[UUID]
    ):
        auftrag = kolonne = None
        if auftrag_id is not None:
            auftrag = await self.stammdaten.get_auftrag(tenant_id=tenant_id, auftrag_id=auftrag_id)
            if auftrag is None:
                raise Ungueltig("auftrag_id verweist auf kein Objekt dieses Mandanten")
        if kolonne_id is not None:
            kolonne = await self.stammdaten.get_kolonne(tenant_id=tenant_id, kolonne_id=kolonne_id)
            if kolonne is None:
                raise Ungueltig("kolonne_id verweist auf kein Objekt dieses Mandanten")
        return auftrag, kolonne

    async def _ressourcen_laden(
        self, tenant_id: UUID, ids: Sequence[UUID]
    ) -> List[Ressource]:
        eindeutig = list(dict.fromkeys(ids))
        nach_id = await self.ressourcen.list_by_ids(tenant_id=tenant_id, ids=eindeutig)
        fehlend = [str(rid) for rid in eindeutig if rid not in nach_id]
        if fehlend:
            raise Ungueltig("ressourcen_ids verweist auf kein Objekt dieses Mandanten")
        return [nach_id[rid] for rid in eindeutig]

    def _wert(self, eintrag: PlanEintrag) -> dict:
        return audit_wert(
            titel=eintrag.titel,
            start=eintrag.start,
            ende=eintrag.ende,
            status=eintrag.status,
            auftrag_id=eintrag.auftrag_id,
            kolonne_id=eintrag.kolonne_id,
            include_saturdays=eintrag.include_saturdays,
            include_sundays=eintrag.include_sundays,
            include_holidays=eintrag.include_holidays,
            ressourcen=[r.id for r in eintrag.ressourcen],
        )
