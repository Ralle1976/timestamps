"""
TimeStamps Backend - Kolonne Repository

Kapselt DB-Zugriffe für Kolonnen und Kolonnen-Mitgliedschaften
(kolonne_mitglied, ORG-014: Mitarbeiter in mehreren Kolonnen).

Multi-Tenancy: Jede Query erzwingt `tenant_id`-Filterung aus dem JWT,
nie aus Request-Body oder Query-Parametern. Schreib-Operationen flushen
nur — Commit/auditiert wird in der Transaktion des Routers (GoBD:
Zustandsänderung + AuditLog atomar, Muster antrag_repo).
"""
from collections.abc import Sequence
from datetime import date, datetime, timezone
from typing import List, Optional, Tuple
from uuid import UUID

from sqlalchemy import exists, or_, select, union_all, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.kolonne import Kolonne
from app.models.kolonne_mitglied import KolonneMitglied
from app.models.mitarbeiter import Mitarbeiter


class MitgliedschaftExistiertError(Exception):
    """User ist bereits Mitglied dieser Kolonne (unique kolonne_id,user_id)."""


class KolonneRepo:
    """Data access for Kolonne + KolonneMitglied. All methods require tenant_id."""

    def __init__(self, session: AsyncSession):
        self.session = session

    # --- Kolonne ---------------------------------------------------------

    async def list(
        self,
        *,
        tenant_id: UUID,
        is_active: Optional[bool] = None,
    ) -> List[Kolonne]:
        stmt = select(Kolonne).where(Kolonne.tenant_id == tenant_id)
        if is_active is not None:
            stmt = stmt.where(Kolonne.is_active == is_active)
        stmt = stmt.order_by(Kolonne.name)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get(
        self, *, tenant_id: UUID, kolonne_id: UUID
    ) -> Optional[Kolonne]:
        stmt = (
            select(Kolonne)
            .where(Kolonne.tenant_id == tenant_id)
            .where(Kolonne.id == kolonne_id)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def create(
        self,
        *,
        tenant_id: UUID,
        name: str,
        beschreibung: Optional[str] = None,
        kolonnenfuehrer_id: Optional[UUID] = None,
    ) -> Kolonne:
        entry = Kolonne(
            tenant_id=tenant_id,
            name=name,
            beschreibung=beschreibung,
            kolonnenfuehrer_id=kolonnenfuehrer_id,
            is_active=True,
        )
        self.session.add(entry)
        await self.session.flush()
        return entry

    async def update(
        self,
        *,
        tenant_id: UUID,
        kolonne_id: UUID,
        name: Optional[str] = None,
        beschreibung: Optional[str] = None,
        kolonnenfuehrer_id: Optional[UUID] = None,
    ) -> Optional[Kolonne]:
        """Teil-Update: None = Feld unverändert lassen."""
        entry = await self.get(tenant_id=tenant_id, kolonne_id=kolonne_id)
        if entry is None:
            return None
        if name is not None:
            entry.name = name
        if beschreibung is not None:
            entry.beschreibung = beschreibung
        if kolonnenfuehrer_id is not None:
            entry.kolonnenfuehrer_id = kolonnenfuehrer_id
        entry.updated_at = datetime.now(timezone.utc)
        await self.session.flush()
        return entry

    async def soft_delete(
        self, *, tenant_id: UUID, kolonne_id: UUID
    ) -> Optional[Kolonne]:
        entry = await self.get(tenant_id=tenant_id, kolonne_id=kolonne_id)
        if entry is None:
            return None
        entry.is_active = False
        entry.updated_at = datetime.now(timezone.utc)
        await self.session.flush()
        return entry

    # --- Mitgliedschaften (kolonne_mitglied) ------------------------------

    async def list_mitglieder(
        self, *, tenant_id: UUID, kolonne_id: UUID
    ) -> List[Tuple[KolonneMitglied, str]]:
        """Mitgliedschaften mit Mitarbeiter-Namen (Join, tenant-scoped)."""
        stmt = (
            select(KolonneMitglied, Mitarbeiter.name)
            .where(KolonneMitglied.tenant_id == tenant_id)
            .where(KolonneMitglied.kolonne_id == kolonne_id)
            .join(
                Mitarbeiter,
                Mitarbeiter.id == KolonneMitglied.user_id,
            )
            .order_by(KolonneMitglied.created_at)
        )
        result = await self.session.execute(stmt)
        return [(row[0], row[1]) for row in result.all()]

    async def get_mitgliedschaft(
        self, *, tenant_id: UUID, kolonne_id: UUID, user_id: UUID
    ) -> Optional[KolonneMitglied]:
        stmt = (
            select(KolonneMitglied)
            .where(KolonneMitglied.tenant_id == tenant_id)
            .where(KolonneMitglied.kolonne_id == kolonne_id)
            .where(KolonneMitglied.user_id == user_id)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def add_mitglied(
        self,
        *,
        tenant_id: UUID,
        kolonne_id: UUID,
        user_id: UUID,
        rolle: str = "mitglied",
        ist_haupt: bool = False,
        gueltig_von: Optional[date] = None,
        gueltig_bis: Optional[date] = None,
    ) -> KolonneMitglied:
        """Mitgliedschaft anlegen; bei ist_haupt vorherige Haupt-Kolonne
        des Users entfernen und mitarbeiter.kolonne_id synchronisieren
        (Legacy-Spalte, ORG-014).

        Raises:
            MitgliedschaftExistiertError: (kolonne_id, user_id) schon vorhanden.
        """
        existing = await self.get_mitgliedschaft(
            tenant_id=tenant_id, kolonne_id=kolonne_id, user_id=user_id
        )
        if existing is not None:
            raise MitgliedschaftExistiertError(
                f"User {user_id} ist bereits Mitglied der Kolonne {kolonne_id}"
            )

        if ist_haupt:
            await self.session.execute(
                update(KolonneMitglied)
                .where(KolonneMitglied.user_id == user_id)
                .where(KolonneMitglied.ist_haupt.is_(True))
                .values(ist_haupt=False)
            )

        entry = KolonneMitglied(
            tenant_id=tenant_id,
            kolonne_id=kolonne_id,
            user_id=user_id,
            rolle=rolle,
            ist_haupt=ist_haupt,
            gueltig_von=gueltig_von,
            gueltig_bis=gueltig_bis,
        )
        self.session.add(entry)

        if ist_haupt:
            mitarbeiter = await self.get_mitarbeiter(
                tenant_id=tenant_id, user_id=user_id
            )
            if mitarbeiter is not None:
                mitarbeiter.kolonne_id = kolonne_id

        await self.session.flush()
        return entry

    async def remove_mitglied(
        self, *, tenant_id: UUID, kolonne_id: UUID, user_id: UUID
    ) -> Optional[tuple[KolonneMitglied, bool]]:
        """Mitgliedschaft entfernen, dazu ob die Alt-Spalte mitarbeiter.kolonne_id
        geleert wurde. Zeigt sie auf diese Kolonne, wird sie geleert - unabhängig
        von ist_haupt. Ohne ihre Zeile stünde die Spalte sonst für die
        Zugehörigkeit ein (kolonnenkreis_im_zeitraum), und die Person zählte
        weiter zur Kolonne."""
        entry = await self.get_mitgliedschaft(
            tenant_id=tenant_id, kolonne_id=kolonne_id, user_id=user_id
        )
        if entry is None:
            return None

        await self.session.delete(entry)

        mitarbeiter = await self.get_mitarbeiter(
            tenant_id=tenant_id, user_id=user_id
        )
        geleert = mitarbeiter is not None and mitarbeiter.kolonne_id == kolonne_id
        if geleert:
            mitarbeiter.kolonne_id = None

        await self.session.flush()
        return entry, geleert

    async def haupt_kolonne_aufheben(
        self, *, tenant_id: UUID, mitarbeiter: Mitarbeiter
    ) -> None:
        """„Ohne Kolonne" (Mitarbeiter-Stammblatt): Alt-Spalte leeren und die
        Mitgliedschaftszeile der bisherigen Haupt-Kolonne entfernen - bliebe sie
        stehen, zählte die Person ohne Kolonne weiter zum Kolonnenkreis von
        Matrix und Kollisionsprüfung (#216). Eine Haupt-Zeile, die in einer
        anderen Kolonne stehen blieb (das frühere „Ohne Kolonne" leerte nur
        die Spalte), wird zur Neben-Mitgliedschaft; Neben-Kolonnen bleiben."""
        kolonne_id = mitarbeiter.kolonne_id
        mitarbeiter.kolonne_id = None
        if kolonne_id is not None:
            await self.remove_mitglied(
                tenant_id=tenant_id, kolonne_id=kolonne_id, user_id=mitarbeiter.id
            )
        await self.session.execute(
            update(KolonneMitglied)
            .where(
                KolonneMitglied.tenant_id == tenant_id,
                KolonneMitglied.user_id == mitarbeiter.id,
                KolonneMitglied.ist_haupt.is_(True),
            )
            .values(ist_haupt=False)
        )

    async def kolonnenkreis_im_zeitraum(
        self,
        *,
        tenant_id: UUID,
        von: date,
        bis: date,
        user_ids: Sequence[UUID] | None = None,
        kolonne_ids: Sequence[UUID] | None = None,
    ) -> dict[UUID, set[UUID]]:
        """Wer im Zeitraum [von, bis] zu welcher Kolonne gehört: user_id -> Kolonnen.

        Beide Quellen in einer Abfrage, damit Auswertungen nicht auseinanderlaufen
        (GitHub #216): Mitgliedschaften, deren Gültigkeitsfenster den Zeitraum
        schneidet, und die Haupt-Kolonne aus der Alt-Spalte mitarbeiter.kolonne_id
        für Paare ohne Mitgliedschaftszeile - hat es eine, regelt deren Fenster
        (die Spalte wird beim Austritt aus der Kolonne nicht immer geleert).
        Gezählt werden nur aktive Mitarbeitende in aktiven Kolonnen, wie die
        Matrix sie listet. user_ids bzw. kolonne_ids grenzen den Kreis ein.
        """
        aktive_kolonnen = select(Kolonne.id).where(
            Kolonne.tenant_id == tenant_id, Kolonne.is_active.is_(True)
        )
        # nur Aktive im eigenen Mandanten, wie die Matrix sie listet
        mitgliedschaften = (
            select(KolonneMitglied.user_id.label("user_id"), KolonneMitglied.kolonne_id)
            .join(Mitarbeiter, Mitarbeiter.id == KolonneMitglied.user_id)
            .where(
                KolonneMitglied.tenant_id == tenant_id,
                Mitarbeiter.tenant_id == tenant_id,
                Mitarbeiter.is_active.is_(True),
                KolonneMitglied.kolonne_id.in_(aktive_kolonnen),
                or_(KolonneMitglied.gueltig_von.is_(None), KolonneMitglied.gueltig_von <= bis),
                or_(KolonneMitglied.gueltig_bis.is_(None), KolonneMitglied.gueltig_bis >= von),
            )
        )
        haupt_kolonnen = select(
            Mitarbeiter.id.label("user_id"), Mitarbeiter.kolonne_id
        ).where(
            Mitarbeiter.tenant_id == tenant_id,
            Mitarbeiter.is_active.is_(True),
            Mitarbeiter.kolonne_id.in_(aktive_kolonnen),
            ~exists().where(
                KolonneMitglied.tenant_id == tenant_id,
                KolonneMitglied.user_id == Mitarbeiter.id,
                KolonneMitglied.kolonne_id == Mitarbeiter.kolonne_id,
            ),
        )
        kreis = union_all(mitgliedschaften, haupt_kolonnen).subquery()
        stmt = select(kreis.c.user_id, kreis.c.kolonne_id)
        if user_ids is not None:
            stmt = stmt.where(kreis.c.user_id.in_(user_ids))
        if kolonne_ids is not None:
            stmt = stmt.where(kreis.c.kolonne_id.in_(kolonne_ids))

        ergebnis: dict[UUID, set[UUID]] = {}
        for user_id, kolonne_id in (await self.session.execute(stmt)).all():
            ergebnis.setdefault(user_id, set()).add(kolonne_id)
        return ergebnis

    # --- Validierungs-Helfer ----------------------------------------------

    async def get_mitarbeiter(
        self, *, tenant_id: UUID, user_id: UUID
    ) -> Optional[Mitarbeiter]:
        """Mitarbeiter im eigenen Mandanten (Validierung kolonnenführer_id /
        member user_id — verhindert Cross-Tenant-FKs)."""
        stmt = (
            select(Mitarbeiter)
            .where(Mitarbeiter.tenant_id == tenant_id)
            .where(Mitarbeiter.id == user_id)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()
