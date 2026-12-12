"""
TimeStamps Backend - §3b-Zuschlags-Feed (MS 8 → MS 5/DATEV)

Berechnet je (Tag, Mitarbeiter, Schicht) die steuerfreien Zuschlags-
Anteile mit der sfn_3b-Engine (minutengenaues Mitternachts-Split,
unabhaengig vom beginntag_prinzip des Arbeitszeitkontos) und liefert
die Zeilen fuer den Lohnart-Feed:

    1040  §3b-Nachtstunden   (20:00-04:00, Abs. 1)
    1050  Samstagsstunden    (Abs. 4, Mandanten-Entscheid)
    1060  Vorfeiertagsstunden
    1070  Wechselschicht-Zuschlag (Abs. 1 S. 1 Nr. 2)

Basis: effektive Schichten (Override > Zyklus via Kolonne->Gruppe).
"""
from datetime import date, timedelta
from typing import Dict, List, Optional, Set
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.kolonne_mitglied import KolonneMitglied
from app.models.schichtplan import SchichtDefinition
from app.repositories.schichtplan_repo import SchichtplanRepo
from app.repositories.arbeitszeitkalender_repo import ArbeitszeitkalenderRepo
from app.services.schichtplan_service import (
    SchichtplanService, pausenfenster, schichtfenster,
)
from app.services.sfn_3b import SfnConfig, splitte_schicht
from app.services.schichtzyklus_engine import Zyklus, baue_zyklus


class ZuschlagService:
    """Lohnart-Feed: §3b-Splits je geplanter Schicht."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def zeilen(
        self, *, tenant_id: UUID, von: date, bis: date,
        config: Optional[SfnConfig] = None,
    ) -> List[dict]:
        repo = SchichtplanRepo(self.session)
        definitionen = await repo.list_definitionen(tenant_id=tenant_id)
        def_je_id = {d.id: d for d in definitionen}

        feiertage = await self._feiertage(tenant_id=tenant_id, von=von - timedelta(days=1), bis=bis + timedelta(days=1))

        # (datum, user_id) -> (code, definition)
        schichten: Dict[tuple, SchichtDefinition] = {}

        # Overrides gewinnen gegen den Zyklus
        overrides = await repo.list_zuordnungen(tenant_id=tenant_id, von=von, bis=bis)
        for o in overrides:
            definition = def_je_id.get(o.schicht_definition_id) if o.schicht_definition_id else None
            if definition is not None:
                schichten[(o.datum, o.user_id)] = definition

        # Zyklus-Basis: je Gruppe Mitglieder aus der gekoppelten Kolonne
        gruppen = await repo.list_gruppen(tenant_id=tenant_id)
        zyklus_rows = {z.id: z for z in await repo.list_zyklen(tenant_id=tenant_id)}
        mitglieder = await self._mitglieder_je_kolonne(
            tenant_id=tenant_id,
            kolonnen_ids=[g.kolonne_id for g in gruppen if g.kolonne_id],
        )
        for gruppe in gruppen:
            zyklus_row = zyklus_rows.get(gruppe.zyklus_id)
            if zyklus_row is None or gruppe.kolonne_id is None:
                continue
            zyklus: Zyklus = baue_zyklus(zyklus_row.muster, zyklus_row.zyklus_startdatum)
            for user_id in mitglieder.get(gruppe.kolonne_id, []):
                datum = von
                while datum <= bis:
                    if (datum, user_id) in schichten:
                        datum += timedelta(days=1)
                        continue
                    code = zyklus.code_fuer_datum(datum, gruppe.gruppen_offset)
                    definition = next(
                        (d for d in definitionen if d.code == code and d.ist_aktiv),
                        None,
                    )
                    if definition is not None:
                        schichten[(datum, user_id)] = definition
                    datum += timedelta(days=1)

        ergebnis: List[dict] = []
        for (datum, user_id), definition in sorted(
            schichten.items(), key=lambda kv: (kv[0][0], str(kv[0][1]))
        ):
            fenster = schichtfenster(datum, definition)
            try:
                split = splitte_schicht(
                    schicht=fenster,
                    pausen=pausenfenster(datum, definition),
                    feiertage=feiertage,
                    config=config or SfnConfig(),
                    code=definition.code,
                    ist_wechselschicht=definition.ist_wechselschicht,
                )
            except ValueError:
                # Degenerierte Definition (ende<=start ohne Mitternachtslogik)
                continue
            ergebnis.append({
                "tag": datum,
                "user_id": user_id,
                "code": split.code,
                "netto_stunden": split.netto_sek / 3600,
                "nacht_stunden": split.nacht_sek / 3600,
                "sonntag_stunden": split.sonntag_sek / 3600,
                "feiertag_stunden": split.feiertag_sek / 3600,
                "samstag_stunden": split.samstag_sek / 3600,
                "vorfeiertag_stunden": split.vorfeiertag_sek / 3600,
                "wechselschicht_stunden": split.wechselschicht_sek / 3600,
                "kumuliert": split.kumuliert,
                "kaskade_modus": split.kaskade_modus,
            })
        return ergebnis

    async def _feiertage(self, *, tenant_id: UUID, von: date, bis: date) -> Set[date]:
        rows = await ArbeitszeitkalenderRepo(self.session).list_feiertage(tenant_id=tenant_id)
        return {f.datum for f in rows if von <= f.datum <= bis}

    async def _mitglieder_je_kolonne(
        self, *, tenant_id: UUID, kolonnen_ids: List[UUID]
    ) -> Dict[UUID, List[UUID]]:
        if not kolonnen_ids:
            return {}
        stmt = select(KolonneMitglied.kolonne_id, KolonneMitglied.user_id).where(
            KolonneMitglied.tenant_id == tenant_id,
            KolonneMitglied.kolonne_id.in_(kolonnen_ids),
        )
        result = await self.session.execute(stmt)
        je_kolonne: Dict[UUID, List[UUID]] = {}
        for kolonne_id, user_id in result.all():
            je_kolonne.setdefault(kolonne_id, []).append(user_id)
        return je_kolonne
