"""
TimeStamps Backend - Leistung Repository (MS 6)

DB-Zugriff fuer auftrag_leistungen: Listen, Import (Replace-Semantik
innerhalb der laufenden Transaktion), Leeren. Multi-Tenancy: jede Query
erzwingt tenant_id. Commit + Audit uebernimmt der Router.
"""
from datetime import datetime, timezone
from decimal import Decimal
from typing import List, Optional, Sequence
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.auftrag_leistung import AuftragLeistung, LEISTUNG_ARTEN, LEISTUNG_QUELLEN
from app.services.gaeb_import import GaebPosition

# Numeric-Spaltenränder: menge Numeric(14,3), einzelpreis Numeric(12,4),
# gesamtpreis Numeric(14,2) - ein Import-Wert ausserhalb fällt auf None,
# statt den INSERT zu sprengen.
_MAX_MENGE = Decimal("999999999")
_MAX_PREIS = Decimal("99999999.9999")
_MAX_GESAMT = Decimal("9999999999.99")


def _dezimal(wert, stellen: int, maximum: Decimal) -> Optional[Decimal]:
    """Parser-Lieferung (float/int/str) in einen sicheren Numeric-Wert."""
    if wert is None:
        return None
    d = Decimal(str(wert))
    if not d.is_finite() or abs(d) > maximum:
        return None
    return d.quantize(Decimal(1).scaleb(-stellen))


def _text_or_none(wert: Optional[str]) -> Optional[str]:
    return wert or None


class LeistungRepo:
    """Data access for auftrag_leistungen. All methods require tenant_id."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def list(
        self, *, tenant_id: UUID, auftrag_id: UUID
    ) -> List[AuftragLeistung]:
        stmt = (
            select(AuftragLeistung)
            .where(AuftragLeistung.tenant_id == tenant_id)
            .where(AuftragLeistung.auftrag_id == auftrag_id)
            .where(AuftragLeistung.is_active.is_(True))
            .order_by(AuftragLeistung.pos_nummer, AuftragLeistung.created_at)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def count(self, *, tenant_id: UUID, auftrag_id: UUID) -> int:
        stmt = (
            select(func.count())
            .select_from(AuftragLeistung)
            .where(AuftragLeistung.tenant_id == tenant_id)
            .where(AuftragLeistung.auftrag_id == auftrag_id)
            .where(AuftragLeistung.is_active.is_(True))
        )
        result = await self.session.execute(stmt)
        return int(result.scalar_one())

    async def leeren(self, *, tenant_id: UUID, auftrag_id: UUID) -> int:
        """Aktive Zeilen des Auftrags GoBD-konform deaktivieren (Import-Replace)."""
        stmt = (
            update(AuftragLeistung)
            .where(AuftragLeistung.tenant_id == tenant_id)
            .where(AuftragLeistung.auftrag_id == auftrag_id)
            .where(AuftragLeistung.is_active.is_(True))
            .values(is_active=False, updated_at=datetime.now(timezone.utc))
        )
        result = await self.session.execute(stmt)
        return int(result.rowcount or 0)

    async def einfuegen(
        self,
        *,
        tenant_id: UUID,
        auftrag_id: UUID,
        zeilen: Sequence[GaebPosition],
        quelle: str,
        gaeb_phase: Optional[str],
        import_lauf_id: UUID,
    ) -> int:
        """GAEB-Zeilen als ORM-Zeilen einfuegen; ersetzt keine Bestand."""
        if quelle not in LEISTUNG_QUELLEN:
            raise ValueError(f"unbekannte quelle: {quelle!r}")
        eingefuegt = 0
        for zeile in zeilen:
            if zeile.art not in LEISTUNG_ARTEN:
                continue
            self.session.add(AuftragLeistung(
                tenant_id=tenant_id,
                auftrag_id=auftrag_id,
                pos_nummer=_text_or_none(zeile.pos_nummer),
                art=zeile.art,
                kurztext=_text_or_none(zeile.kurztext),
                langtext=_text_or_none(zeile.langtext),
                menge=_dezimal(zeile.menge, 3, _MAX_MENGE),
                einheit=_text_or_none(zeile.einheit),
                einzelpreis=_dezimal(zeile.einzelpreis, 4, _MAX_PREIS),
                gesamtpreis_netto=_dezimal(zeile.gesamtpreis, 2, _MAX_GESAMT),
                quelle=quelle,
                gaeb_phase=gaeb_phase if gaeb_phase in ("81", "83", "86") else None,
                import_lauf_id=import_lauf_id,
            ))
            eingefuegt += 1
        await self.session.flush()
        return eingefuegt
