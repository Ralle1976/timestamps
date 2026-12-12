"""
TimeStamps Backend - Planung: Serientermine mit DB-Anbindung (MS 9)

A series is a template (RRULE + first start + holiday rule); its
occurrences are materialised as regular entries. Regenerating is
idempotent over (serie_id, serie_start) and only replaces drafts.
"""
from datetime import date, datetime, timedelta
from typing import List, Optional, Sequence, Tuple
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.planung_serie import PlanSerie
from app.repositories.audit_repo import AuditRepo
from app.repositories.planung_eintrag_repo import PlanEintragRepo
from app.repositories.planung_ressource_repo import PlanungRessourceRepo
from app.repositories.planung_serie_repo import PlanungSerieRepo
from app.repositories.planung_stammdaten_repo import PlanungStammdatenRepo
from app.schemas.planung_serie import SerieIn, SeriePatch
from app.services.planung_arbeitstage import arbzg_hinweise
from app.services.planung_fehler import NichtGefunden, RegelVerletzt, Ungueltig
from app.services.planung_konflikt import lokales_datum
from app.services.planung_serie import (
    STANDARD_ARBEITSTAGE,
    Serientermin,
    parse_regel,
    termine_der_serie,
)
from app.services.planung_stammdaten_common import audit_wert, pruefe_kolonne

FEIERTAGS_VORSCHAU = timedelta(days=31)


class PlanungSerieService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.serien = PlanungSerieRepo(session)
        self.eintraege = PlanEintragRepo(session)
        self.ressourcen = PlanungRessourceRepo(session)
        self.stammdaten = PlanungStammdatenRepo(session)
        self.audit = AuditRepo(session)

    async def liste(self, *, tenant_id: UUID, ist_aktiv: Optional[bool] = None) -> List[PlanSerie]:
        return await self.serien.list(tenant_id=tenant_id, ist_aktiv=ist_aktiv)

    async def serie(self, *, tenant_id: UUID, serie_id: UUID) -> PlanSerie:
        serie = await self.serien.get(tenant_id=tenant_id, serie_id=serie_id)
        if serie is None:
            raise NichtGefunden("Serie nicht gefunden")
        return serie

    async def anlegen(
        self,
        *,
        tenant_id: UUID,
        data: SerieIn,
        user_id: UUID,
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> PlanSerie:
        parse_regel(data.rrule)
        await self._referenzen(tenant_id, data.auftrag_id, data.kolonne_id)
        ids = await self._ressourcen_ids(tenant_id, data.ressourcen_ids)
        serie = PlanSerie(
            tenant_id=tenant_id,
            titel=data.titel,
            rrule=data.rrule.strip().upper(),
            start=data.start,
            dauer_minuten=data.dauer_minuten,
            feiertags_regel=data.feiertags_regel.value,
            auftrag_id=data.auftrag_id,
            kolonne_id=data.kolonne_id,
            beschreibung=data.beschreibung,
            ressourcen_ids=ids,
            include_saturdays=data.include_saturdays,
            include_sundays=data.include_sundays,
            include_holidays=data.include_holidays,
            ist_aktiv=True,
        )
        self.serien.add(serie)
        await self.session.flush()
        await self.audit.log(
            tenant_id=tenant_id,
            user_id=user_id,
            aktion="planung_serie_anlegen",
            entitaet_typ="plan_serie",
            entitaet_id=serie.id,
            neuer_wert=audit_wert(
                titel=serie.titel, rrule=serie.rrule, start=serie.start
            ),
            ip_adresse=ip_adresse,
            user_agent=user_agent,
        )
        return serie

    async def aendern(
        self,
        *,
        tenant_id: UUID,
        serie: PlanSerie,
        data: SeriePatch,
        user_id: UUID,
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> PlanSerie:
        aenderungen = data.model_dump(exclude_unset=True)
        if aenderungen.get("rrule") is not None:
            parse_regel(aenderungen["rrule"])
            serie.rrule = aenderungen["rrule"].strip().upper()
        await self._referenzen(
            tenant_id,
            aenderungen["auftrag_id"] if "auftrag_id" in aenderungen else serie.auftrag_id,
            aenderungen["kolonne_id"] if "kolonne_id" in aenderungen else serie.kolonne_id,
        )
        if "ressourcen_ids" in aenderungen:
            serie.ressourcen_ids = await self._ressourcen_ids(
                tenant_id, data.ressourcen_ids or []
            )
        if aenderungen.get("feiertags_regel") is not None:
            serie.feiertags_regel = aenderungen["feiertags_regel"].value
        for feld in ("titel", "start", "dauer_minuten", "auftrag_id", "kolonne_id",
                     "beschreibung", "ist_aktiv", "include_saturdays",
                     "include_sundays", "include_holidays"):
            if feld in aenderungen:
                setattr(serie, feld, aenderungen[feld])
        await self.session.flush()
        await self.audit.log(
            tenant_id=tenant_id,
            user_id=user_id,
            aktion="planung_serie_aendern",
            entitaet_typ="plan_serie",
            entitaet_id=serie.id,
            neuer_wert=audit_wert(**aenderungen),
            ip_adresse=ip_adresse,
            user_agent=user_agent,
        )
        return serie

    async def vorschau(
        self, *, tenant_id: UUID, serie: PlanSerie, bis: date, ab: Optional[date] = None
    ) -> Tuple[List[Serientermin], set]:
        """Occurrences plus the slots that already have an entry."""
        ab = self._start_ab(serie, ab)
        termine = await self._termine(tenant_id, serie, ab=ab, bis=bis)
        vorhanden = await self.eintraege.list_serie_slots(
            tenant_id=tenant_id, serie_id=serie.id
        )
        return termine, set(vorhanden)

    async def generieren(
        self,
        *,
        tenant_id: UUID,
        serie: PlanSerie,
        bis: date,
        ab: Optional[date],
        entwuerfe_ersetzen: bool,
        user_id: UUID,
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> dict:
        if not serie.ist_aktiv:
            raise RegelVerletzt("Serie ist inaktiv – erst aktivieren, dann erzeugen")
        ab = self._start_ab(serie, ab)
        termine = await self._termine(tenant_id, serie, ab=ab, bis=bis)
        vorhanden = await self.eintraege.list_serie_slots(
            tenant_id=tenant_id, serie_id=serie.id
        )
        ressource_map = await self.ressourcen.list_by_ids(
            tenant_id=tenant_id, ids=self._ids_der_serie(serie)
        )

        erstellt = ersetzt = uebersprungen = 0
        for termin in termine:
            if not termin.wird_angelegt:
                continue
            eintrag = vorhanden.get(termin.serie_start)
            if eintrag is None:
                await self.eintraege.add(
                    tenant_id=tenant_id,
                    titel=serie.titel,
                    start=termin.start,
                    ende=termin.ende,
                    ressourcen=[ressource_map[rid] for rid in serie.ressourcen_ids or []
                                if rid in ressource_map],
                    status="entwurf",
                    auftrag_id=serie.auftrag_id,
                    kolonne_id=serie.kolonne_id,
                    notiz=serie.beschreibung,
                    serie_id=serie.id,
                    serie_start=termin.serie_start,
                )
                erstellt += 1
            elif eintrag.status == "entwurf" and entwuerfe_ersetzen:
                eintrag.titel = serie.titel
                eintrag.start = termin.start
                eintrag.ende = termin.ende
                eintrag.auftrag_id = serie.auftrag_id
                eintrag.kolonne_id = serie.kolonne_id
                eintrag.notiz = serie.beschreibung
                eintrag.ressourcen = [
                    ressource_map[rid] for rid in serie.ressourcen_ids or []
                    if rid in ressource_map
                ]
                ersetzt += 1
            else:
                uebersprungen += 1

        serie.generiert_bis = self._generiert_bis(serie, bis)
        hinweise = arbzg_hinweise(
            include_sundays=serie.include_sundays,
            include_holidays=serie.include_holidays,
            verschoben=any(termin.verschoben for termin in termine),
        )
        await self.session.flush()
        await self.audit.log(
            tenant_id=tenant_id,
            user_id=user_id,
            aktion="planung_serie_generieren",
            entitaet_typ="plan_serie",
            entitaet_id=serie.id,
            neuer_wert={
                "erstellt": erstellt,
                "ersetzt": ersetzt,
                "uebersprungen": uebersprungen,
                "bis": bis.isoformat(),
            },
            ip_adresse=ip_adresse,
            user_agent=user_agent,
        )
        return {
            "erstellt": erstellt,
            "ersetzt": ersetzt,
            "uebersprungen": uebersprungen,
            "hinweise": hinweise,
        }

    async def _termine(
        self, tenant_id: UUID, serie: PlanSerie, *, ab: date, bis: date
    ) -> List[Serientermin]:
        kalender = await self.stammdaten.get_kalender(tenant_id=tenant_id)
        arbeitstage = (
            tuple(kalender.arbeitstage_liste) if kalender is not None else STANDARD_ARBEITSTAGE
        )
        feiertage = await self.stammdaten.feiertage(
            tenant_id=tenant_id, von=ab, bis=bis + FEIERTAGS_VORSCHAU
        )
        return termine_der_serie(
            serie.rrule,
            serie.start,
            serie.dauer_minuten,
            bis=bis,
            feiertags_regel=serie.feiertags_regel,
            feiertage=feiertage,
            arbeitstage=arbeitstage,
            ab=ab,
            include_saturdays=serie.include_saturdays,
            include_sundays=serie.include_sundays,
            include_holidays=serie.include_holidays,
        )

    def _start_ab(self, serie: PlanSerie, ab: Optional[date]) -> date:
        """Never materialise the past silently: start at today at the latest."""
        heute = date.today()
        serien_start = lokales_datum(serie.start)
        return max(ab, serien_start) if ab is not None else max(heute, serien_start)

    def _generiert_bis(self, serie: PlanSerie, bis: date) -> datetime:
        from app.utils.zeitfenster import lokale_mitternacht

        neu = lokale_mitternacht(bis + timedelta(days=1))
        if serie.generiert_bis is not None and serie.generiert_bis > neu:
            return serie.generiert_bis
        return neu

    async def _referenzen(
        self, tenant_id: UUID, auftrag_id: Optional[UUID], kolonne_id: Optional[UUID]
    ) -> None:
        if auftrag_id is not None:
            if await self.stammdaten.get_auftrag(tenant_id=tenant_id, auftrag_id=auftrag_id) is None:
                raise Ungueltig("auftrag_id verweist auf kein Objekt dieses Mandanten")
        await pruefe_kolonne(self.stammdaten, tenant_id, kolonne_id)

    async def _ressourcen_ids(
        self, tenant_id: UUID, ids: Sequence[UUID]
    ) -> List[str]:
        eindeutig = list(dict.fromkeys(ids))
        nach_id = await self.ressourcen.list_by_ids(tenant_id=tenant_id, ids=eindeutig)
        if any(rid not in nach_id for rid in eindeutig):
            raise Ungueltig("ressourcen_ids verweist auf kein Objekt dieses Mandanten")
        return [str(rid) for rid in eindeutig]

    def _ids_der_serie(self, serie: PlanSerie) -> List[UUID]:
        """JSONB keeps the ids as strings; the queries need UUID objects."""
        ids: List[UUID] = []
        for wert in serie.ressourcen_ids or []:
            try:
                ids.append(UUID(str(wert)))
            except ValueError as fehler:
                raise Ungueltig("Serie enthält eine ungültige Ressourcen-ID") from fehler
        return ids
