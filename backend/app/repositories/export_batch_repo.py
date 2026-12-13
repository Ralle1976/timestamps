"""
TimeStamps Backend - Export-Ledger Repository

DB-Zugriff fuer Export-Laeufe, Festschreibung und Lohnart-Mappings.
Schreiboperationen flushen nur; Commit/Audit macht der Router in derselben
Transaktion (Muster auftrag_repo).

Der Bestand wird je Schluessel auf die letzte festgeschriebene Zeile
reduziert. Das Ledger ist append-only - eine Korrektur ist eine neue Zeile,
die alte bleibt als Nachweis stehen.
"""
from datetime import date
from typing import Dict, Iterable, List, Optional, Sequence, Tuple
from uuid import UUID

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.export_batches import ExportBatch, ExportBatchItem, LohnartMapping
from app.models.wave3a import MonatsRetroDelta
from app.services.export_ledger import BestandZeile, quell_hash
from app.services.lohn_positionen import LohnartPosition

Schluessel = Tuple[str, str, date, date]


class ExportBatchRepo:
    """Data access for export batches and the lohnart mapping."""

    def __init__(self, session: AsyncSession):
        self.session = session

    # === Lohnart-Mapping ===

    async def hole_mandant_mappings(
        self, tenant_id: UUID, nur_aktive: bool = True
    ) -> List[LohnartMapping]:
        stmt = select(LohnartMapping).where(LohnartMapping.tenant_id == tenant_id)
        if nur_aktive:
            stmt = stmt.where(LohnartMapping.aktiv.is_(True))
        stmt = stmt.order_by(LohnartMapping.quelle, LohnartMapping.gueltig_ab)
        return list((await self.session.execute(stmt)).scalars().all())

    async def ersetze_mandant_mapping(
        self, tenant_id: UUID, regeln: Iterable[LohnartMapping]
    ) -> List[LohnartMapping]:
        """Deaktiviert aktive Vorgaenger (GoBD-Historie) und legt neue Regeln an."""
        heute = date.today()
        bestehende = await self.hole_mandant_mappings(tenant_id, nur_aktive=True)
        for zeile in bestehende:
            zeile.aktiv = False
            if zeile.gueltig_bis is None:
                zeile.gueltig_bis = heute
        await self.session.flush()

        neu = [
            LohnartMapping(
                tenant_id=tenant_id,
                quelle=regel.quelle,
                ziel_schluessel=regel.ziel_schluessel,
                ziel_bezeichnung=regel.ziel_bezeichnung,
                kostenstelle=regel.kostenstelle,
                gueltig_ab=regel.gueltig_ab,
                gueltig_bis=regel.gueltig_bis,
                aktiv=regel.aktiv,
            )
            if isinstance(regel, LohnartMapping)
            else regel
            for regel in regeln
        ]
        self.session.add_all(neu)
        await self.session.flush()
        return neu

    # === Bestand / Festschreibung ===

    async def hole_bestand(
        self, tenant_id: UUID, zeitraum_von: date, zeitraum_bis: date
    ) -> Dict[Schluessel, BestandZeile]:
        """Letzte festgeschriebene Zeile je Schluessel im Zeitraum."""
        stmt = (
            select(ExportBatchItem)
            .where(
                ExportBatchItem.tenant_id == tenant_id,
                ExportBatchItem.exported_in_batch_id.in_(
                    select(ExportBatch.id).where(
                        ExportBatch.tenant_id == tenant_id,
                        ExportBatch.zeitraum_von == zeitraum_von,
                        ExportBatch.zeitraum_bis == zeitraum_bis,
                    )
                ),
            )
            .order_by(ExportBatchItem.erstellt_am, ExportBatchItem.id)
        )
        rows = (await self.session.execute(stmt)).scalars().all()

        bestand: Dict[Schluessel, BestandZeile] = {}
        for row in rows:
            schluessel = (
                row.personalnummer, row.lohnart, row.zeitraum_von, row.zeitraum_bis
            )
            # Append-only: die spaeteste Zeile gewinnt.
            bestand[schluessel] = BestandZeile(
                personalnummer=row.personalnummer,
                mitarbeiter_name=row.mitarbeiter_name or "",
                lohnart=row.lohnart,
                bezeichnung=row.bezeichnung,
                kostenstelle=row.kostenstelle,
                einheit=row.einheit,
                zeitraum_von=row.zeitraum_von,
                zeitraum_bis=row.zeitraum_bis,
                voll_wert=row.voll_wert,
                quell_hash=row.quell_hash,
                item_id=row.id,
            )
        return bestand

    async def sperre_zeitraum(
        self, tenant_id: UUID, zeitraum_von: date, zeitraum_bis: date
    ) -> None:
        """Serialisiert parallele Laeufe je Mandant+Zeitraum (Advisory Lock).

        Ohne die Sperre koennten zwei gleichzeitige Requests beide eine
        Korrektur gegen denselben Vorgaenger buchen.
        """
        key = f"export:{tenant_id}:{zeitraum_von}:{zeitraum_bis}"
        await self.session.execute(
            text("SELECT pg_advisory_xact_lock(hashtext(:key))"), {"key": key}
        )

    async def naechste_nummer(self, tenant_id: UUID) -> int:
        hoechste = (
            await self.session.execute(
                select(func.max(ExportBatch.batch_nummer)).where(
                    ExportBatch.tenant_id == tenant_id
                )
            )
        ).scalar_one_or_none()
        return int(hoechste or 0) + 1

    async def speichere_batch(
        self,
        *,
        tenant_id: UUID,
        batch_nummer: int,
        profil_code: str,
        format_code: str,
        zeitraum_von: date,
        zeitraum_bis: date,
        lauf_typ: str,
        erstellt_von: Optional[UUID],
        datei_name: Optional[str],
        datei_pfad: Optional[str],
        pruefsumme_sha256: Optional[str],
        basis_batch_id: Optional[UUID],
        plan,
        notiz: Optional[str] = None,
    ) -> ExportBatch:
        """Schreibt Lauf + Zeilen und setzt die Festschreibung."""
        zeilen = list(plan.zu_exportieren)
        batch = ExportBatch(
            tenant_id=tenant_id,
            batch_nummer=batch_nummer,
            profil_code=profil_code,
            format_code=format_code,
            zeitraum_von=zeitraum_von,
            zeitraum_bis=zeitraum_bis,
            lauf_typ=lauf_typ,
            status="FESTGESCHRIEBEN",
            positionen_anzahl=len(zeilen),
            summe_wert=plan.summe_wert,
            datei_name=datei_name,
            datei_pfad=datei_pfad,
            pruefsumme_sha256=pruefsumme_sha256,
            basis_batch_id=basis_batch_id,
            erstellt_von=erstellt_von,
            notiz=notiz,
        )
        self.session.add(batch)
        await self.session.flush()

        for zeile in zeilen:
            self.session.add(
                _item(tenant_id=tenant_id, batch_id=batch.id, zeile=zeile)
            )
        await self.session.flush()
        return batch

    # === Lesen ===

    async def liste(self, tenant_id: UUID, *, limit: int = 50) -> List[ExportBatch]:
        stmt = (
            select(ExportBatch)
            .where(ExportBatch.tenant_id == tenant_id)
            .order_by(ExportBatch.batch_nummer.desc())
            .limit(limit)
        )
        return list((await self.session.execute(stmt)).scalars().all())

    async def hole_retro_deltas(
        self,
        tenant_id: UUID,
        *,
        jahr: int,
        monat: int,
        user_ids: Sequence[UUID],
    ) -> List[MonatsRetroDelta]:
        if not user_ids:
            return []
        return list(
            (
                await self.session.execute(
                    select(MonatsRetroDelta).where(
                        MonatsRetroDelta.tenant_id == tenant_id,
                        MonatsRetroDelta.ziel_jahr == jahr,
                        MonatsRetroDelta.ziel_monat == monat,
                        MonatsRetroDelta.user_id.in_(list(user_ids)),
                    )
                )
            )
            .scalars()
            .all()
        )

    async def hole_batch(self, tenant_id: UUID, batch_id: UUID) -> Optional[ExportBatch]:
        stmt = select(ExportBatch).where(
            ExportBatch.tenant_id == tenant_id, ExportBatch.id == batch_id
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def hole_items(
        self, tenant_id: UUID, batch_id: UUID
    ) -> List[ExportBatchItem]:
        stmt = (
            select(ExportBatchItem)
            .where(
                ExportBatchItem.tenant_id == tenant_id,
                ExportBatchItem.batch_id == batch_id,
            )
            .order_by(
                ExportBatchItem.personalnummer,
                ExportBatchItem.lohnart,
                ExportBatchItem.erstellt_am,
            )
        )
        return list((await self.session.execute(stmt)).scalars().all())


def _item(*, tenant_id: UUID, batch_id: UUID, zeile) -> ExportBatchItem:
    position: LohnartPosition = zeile.position
    return ExportBatchItem(
        batch_id=batch_id,
        tenant_id=tenant_id,
        mitarbeiter_id=position.mitarbeiter_id,
        personalnummer=position.personalnummer,
        mitarbeiter_name=position.mitarbeiter_name,
        lohnart=position.lohnart,
        bezeichnung=position.bezeichnung,
        kostenstelle=position.kostenstelle,
        einheit=position.einheit,
        zeitraum_von=position.zeitraum_von,
        zeitraum_bis=position.zeitraum_bis,
        wert=zeile.wert,
        voll_wert=zeile.voll_wert,
        korrektur_typ=zeile.korrektur_typ,
        vorgaenger_item_id=zeile.vorgaenger_item_id,
        # Hash des VOLLEN neuen Werts, nicht der Differenz: der naechste
        # Lauf muss den berechneten Vollwert wiedererkennen.
        quell_hash=quell_hash(zeile.quell_position),
        exported_in_batch_id=batch_id,
    )


def item_zu_position(item: ExportBatchItem) -> LohnartPosition:
    """Ledger-Zeile zurueck in eine Position (Datei-Reproduktion)."""
    return LohnartPosition(
        mitarbeiter_id=item.mitarbeiter_id,
        personalnummer=item.personalnummer,
        mitarbeiter_name=item.mitarbeiter_name or "",
        lohnart=item.lohnart,
        bezeichnung=item.bezeichnung,
        wert=item.wert,
        einheit=item.einheit,
        kostenstelle=item.kostenstelle,
        zeitraum_von=item.zeitraum_von,
        zeitraum_bis=item.zeitraum_bis,
        korrektur_typ=item.korrektur_typ,
        vorgaenger_wert=None,
    )
