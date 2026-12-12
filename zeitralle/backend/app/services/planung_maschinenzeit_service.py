"""
TimeStamps Backend - Planung: Maschinenzeiten (MS 9)

Actual machine hours on orders, corrections only as a storno, and the
per-order costing (Nachkalkulation) that prices each entry with the rate
valid at its start. Entries without a rate are counted, not priced.
"""
from datetime import datetime, timezone
from decimal import Decimal
from typing import Dict, List, Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.maschinen_zeit import MaschinenZeiteintrag
from app.repositories.audit_repo import AuditRepo
from app.repositories.planung_eintrag_repo import PlanEintragRepo
from app.repositories.planung_maschinenzeit_repo import PlanungMaschinenzeitRepo
from app.repositories.planung_ressource_repo import PlanungRessourceRepo
from app.repositories.planung_stammdaten_repo import PlanungStammdatenRepo
from app.schemas.planung_maschinenzeit import MaschinenzeitIn
from app.services.planung_fehler import NichtGefunden, RegelVerletzt, Ungueltig
from app.services.planung_konflikt import lokales_datum
from app.services.planung_saetze import satz_zum_zeitpunkt
from app.services.planung_stammdaten_common import audit_wert


class PlanungMaschinenzeitService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repo = PlanungMaschinenzeitRepo(session)
        self.eintraege = PlanEintragRepo(session)
        self.ressourcen = PlanungRessourceRepo(session)
        self.stammdaten = PlanungStammdatenRepo(session)
        self.audit = AuditRepo(session)

    async def liste(
        self,
        *,
        tenant_id: UUID,
        von,
        bis,
        ressource_id: Optional[UUID] = None,
    ) -> List[MaschinenZeiteintrag]:
        return await self.repo.list(
            tenant_id=tenant_id, von=von, bis=bis, ressource_id=ressource_id
        )

    async def anlegen(
        self,
        *,
        tenant_id: UUID,
        data: MaschinenzeitIn,
        user_id: UUID,
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> MaschinenZeiteintrag:
        ressource = await self.ressourcen.get(tenant_id=tenant_id, ressource_id=data.ressource_id)
        if ressource is None:
            raise Ungueltig("ressource_id verweist auf kein Objekt dieses Mandanten")
        if ressource.typ != "maschine":
            raise Ungueltig("Maschinenzeiten lassen sich nur auf Maschinen buchen")
        if await self.stammdaten.get_auftrag(tenant_id=tenant_id, auftrag_id=data.auftrag_id) is None:
            raise Ungueltig("auftrag_id verweist auf kein Objekt dieses Mandanten")
        if data.plan_eintrag_id is not None:
            if await self.eintraege.get(tenant_id=tenant_id, eintrag_id=data.plan_eintrag_id) is None:
                raise Ungueltig("plan_eintrag_id verweist auf kein Objekt dieses Mandanten")
        if data.mitarbeiter_id is not None:
            if await self.stammdaten.get_mitarbeiter(
                tenant_id=tenant_id, mitarbeiter_id=data.mitarbeiter_id
            ) is None:
                raise Ungueltig("mitarbeiter_id verweist auf kein Objekt dieses Mandanten")
        if data.ende is None and await self.repo.laufende(
            tenant_id=tenant_id, ressource_id=data.ressource_id
        ):
            raise RegelVerletzt("Für diese Maschine läuft bereits eine Buchung")

        eintrag = MaschinenZeiteintrag(
            tenant_id=tenant_id,
            ressource_id=data.ressource_id,
            auftrag_id=data.auftrag_id,
            plan_eintrag_id=data.plan_eintrag_id,
            mitarbeiter_id=data.mitarbeiter_id,
            start=data.start,
            ende=data.ende,
            pause_minuten=data.pause_minuten,
            notiz=data.notiz,
        )
        self.repo.add(eintrag)
        await self.session.flush()
        await self.audit.log(
            tenant_id=tenant_id,
            user_id=user_id,
            aktion="planung_maschinenzeit_anlegen",
            entitaet_typ="maschinen_zeit",
            entitaet_id=eintrag.id,
            neuer_wert=audit_wert(
                ressource_id=data.ressource_id,
                auftrag_id=data.auftrag_id,
                start=data.start,
                ende=data.ende,
                pause_minuten=data.pause_minuten,
            ),
            ip_adresse=ip_adresse,
            user_agent=user_agent,
        )
        return eintrag

    async def stornieren(
        self,
        *,
        tenant_id: UUID,
        eintrag: MaschinenZeiteintrag,
        grund: str,
        user_id: UUID,
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> MaschinenZeiteintrag:
        if eintrag.storniert:
            raise RegelVerletzt("Buchung ist bereits storniert")
        eintrag.storniert = True
        eintrag.storno_grund = grund
        eintrag.storno_am = datetime.now(timezone.utc)
        await self.session.flush()
        await self.audit.log(
            tenant_id=tenant_id,
            user_id=user_id,
            aktion="planung_maschinenzeit_stornieren",
            entitaet_typ="maschinen_zeit",
            entitaet_id=eintrag.id,
            neuer_wert=audit_wert(grund=grund),
            ip_adresse=ip_adresse,
            user_agent=user_agent,
        )
        return eintrag

    async def nachkalkulation(self, *, tenant_id: UUID, auftrag_id: UUID) -> dict:
        if await self.stammdaten.get_auftrag(tenant_id=tenant_id, auftrag_id=auftrag_id) is None:
            raise NichtGefunden("Auftrag nicht gefunden")
        eintraege = await self.repo.list_fuer_auftrag(tenant_id=tenant_id, auftrag_id=auftrag_id)
        ressourcen = await self.ressourcen.list_by_ids(
            tenant_id=tenant_id, ids=list({e.ressource_id for e in eintraege})
        )
        saetze_cache: Dict[UUID, List] = {}
        posten: Dict[UUID, dict] = {}
        ohne_satz = 0
        gesamt = Decimal("0.00")

        for eintrag in eintraege:
            if eintrag.ressource_id not in saetze_cache:
                saetze_cache[eintrag.ressource_id] = await self.stammdaten.liste_saetze(
                    tenant_id=tenant_id, ressource_id=eintrag.ressource_id
                )
            satz = satz_zum_zeitpunkt(
                saetze_cache[eintrag.ressource_id], lokales_datum(eintrag.start)
            )
            stunden = eintrag.dauer_stunden
            ressource = ressourcen.get(eintrag.ressource_id)
            zeile = posten.setdefault(eintrag.ressource_id, {
                "ressource_id": eintrag.ressource_id,
                "name": ressource.anzeigename if ressource is not None else "",
                "stunden": Decimal("0.00"),
                "satz_eur": satz,
                "betrag_eur": None,
            })
            zeile["stunden"] += stunden
            if satz is None:
                ohne_satz += 1
                continue
            if zeile["satz_eur"] is None:
                zeile["satz_eur"] = satz
            betrag = (stunden * satz).quantize(Decimal("0.01"))
            zeile["betrag_eur"] = (zeile["betrag_eur"] or Decimal("0.00")) + betrag
            gesamt += betrag

        return {
            "auftrag_id": auftrag_id,
            "gesamt_stunden": sum((p["stunden"] for p in posten.values()), Decimal("0.00")),
            "gesamt_betrag_eur": gesamt,
            "ohne_satz": ohne_satz,
            "posten": sorted(posten.values(), key=lambda p: p["name"]),
        }
