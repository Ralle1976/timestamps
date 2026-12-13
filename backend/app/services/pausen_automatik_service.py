"""
TimeStamps Backend - Pausenautomatik Service (MS 13)

Opt-in documentation of the statutory break: settings on the tenant and the
run over a period. The per-employee work (pairing, planning, writing) lives in
pausen_automatik_runner, the pure rules in pausen_automatik.

Settings live in tenant_settings (pause_automatisch, pause_dauer,
pause_automatik_platzierung, pause_automatik_uhrzeit).
"""
from datetime import date, time, timedelta
from typing import Optional, Sequence
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.tenant import TenantSettings
from app.repositories.audit_repo import AuditRepo
from app.repositories.tenant_settings_repo import TenantSettingsRepo
from app.schemas.pausen_automatik import (
    PLATZIERUNGEN,
    PausenEinstellungen,
    PausenEinstellungenPut,
)
from app.services.pausen_automatik_runner import (
    PausenAutomatikErgebnis,
    PausenAutomatikRunner,
)
from app.services.tenant_rundung import lade_mandanten_rundung

ENTITAET = "tenant_settings"
STANDARD_DAUER_MINUTEN = 30


class PausenUngueltig(ValueError):
    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


def _uhrzeit(text: str) -> time:
    try:
        wert = time.fromisoformat(text)
    except ValueError:
        raise PausenUngueltig("Die Uhrzeit muss im Format HH:MM angegeben werden.")
    return wert.replace(second=0, microsecond=0)


class PausenAutomatikService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repo = TenantSettingsRepo(session)
        self.audit = AuditRepo(session)
        self.runner = PausenAutomatikRunner(session)

    # --- settings ---------------------------------------------------------

    async def einstellungen(self, tenant_id: UUID) -> PausenEinstellungen:
        return self._view(await self.repo.get(tenant_id=tenant_id))

    async def speichere_einstellungen(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        data: PausenEinstellungenPut,
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> PausenEinstellungen:
        if data.platzierung not in PLATZIERUNGEN:
            raise PausenUngueltig("Die Platzierung ist entweder 'mitte' oder 'fest'.")
        uhrzeit = _uhrzeit(data.feste_uhrzeit)
        row = await self.repo.get_or_create(tenant_id=tenant_id)
        alt = self._view(row).model_dump()
        row.pause_automatisch = data.aktiv
        row.pause_dauer = timedelta(minutes=data.dauer_minuten)
        row.pause_automatik_platzierung = data.platzierung
        row.pause_automatik_uhrzeit = uhrzeit
        await self.session.flush()
        await self.audit.log(
            tenant_id=tenant_id,
            user_id=user_id,
            aktion="pausen_automatik_einstellungen",
            entitaet_typ=ENTITAET,
            entitaet_id=row.id,
            alt_wert=alt,
            neuer_wert=self._view(row).model_dump(),
            ip_adresse=ip_adresse,
            user_agent=user_agent,
        )
        return self._view(row)

    def _view(self, row: Optional[TenantSettings]) -> PausenEinstellungen:
        dauer = row.pause_dauer if row is not None else None
        minuten = int(dauer.total_seconds() // 60) if dauer else STANDARD_DAUER_MINUTEN
        uhrzeit = row.pause_automatik_uhrzeit if row is not None else None
        return PausenEinstellungen(
            aktiv=bool(row is not None and row.pause_automatisch),
            dauer_minuten=minuten,
            platzierung=(
                row.pause_automatik_platzierung if row is not None else None
            ) or "mitte",
            feste_uhrzeit=uhrzeit.strftime("%H:%M") if uhrzeit else "12:30",
        )

    # --- run --------------------------------------------------------------

    async def ergaenze_fuer_zeitraum(
        self,
        *,
        tenant_id: UUID,
        user_ids: Optional[Sequence[UUID]] = None,
        von: date,
        bis: date,
        ausloeser_user_id: Optional[UUID] = None,
        trockenlauf: bool = False,
    ) -> PausenAutomatikErgebnis:
        """Documents the missing break of every closed shift in [von, bis].

        Without pause_automatisch the result is empty (gepruefte_tage = 0).
        """
        ergebnis = PausenAutomatikErgebnis()
        row = await self.repo.get(tenant_id=tenant_id)
        if row is None or not row.pause_automatisch:
            return ergebnis
        if von > bis:
            raise PausenUngueltig("Der Zeitraum beginnt nach seinem Ende.")
        rundung = await lade_mandanten_rundung(self.session, tenant_id)
        soll = row.pause_dauer or timedelta(minutes=STANDARD_DAUER_MINUTEN)
        for person in await self.runner.mitarbeiter(tenant_id, user_ids):
            await self.runner.fuer_mitarbeiter(
                tenant_id=tenant_id,
                person=person,
                von=von,
                bis=bis,
                soll_sek=int(soll.total_seconds()),
                platzierung=row.pause_automatik_platzierung,
                feste_uhrzeit=row.pause_automatik_uhrzeit,
                rundung=rundung,
                ergebnis=ergebnis,
                ausloeser_user_id=ausloeser_user_id,
                trockenlauf=trockenlauf,
            )
        return ergebnis
