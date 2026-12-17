"""
TimeStamps Backend - Planung: Stammdaten-Service (MS 9)

Qualifikationskatalog, Ressourcen und der Mitarbeiter-Abgleich. Every
reference is checked against the caller's tenant; write paths share one
transaction with their audit entry. Details (Nachweise, Sätze, Sperrzeiten)
live in planung_ressource_details_service.py.
"""
from typing import List, Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.plan_qualifikation import PlanQualifikation as Qualifikation
from app.models.ressource import Ressource
from app.repositories.audit_repo import AuditRepo
from app.repositories.planung_ressource_repo import PlanungRessourceRepo
from app.repositories.planung_stammdaten_repo import PlanungStammdatenRepo
from app.schemas.planung_ressource import (
    QualifikationIn,
    QualifikationPatch,
    RessourceIn,
    RessourcePatch,
)
from app.services.planung_fehler import NichtGefunden, RegelVerletzt, Ungueltig
from app.services.planung_stammdaten_common import (
    arbeitstage_text,
    audit_wert,
    pruefe_kolonne,
    pruefe_qualifikation,
)


class PlanungStammdatenService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repo = PlanungStammdatenRepo(session)
        self.ressourcen = PlanungRessourceRepo(session)
        self.audit = AuditRepo(session)

    # ===== Qualifikationen =====

    async def qualifikationen(self, *, tenant_id: UUID) -> List[Qualifikation]:
        return await self.repo.liste_qualifikationen(tenant_id=tenant_id)

    async def qualifikation_anlegen(
        self,
        *,
        tenant_id: UUID,
        data: QualifikationIn,
        user_id: UUID,
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> Qualifikation:
        code = data.code.strip()
        if await self.repo.qualifikation_mit_code(tenant_id=tenant_id, code=code):
            raise RegelVerletzt(f"Qualifikations-Code „{code}“ ist bereits vergeben")
        qualifikation = Qualifikation(
            tenant_id=tenant_id,
            code=code,
            bezeichnung=data.bezeichnung.strip(),
            beschreibung=data.beschreibung,
            ist_aktiv=data.ist_aktiv,
        )
        self.repo.add_qualifikation(qualifikation)
        await self.session.flush()
        await self.audit.log(
            tenant_id=tenant_id,
            user_id=user_id,
            aktion="planung_qualifikation_anlegen",
            entitaet_typ="qualifikation",
            entitaet_id=qualifikation.id,
            neuer_wert=audit_wert(code=code, bezeichnung=qualifikation.bezeichnung),
            ip_adresse=ip_adresse,
            user_agent=user_agent,
        )
        return qualifikation

    async def qualifikation_aendern(
        self,
        *,
        tenant_id: UUID,
        qualifikation_id: UUID,
        data: QualifikationPatch,
        user_id: UUID,
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> Qualifikation:
        qualifikation = await self.repo.get_qualifikation(
            tenant_id=tenant_id, qualifikation_id=qualifikation_id
        )
        if qualifikation is None:
            raise NichtGefunden("Qualifikation nicht gefunden")
        aenderungen = data.model_dump(exclude_unset=True)
        if aenderungen.get("code") is not None:
            code = aenderungen["code"].strip()
            if await self.repo.qualifikation_mit_code(
                tenant_id=tenant_id, code=code, ausschluss_id=qualifikation_id
            ):
                raise RegelVerletzt(f"Qualifikations-Code „{code}“ ist bereits vergeben")
            qualifikation.code = code
        for feld in ("bezeichnung", "beschreibung", "ist_aktiv"):
            if feld in aenderungen:
                setattr(qualifikation, feld, aenderungen[feld])
        await self.session.flush()
        await self.audit.log(
            tenant_id=tenant_id,
            user_id=user_id,
            aktion="planung_qualifikation_aendern",
            entitaet_typ="qualifikation",
            entitaet_id=qualifikation.id,
            neuer_wert=audit_wert(**aenderungen),
            ip_adresse=ip_adresse,
            user_agent=user_agent,
        )
        return qualifikation

    # ===== Ressourcen =====

    async def ressourcen_liste(
        self,
        *,
        tenant_id: UUID,
        typ: Optional[str] = None,
        ist_aktiv: Optional[bool] = None,
        kolonne_id: Optional[UUID] = None,
    ) -> List[Ressource]:
        return await self.ressourcen.list(
            tenant_id=tenant_id, typ=typ, ist_aktiv=ist_aktiv, kolonne_id=kolonne_id
        )

    async def ressource(self, *, tenant_id: UUID, ressource_id: UUID) -> Ressource:
        ressource = await self.ressourcen.get(tenant_id=tenant_id, ressource_id=ressource_id)
        if ressource is None:
            raise NichtGefunden("Ressource nicht gefunden")
        return ressource

    async def ressource_anlegen(
        self,
        *,
        tenant_id: UUID,
        data: RessourceIn,
        user_id: UUID,
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> Ressource:
        if data.typ == "mitarbeiter":
            mitarbeiter = await self.repo.get_mitarbeiter(
                tenant_id=tenant_id, mitarbeiter_id=data.mitarbeiter_id
            )
            if mitarbeiter is None:
                raise Ungueltig("mitarbeiter_id verweist auf kein Objekt dieses Mandanten")
            if await self.repo.ressource_zu_mitarbeiter(
                tenant_id=tenant_id, mitarbeiter_id=data.mitarbeiter_id
            ):
                raise RegelVerletzt("Für diesen Mitarbeiter existiert bereits eine Ressource")
            name = None
            kolonne_id = None
        else:
            name = (data.name or "").strip()
            if not name:
                raise Ungueltig("name ist bei Maschinen und externen Ressourcen erforderlich")
            kolonne_id = await pruefe_kolonne(self.repo, tenant_id, data.kolonne_id)

        qualifikation_id = None
        qualifikation = None
        if data.benoetigte_qualifikation_id is not None:
            if data.typ != "maschine":
                raise Ungueltig("benoetigte_qualifikation_id ist nur bei Maschinen erlaubt")
            qualifikation_id = await pruefe_qualifikation(
                self.repo, tenant_id, data.benoetigte_qualifikation_id
            )
            qualifikation = await self.repo.get_qualifikation(
                tenant_id=tenant_id, qualifikation_id=qualifikation_id
            )

        ressource = Ressource(
            tenant_id=tenant_id,
            typ=data.typ.value,
            mitarbeiter_id=data.mitarbeiter_id if data.typ == "mitarbeiter" else None,
            name=name,
            kennzeichen=data.kennzeichen if data.typ in ("maschine", "fahrzeug") else None,
            kategorie=data.kategorie if data.typ == "fahrzeug" else None,
            kolonne_id=kolonne_id,
            benoetigte_qualifikation_id=qualifikation_id,
            arbeitstage=arbeitstage_text(data.arbeitstage),
            tages_soll_stunden=data.tages_soll_stunden,
            ist_aktiv=data.ist_aktiv,
        )
        # the response names the employee and the required ticket, so the
        # relationships are filled instead of leaving lazy loads behind. This has
        # to happen before the flush: a collection set on a persisted row makes
        # SQLAlchemy load the stored state, which needs an await it cannot give.
        if data.typ == "mitarbeiter":
            ressource.mitarbeiter = mitarbeiter
        ressource.benoetigte_qualifikation = qualifikation
        ressource.qualifikationen = []
        self.repo.add_ressource(ressource)
        await self.session.flush()
        await self.audit.log(
            tenant_id=tenant_id,
            user_id=user_id,
            aktion="planung_ressource_anlegen",
            entitaet_typ="ressource",
            entitaet_id=ressource.id,
            neuer_wert=audit_wert(typ=ressource.typ, name=name, kennzeichen=ressource.kennzeichen),
            ip_adresse=ip_adresse,
            user_agent=user_agent,
        )
        return ressource

    async def ressource_aendern(
        self,
        *,
        tenant_id: UUID,
        ressource_id: UUID,
        data: RessourcePatch,
        user_id: UUID,
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> Ressource:
        ressource = await self.ressource(tenant_id=tenant_id, ressource_id=ressource_id)
        aenderungen = data.model_dump(exclude_unset=True)

        if "name" in aenderungen and ressource.typ != "mitarbeiter":
            name = (aenderungen["name"] or "").strip()
            if not name:
                raise Ungueltig("name ist bei Maschinen und externen Ressourcen erforderlich")
            ressource.name = name
        if "kennzeichen" in aenderungen and ressource.typ in ("maschine", "fahrzeug"):
            ressource.kennzeichen = aenderungen["kennzeichen"]
        if "kategorie" in aenderungen and ressource.typ == "fahrzeug":
            ressource.kategorie = aenderungen["kategorie"]
        if "kolonne_id" in aenderungen:
            if ressource.typ == "mitarbeiter":
                if aenderungen["kolonne_id"] is not None:
                    raise Ungueltig("Mitarbeiter folgen der Kolonne des Mitarbeiterstamms")
            else:
                ressource.kolonne_id = await pruefe_kolonne(
                    self.repo, tenant_id, aenderungen["kolonne_id"]
                )
        if "benoetigte_qualifikation_id" in aenderungen:
            wert = aenderungen["benoetigte_qualifikation_id"]
            if ressource.typ != "maschine":
                if wert is not None:
                    raise Ungueltig("benoetigte_qualifikation_id ist nur bei Maschinen erlaubt")
            else:
                ressource.benoetigte_qualifikation_id = await pruefe_qualifikation(
                    self.repo, tenant_id, wert
                )
                ressource.benoetigte_qualifikation = (
                    await self.repo.get_qualifikation(tenant_id=tenant_id, qualifikation_id=wert)
                    if wert is not None
                    else None
                )
        if "arbeitstage" in aenderungen:
            ressource.arbeitstage = arbeitstage_text(aenderungen["arbeitstage"])
        if "tages_soll_stunden" in aenderungen:
            ressource.tages_soll_stunden = aenderungen["tages_soll_stunden"]
        if aenderungen.get("ist_aktiv") is not None:
            ressource.ist_aktiv = aenderungen["ist_aktiv"]

        await self.session.flush()
        await self.audit.log(
            tenant_id=tenant_id,
            user_id=user_id,
            aktion="planung_ressource_aendern",
            entitaet_typ="ressource",
            entitaet_id=ressource.id,
            neuer_wert=audit_wert(**aenderungen),
            ip_adresse=ip_adresse,
            user_agent=user_agent,
        )
        return ressource

    async def mitarbeiter_sync(
        self,
        *,
        tenant_id: UUID,
        bestaetigt: bool,
        user_id: UUID,
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> int:
        if not bestaetigt:
            raise Ungueltig("bestaetigt: true ist erforderlich – der Aufruf legt Ressourcen an")
        erstellt = 0
        for mitarbeiter in await self.repo.mitarbeiter_ohne_ressource(tenant_id=tenant_id):
            self.repo.add_ressource(Ressource(
                tenant_id=tenant_id,
                typ="mitarbeiter",
                mitarbeiter_id=mitarbeiter.id,
            ))
            erstellt += 1
        await self.session.flush()
        if erstellt:
            await self.audit.log(
                tenant_id=tenant_id,
                user_id=user_id,
                aktion="planung_ressource_sync",
                entitaet_typ="ressource",
                entitaet_id=user_id,
                neuer_wert={"erstellt": erstellt},
                ip_adresse=ip_adresse,
                user_agent=user_agent,
            )
        return erstellt
