"""
TimeStamps Backend - Schichtplan Repository (MS 8)

Kapselt DB-Zugriffe auf schicht_definitionen, schicht_zyklen,
schicht_gruppen und schicht_zuordnungen. Multi-Tenancy: jede Query
erzwingt den tenant_id-Filter. Schreib-Operationen flushen nur —
Commit + AuditLog macht der Router atomar (Muster kolonne_repo).
"""
from datetime import date
from typing import List, Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.schichtplan import (
    SchichtDefinition, SchichtZyklus, SchichtGruppe, SchichtZuordnung,
)


class SchichtplanRepo:
    """Data access for the four MS 8 shift-plan tables. All methods require tenant_id."""

    def __init__(self, session: AsyncSession):
        self.session = session

    # --- SchichtDefinitionen --------------------------------------------

    async def list_definitionen(self, *, tenant_id: UUID) -> List[SchichtDefinition]:
        stmt = (
            select(SchichtDefinition)
            .where(SchichtDefinition.tenant_id == tenant_id)
            .order_by(SchichtDefinition.code)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_definition(self, *, tenant_id: UUID, definition_id: UUID) -> Optional[SchichtDefinition]:
        stmt = (
            select(SchichtDefinition)
            .where(SchichtDefinition.tenant_id == tenant_id)
            .where(SchichtDefinition.id == definition_id)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def create_definition(self, definition: SchichtDefinition) -> SchichtDefinition:
        self.session.add(definition)
        await self.session.flush()
        await self.session.refresh(definition)
        return definition

    # --- SchichtZyklen ---------------------------------------------------

    async def list_zyklen(self, *, tenant_id: UUID) -> List[SchichtZyklus]:
        stmt = (
            select(SchichtZyklus)
            .where(SchichtZyklus.tenant_id == tenant_id)
            .order_by(SchichtZyklus.name)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_zyklus(self, *, tenant_id: UUID, zyklus_id: UUID) -> Optional[SchichtZyklus]:
        stmt = (
            select(SchichtZyklus)
            .where(SchichtZyklus.tenant_id == tenant_id)
            .where(SchichtZyklus.id == zyklus_id)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def create_zyklus(self, zyklus: SchichtZyklus) -> SchichtZyklus:
        self.session.add(zyklus)
        await self.session.flush()
        await self.session.refresh(zyklus)
        return zyklus

    # --- SchichtGruppen --------------------------------------------------

    async def list_gruppen(self, *, tenant_id: UUID) -> List[SchichtGruppe]:
        stmt = (
            select(SchichtGruppe)
            .where(SchichtGruppe.tenant_id == tenant_id)
            .order_by(SchichtGruppe.name)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_gruppe(self, *, tenant_id: UUID, gruppe_id: UUID) -> Optional[SchichtGruppe]:
        stmt = (
            select(SchichtGruppe)
            .where(SchichtGruppe.tenant_id == tenant_id)
            .where(SchichtGruppe.id == gruppe_id)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def create_gruppe(self, gruppe: SchichtGruppe) -> SchichtGruppe:
        self.session.add(gruppe)
        await self.session.flush()
        await self.session.refresh(gruppe)
        return gruppe

    # --- SchichtZuordnungen ----------------------------------------------

    async def list_zuordnungen(self, *, tenant_id: UUID, von: date, bis: date) -> List[SchichtZuordnung]:
        """Alle nicht-stornierten Overrides im Zeitraum [von, bis]."""
        stmt = (
            select(SchichtZuordnung)
            .where(SchichtZuordnung.tenant_id == tenant_id)
            .where(SchichtZuordnung.datum.between(von, bis))
            .where(SchichtZuordnung.is_storniert == False)  # noqa: E712
            .order_by(SchichtZuordnung.datum, SchichtZuordnung.user_id)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def list_zuordnungen_fuer_user(
        self, *, tenant_id: UUID, user_id: UUID, von: date, bis: date
    ) -> List[SchichtZuordnung]:
        stmt = (
            select(SchichtZuordnung)
            .where(SchichtZuordnung.tenant_id == tenant_id)
            .where(SchichtZuordnung.user_id == user_id)
            .where(SchichtZuordnung.datum.between(von, bis))
            .where(SchichtZuordnung.is_storniert == False)  # noqa: E712
            .order_by(SchichtZuordnung.datum)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_zuordnung(self, *, tenant_id: UUID, zuordnung_id: UUID) -> Optional[SchichtZuordnung]:
        """Eine Zuordnung nach Kennung, mit Zeilensperre: nur der Tausch liest
        so, und von zwei Tauschen derselben Zeile darf nur der erste gelingen.
        Der Unique-Index faengt das nicht ab, weil die Tausch-Ziele verschieden
        sind."""
        stmt = (
            select(SchichtZuordnung)
            .where(SchichtZuordnung.tenant_id == tenant_id)
            .where(SchichtZuordnung.id == zuordnung_id)
            .with_for_update()
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def create_zuordnung(self, zuordnung: SchichtZuordnung) -> SchichtZuordnung:
        self.session.add(zuordnung)
        await self.session.flush()
        await self.session.refresh(zuordnung)
        return zuordnung
