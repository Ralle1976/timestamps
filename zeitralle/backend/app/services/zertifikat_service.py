"""
TimeStamps Backend - Zertifikat Service (MS 13)

Certificates of the employees with their status: gueltig, laeuft_ab (30 days
or less) or abgelaufen. A certificate is never deleted, only deactivated - the
hint rule reads only active ones.
"""
from datetime import date, timedelta
from typing import List, Optional
from uuid import UUID

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.hinweis import ZERTIFIKAT_TYPEN, MitarbeiterZertifikat
from app.repositories.audit_repo import AuditRepo
from app.repositories.zertifikat_repo import ZertifikatRepo
from app.schemas.hinweise import (
    ZertifikatCreateRequest,
    ZertifikatPatchRequest,
    ZertifikatResponse,
)
from app.services.hinweis_regeln import ZERTIFIKAT_STATUS_TAGE, zertifikat_status

logger = structlog.get_logger()

ENTITAET = "mitarbeiter_zertifikat"


class ZertifikatFehler(Exception):
    def __init__(self, status_code: int, message: str):
        super().__init__(message)
        self.status_code = status_code
        self.message = message


def _pruefe_zeitraum(ausgestellt_am: Optional[date], gueltig_bis: Optional[date]) -> None:
    if ausgestellt_am and gueltig_bis and gueltig_bis < ausgestellt_am:
        raise ZertifikatFehler(422, "Das Ablaufdatum liegt vor dem Ausstellungsdatum.")


def _view(
    zertifikat: MitarbeiterZertifikat,
    *,
    vorname: Optional[str],
    nachname: Optional[str],
    heute: date,
) -> ZertifikatResponse:
    status, tage = zertifikat_status(
        zertifikat.gueltig_bis, heute=heute, warnung_tage=ZERTIFIKAT_STATUS_TAGE
    )
    return ZertifikatResponse(
        id=zertifikat.id,
        mitarbeiter_id=zertifikat.mitarbeiter_id,
        mitarbeiter_vorname=vorname,
        mitarbeiter_nachname=nachname,
        typ=zertifikat.typ,
        bezeichnung=zertifikat.bezeichnung,
        ausgestellt_am=zertifikat.ausgestellt_am,
        gueltig_bis=zertifikat.gueltig_bis,
        notiz=zertifikat.notiz,
        is_active=zertifikat.is_active,
        status=status,
        tage_bis_ablauf=tage,
    )


class ZertifikatService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repo = ZertifikatRepo(session)
        self.audit = AuditRepo(session)

    async def liste(
        self,
        *,
        tenant_id: UUID,
        heute: date,
        mitarbeiter_id: Optional[UUID] = None,
        ablaufend_in_tage: Optional[int] = None,
    ) -> List[ZertifikatResponse]:
        bis = None
        if ablaufend_in_tage is not None:
            bis = heute + timedelta(days=ablaufend_in_tage)
        zeilen = await self.repo.liste(
            tenant_id=tenant_id, mitarbeiter_id=mitarbeiter_id, bis=bis
        )
        return [
            _view(
                zertifikat,
                vorname=mitarbeiter.vorname,
                nachname=mitarbeiter.nachname or mitarbeiter.name,
                heute=heute,
            )
            for zertifikat, mitarbeiter in zeilen
        ]

    async def anlegen(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        data: ZertifikatCreateRequest,
        heute: date,
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> ZertifikatResponse:
        if data.typ not in ZERTIFIKAT_TYPEN:
            raise ZertifikatFehler(422, f"Unbekannter Zertifikatstyp: {data.typ}.")
        mitarbeiter = await self.repo.mitarbeiter(
            tenant_id=tenant_id, mitarbeiter_id=data.mitarbeiter_id
        )
        if mitarbeiter is None:
            raise ZertifikatFehler(404, "Der Mitarbeiter wurde nicht gefunden.")
        _pruefe_zeitraum(data.ausgestellt_am, data.gueltig_bis)
        zertifikat = self.repo.neu(
            tenant_id=tenant_id,
            mitarbeiter_id=data.mitarbeiter_id,
            typ=data.typ,
            bezeichnung=data.bezeichnung,
            ausgestellt_am=data.ausgestellt_am,
            gueltig_bis=data.gueltig_bis,
            notiz=data.notiz,
        )
        await self.session.flush()
        await self.audit.log(
            tenant_id=tenant_id,
            user_id=user_id,
            aktion="zertifikat_anlegen",
            entitaet_typ=ENTITAET,
            entitaet_id=zertifikat.id,
            neuer_wert=self._audit_bild(zertifikat),
            ip_adresse=ip_adresse,
            user_agent=user_agent,
        )
        return _view(
            zertifikat,
            vorname=mitarbeiter.vorname,
            nachname=mitarbeiter.nachname or mitarbeiter.name,
            heute=heute,
        )

    async def aendern(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        zertifikat_id: UUID,
        data: ZertifikatPatchRequest,
        heute: date,
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> ZertifikatResponse:
        zertifikat = await self.repo.get(tenant_id=tenant_id, zertifikat_id=zertifikat_id)
        if zertifikat is None:
            raise ZertifikatFehler(404, "Das Zertifikat wurde nicht gefunden.")
        felder = data.model_dump(exclude_unset=True)
        neu_typ = felder.get("typ", zertifikat.typ)
        if neu_typ not in ZERTIFIKAT_TYPEN:
            raise ZertifikatFehler(422, f"Unbekannter Zertifikatstyp: {neu_typ}.")
        neu_mitarbeiter = felder.get("mitarbeiter_id", zertifikat.mitarbeiter_id)
        mitarbeiter = await self.repo.mitarbeiter(
            tenant_id=tenant_id, mitarbeiter_id=neu_mitarbeiter
        )
        if mitarbeiter is None:
            raise ZertifikatFehler(404, "Der Mitarbeiter wurde nicht gefunden.")
        _pruefe_zeitraum(
            felder.get("ausgestellt_am", zertifikat.ausgestellt_am),
            felder.get("gueltig_bis", zertifikat.gueltig_bis),
        )
        alt = self._audit_bild(zertifikat)
        for feld, wert in felder.items():
            setattr(zertifikat, feld, wert)
        await self.session.flush()
        await self.audit.log(
            tenant_id=tenant_id,
            user_id=user_id,
            aktion="zertifikat_aendern",
            entitaet_typ=ENTITAET,
            entitaet_id=zertifikat.id,
            alt_wert=alt,
            neuer_wert=self._audit_bild(zertifikat),
            ip_adresse=ip_adresse,
            user_agent=user_agent,
        )
        return _view(
            zertifikat,
            vorname=mitarbeiter.vorname,
            nachname=mitarbeiter.nachname or mitarbeiter.name,
            heute=heute,
        )

    async def deaktivieren(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        zertifikat_id: UUID,
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> None:
        """Deactivates instead of deleting - the history stays readable."""
        zertifikat = await self.repo.get(tenant_id=tenant_id, zertifikat_id=zertifikat_id)
        if zertifikat is None:
            raise ZertifikatFehler(404, "Das Zertifikat wurde nicht gefunden.")
        zertifikat.is_active = False
        await self.session.flush()
        await self.audit.log(
            tenant_id=tenant_id,
            user_id=user_id,
            aktion="zertifikat_deaktivieren",
            entitaet_typ=ENTITAET,
            entitaet_id=zertifikat.id,
            alt_wert=self._audit_bild(zertifikat),
            neuer_wert={"is_active": False},
            ip_adresse=ip_adresse,
            user_agent=user_agent,
        )

    def _audit_bild(self, zertifikat: MitarbeiterZertifikat) -> dict:
        return {
            "mitarbeiter_id": str(zertifikat.mitarbeiter_id),
            "typ": zertifikat.typ,
            "bezeichnung": zertifikat.bezeichnung,
            "ausgestellt_am": zertifikat.ausgestellt_am.isoformat()
            if zertifikat.ausgestellt_am
            else None,
            "gueltig_bis": zertifikat.gueltig_bis.isoformat()
            if zertifikat.gueltig_bis
            else None,
            "is_active": zertifikat.is_active,
        }
