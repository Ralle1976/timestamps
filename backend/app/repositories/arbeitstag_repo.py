"""
TimeStamps Backend - Arbeitstag Repository (Ist-Abgleich)

Kapselt DB-Zugriffe für das Tagesaggregat `arbeitstag` und den monatlichen
Fortschluss des `arbeitszeitkonto`. Upserts laufen über ON CONFLICT, damit
ein Recalc idempotent ist (gleiche Stempel => gleiche Zeile, kein Duplikat).

Multi-Tenancy: Jede Query erzwingt `tenant_id`-Filterung aus dem JWT,
nie aus Request-Body oder Query-Parametern.
"""
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List, Optional
from uuid import UUID

from sqlalchemy import case, extract, func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.arbeitstag import Arbeitstag
from app.models.arbeitszeitkonto import Arbeitszeitkonto

# Spalten, die ein Recalc überschreibt (created_at bleibt unangetastet)
_TAG_UPDATE_SPALTEN = (
    "schicht_start", "schicht_ende", "weitere_schichten", "pausen",
    "brutto_sek", "pausen_sek", "netto_sek", "netto_gerundet_sek",
    "rundung_typ", "soll_stunden", "saldierung_typ", "quelle", "anomalien",
)


class ArbeitstagRepo:
    """Data access for Arbeitstag + Arbeitszeitkonto-Fortschritt.
    All methods require tenant_id (from JWT)."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def upsert_tag(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        tag: date,
        werte: Dict[str, Any],
    ) -> None:
        """Idempotenter Tages-Upsert via ON CONFLICT (tenant_id, user_id, tag)."""
        stmt = (
            pg_insert(Arbeitstag)
            .values(
                tenant_id=tenant_id,
                user_id=user_id,
                tag=tag,
                **werte,
            )
            .on_conflict_do_update(
                index_elements=["tenant_id", "user_id", "tag"],
                set_={spalte: werte[spalte] for spalte in _TAG_UPDATE_SPALTEN},
            )
        )
        await self.session.execute(stmt)

    async def list_tage(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        von: date,
        bis: date,
    ) -> List[Arbeitstag]:
        result = await self.session.execute(
            select(Arbeitstag)
            .where(Arbeitstag.tenant_id == tenant_id)
            .where(Arbeitstag.user_id == user_id)
            .where(Arbeitstag.tag >= von)
            .where(Arbeitstag.tag <= bis)
            .order_by(Arbeitstag.tag)
        )
        return list(result.scalars().all())

    async def aggregate_monat(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        monat: date,
    ) -> Optional[Dict[str, Decimal]]:
        """Monatssummen aus arbeitstag: Soll, Netto-Sekunden, Urlaub- und
        Krankstunden, Anzahl Tage. Ist (inkl. Urlaubs-/Krankheitsgutschrift)
        rechnet der Aufrufer — reine Python-Logik, testbar ohne DB."""
        result = await self.session.execute(
            select(
                func.coalesce(func.sum(Arbeitstag.soll_stunden), 0),
                func.coalesce(func.sum(Arbeitstag.netto_gerundet_sek), 0),
                func.coalesce(
                    func.sum(
                        case(
                            (Arbeitstag.saldierung_typ == "urlaub", Arbeitstag.soll_stunden),
                            else_=Decimal("0"),
                        )
                    ),
                    0,
                ),
                func.coalesce(
                    func.sum(
                        case(
                            (Arbeitstag.saldierung_typ == "krank", Arbeitstag.soll_stunden),
                            else_=Decimal("0"),
                        )
                    ),
                    0,
                ),
                func.count(Arbeitstag.id),
            ).where(
                Arbeitstag.tenant_id == tenant_id,
                Arbeitstag.user_id == user_id,
                extract("year", Arbeitstag.tag) == monat.year,
                extract("month", Arbeitstag.tag) == monat.month,
            )
        )
        soll, netto_sek, urlaub, krank, tage = result.one()
        # Urlaub/Krank zählen als erfüllte Sollzeit (kein Minus-Saldo);
        # reine Sekunden->Stunden-Umrechnung, kaufmännisch gerundet.
        ist = (
            Decimal(netto_sek) / Decimal(3600) + Decimal(urlaub) + Decimal(krank)
        ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        return {
            "soll_stunden": Decimal(soll).quantize(Decimal("0.01")),
            "ist_stunden": ist,
            "urlaub_stunden": Decimal(urlaub).quantize(Decimal("0.01")),
            "krank_stunden": Decimal(krank).quantize(Decimal("0.01")),
            "tage": int(tage),
        }

    async def upsert_konto(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        monat: date,
        soll_stunden: Decimal,
        ist_stunden: Decimal,
        urlaub_stunden: Decimal,
        krank_stunden: Decimal,
    ) -> None:
        """Idempotenter Monats-Upsert via ON CONFLICT (tenant_id, user_id, monat).
        ueberstunden ist eine GENERATED-Spalte und wird vom DB-Layer berechnet."""
        stmt = (
            pg_insert(Arbeitszeitkonto)
            .values(
                tenant_id=tenant_id,
                user_id=user_id,
                monat=monat,
                soll_stunden=soll_stunden,
                ist_stunden=ist_stunden,
                urlaub_stunden=urlaub_stunden,
                krank_stunden=krank_stunden,
            )
            .on_conflict_do_update(
                index_elements=["tenant_id", "user_id", "monat"],
                set_={
                    "soll_stunden": soll_stunden,
                    "ist_stunden": ist_stunden,
                    "urlaub_stunden": urlaub_stunden,
                    "krank_stunden": krank_stunden,
                    "updated_at": func.now(),
                },
            )
        )
        await self.session.execute(stmt)
