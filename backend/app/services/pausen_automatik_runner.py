"""
TimeStamps Backend - Pausenautomatik Runner (MS 13)

The per-employee part of a run: load the stamps of the period, pair shifts and
breaks, plan the missing break (pausen_automatik) and write it as marked manual
pause_start/pause_ende pairs with an audit entry each. A dry run computes the
same result without writing.

Idempotent: the missing break is computed from the stamps that already exist,
so a second run finds nothing to add.
"""
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional, Sequence
from uuid import UUID

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.mitarbeiter import Mitarbeiter
from app.repositories.audit_repo import AuditRepo
from app.repositories.zeiteintrag_repo import ZeiteintragRepo
from app.services import pausen_automatik as planung
from app.services.pausen_automatik import Pause
from app.utils.rundung import RundungsTyp, rundung_service
from app.utils.schichtpaarung import LOKALE_ZEITZONE, lokales_datum, paare_pausen, paare_schichten
from app.utils.zeitfenster import lokale_mitternacht

logger = structlog.get_logger()

NOTIZ = "Automatisch ergänzte Pause (ArbZG §4)"
GERAET = "pausen-automatik"
SEITENGROESSE = 2000


@dataclass
class PausenAutomatikErgebnis:
    gepruefte_tage: int = 0
    ergaenzt: List[Dict[str, Any]] = field(default_factory=list)
    uebersprungen: List[Dict[str, Any]] = field(default_factory=list)


def auf_minute(wert: datetime, rundung: RundungsTyp) -> datetime:
    """Whole minutes first (the plan works in minutes), then tenant rounding."""
    ohne_sekunden = wert.replace(second=0, microsecond=0)
    return rundung_service.runde_zeit(
        timestamp=ohne_sekunden, rundung=rundung, richtung="mathematisch"
    )


class PausenAutomatikRunner:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.zeit_repo = ZeiteintragRepo(session)
        self.audit = AuditRepo(session)

    async def mitarbeiter(
        self, tenant_id: UUID, user_ids: Optional[Sequence[UUID]]
    ) -> List[Mitarbeiter]:
        stmt = select(Mitarbeiter).where(
            Mitarbeiter.tenant_id == tenant_id,
            Mitarbeiter.is_active.is_(True),
            Mitarbeiter.erfasst_eigene_zeit.is_(True),
        )
        if user_ids is not None:
            stmt = stmt.where(Mitarbeiter.id.in_(list(user_ids)))
        return list((await self.session.execute(stmt)).scalars().all())

    async def stempel(self, tenant_id: UUID, user_id: UUID, von: date, bis: date) -> List[Any]:
        eintraege: List[Any] = []
        offset = 0
        while True:
            batch = await self.zeit_repo.list_for_user(
                tenant_id=tenant_id,
                user_id=user_id,
                von_datum=lokale_mitternacht(von - timedelta(days=1)),
                bis_datum=lokale_mitternacht(bis + timedelta(days=2)),
                limit=SEITENGROESSE,
                offset=offset,
            )
            eintraege.extend(batch)
            if len(batch) < SEITENGROESSE:
                return eintraege
            offset += SEITENGROESSE

    async def fuer_mitarbeiter(
        self,
        *,
        tenant_id: UUID,
        person: Mitarbeiter,
        von: date,
        bis: date,
        soll_sek: int,
        platzierung: str,
        feste_uhrzeit,
        rundung: RundungsTyp,
        ergebnis: PausenAutomatikErgebnis,
        ausloeser_user_id: Optional[UUID],
        trockenlauf: bool,
    ) -> None:
        eintraege = await self.stempel(tenant_id, person.id, von, bis)
        schichten, _ = paare_schichten(eintraege)
        pausen = paare_pausen(eintraege)
        tage: set = set()
        for start, ende in schichten:
            if ende is None:
                continue
            tag = lokales_datum(start)
            if not (von <= tag <= bis):
                continue
            tage.add(tag)
            vorhandene = [
                Pause(start=s, ende=e)
                for s, e in pausen
                if e is not None and s < ende and e > start
            ]
            plan = planung.plane_pausen(
                schicht_start=start,
                schicht_ende=ende,
                vorhandene_pausen=vorhandene,
                soll_pause_sek=soll_sek,
                platzierung=platzierung,
                feste_uhrzeit=feste_uhrzeit_am(tag, feste_uhrzeit),
            )
            if not plan.pausen:
                if plan.uebersprungen_grund:
                    ergebnis.uebersprungen.append({
                        "user_id": person.id,
                        "user_name": person.full_name,
                        "tag": tag,
                        "grund": plan.uebersprungen_grund,
                    })
                continue
            for pause in plan.pausen:
                beginn = auf_minute(pause.start, rundung)
                fertig = auf_minute(pause.ende, rundung)
                if fertig <= beginn:
                    ergebnis.uebersprungen.append({
                        "user_id": person.id,
                        "user_name": person.full_name,
                        "tag": tag,
                        "grund": "Die gerundete Pause wäre leer.",
                    })
                    continue
                ergebnis.ergaenzt.append({
                    "user_id": person.id,
                    "user_name": person.full_name,
                    "tag": tag,
                    "pause_start": beginn,
                    "pause_ende": fertig,
                    "dauer_minuten": int((fertig - beginn).total_seconds() // 60),
                    "nach_sechs_stunden": plan.nach_sechs_stunden,
                })
                if not trockenlauf:
                    await self.schreibe(
                        tenant_id=tenant_id,
                        person=person,
                        beginn=beginn,
                        ende=fertig,
                        ausloeser_user_id=ausloeser_user_id,
                    )
        ergebnis.gepruefte_tage += len(tage)

    async def schreibe(
        self,
        *,
        tenant_id: UUID,
        person: Mitarbeiter,
        beginn: datetime,
        ende: datetime,
        ausloeser_user_id: Optional[UUID],
    ) -> None:
        for typ, zeit in (("pause_start", beginn), ("pause_ende", ende)):
            eintrag = await self.zeit_repo.create(
                tenant_id=tenant_id,
                user_id=person.id,
                typ=typ,
                timestamp=zeit,
                timestamp_gerundet=zeit,
                notiz=NOTIZ,
                herkunft="manuell",
                is_manual=True,
                device_info=GERAET,
                erstellt_von_user_id=ausloeser_user_id,
            )
            await self.audit.log(
                tenant_id=tenant_id,
                user_id=ausloeser_user_id,
                aktion="pause_automatik_ergaenzt",
                entitaet_typ="zeiteintrag",
                entitaet_id=eintrag.id,
                neuer_wert={
                    "typ": typ,
                    "timestamp": zeit.isoformat(),
                    "user_id": str(person.id),
                },
            )
        logger.info(
            "pause_automatik_ergaenzt",
            tenant_id=str(tenant_id),
            user_id=str(person.id),
            beginn=beginn.isoformat(),
        )


def feste_uhrzeit_am(tag: date, uhrzeit) -> Optional[datetime]:
    """The fixed local time on the day of the shift."""
    if uhrzeit is None:
        return None
    return datetime.combine(tag, uhrzeit, tzinfo=LOKALE_ZEITZONE)
