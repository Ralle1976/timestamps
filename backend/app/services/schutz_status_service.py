"""
TimeStamps Backend - Schutzstatus (JArbSchG/MuSchG) fuer Analytics

Eigener Service, damit analytics_service.py sich auf Scope, Zeilen und
Auswertung konzentriert. Liefert je Mitarbeiter nur, was im Zeitraum
relevant ist:

- JArbSchG: Minderjaehrigkeit (aus Geburtsdatum am Periodenende neu
  berechnet; das Profil-Feld `altersgruppe` ist ein veralteter Snapshot)
  und dokumentierte Verstoesse im Zeitraum.
- MuSchG: aktives Profil und Beschaeftigungsverbot im Zeitraum. Das sind
  Gesundheitsdaten (Art. 9 DSGVO) — die Abfrage laeuft nur fuer den
  Mandanten-Admin (`mit_muschg`).

Die MuSchG-Tabellen sind in den Migrationen noch nicht angelegt (nur die
Modelle existieren, auf `UnmigratedBase` ausserhalb von `Base.metadata`).
Ohne Existenzpruefung wuerde die Auswertung dort mit UndefinedTable
scheitern; `to_regclass` macht den Block optional.
"""
from datetime import date
from typing import Dict, Sequence
from uuid import UUID

from sqlalchemy import case, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.jugendschutz import JugendschutzProfil, JugendschutzVerstoss
from app.models.muschutz import (
    Beschaeftigungsverbot,
    MutterschutzProfil,
    MutterschutzStatus,
)
from app.services.analytics_auswertung import SchutzStatus


def alter_am(geburtsdatum: date, stichtag: date) -> int:
    """Alter in vollendeten Jahren am Stichtag."""
    return (
        stichtag.year
        - geburtsdatum.year
        - ((stichtag.month, stichtag.day) < (geburtsdatum.month, geburtsdatum.day))
    )


class SchutzStatusService:
    """JArbSchG-/MuSchG-Lage je Mitarbeiter (tenant-scoped)."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def _tabellen_existieren(self, *namen: str) -> bool:
        """Postgres: existieren alle Tabellen im public-Schema?"""
        for name in namen:
            vorhanden = (await self.db.execute(
                text("SELECT to_regclass(:name)"),
                {"name": f"public.{name}"},
            )).scalar_one_or_none()
            if vorhanden is None:
                return False
        return True

    async def lade(
        self,
        *,
        tenant_id: UUID,
        user_ids: Sequence[UUID],
        von: date,
        bis: date,
        mit_muschg: bool = False,
    ) -> Dict[UUID, SchutzStatus]:
        if not user_ids:
            return {}
        ids = list(user_ids)
        daten: Dict[UUID, Dict[str, object]] = {}

        def _eintrag(employee_id: UUID) -> Dict[str, object]:
            return daten.setdefault(employee_id, {
                "minderjaehrig": False,
                "jarbschg_verstoesse": 0,
                "jarbschg_kritisch": 0,
                "mutterschutz_aktiv": False,
                "beschaeftigungsverbot": False,
            })

        profile = (await self.db.execute(
            select(JugendschutzProfil.employee_id, JugendschutzProfil.geburtsdatum)
            .where(
                JugendschutzProfil.tenant_id == tenant_id,
                JugendschutzProfil.employee_id.in_(ids),
            )
        )).all()
        for employee_id, geburtsdatum in profile:
            if alter_am(geburtsdatum, bis) < 18:
                _eintrag(employee_id)["minderjaehrig"] = True

        verstoesse = (await self.db.execute(
            select(
                JugendschutzVerstoss.employee_id,
                func.count(JugendschutzVerstoss.id),
                func.coalesce(
                    func.sum(case(
                        (JugendschutzVerstoss.schweregrad.in_(
                            ("KRITISCH", "BLOCKIERUNG")
                        ), 1),
                        else_=0,
                    )),
                    0,
                ),
            )
            .where(
                JugendschutzVerstoss.tenant_id == tenant_id,
                JugendschutzVerstoss.employee_id.in_(ids),
                JugendschutzVerstoss.datum >= von,
                JugendschutzVerstoss.datum <= bis,
            )
            .group_by(JugendschutzVerstoss.employee_id)
        )).all()
        for employee_id, anzahl, kritisch in verstoesse:
            eintrag = _eintrag(employee_id)
            eintrag["jarbschg_verstoesse"] = int(anzahl)
            eintrag["jarbschg_kritisch"] = int(kritisch)

        if mit_muschg and await self._tabellen_existieren(
            "mutterschutz_profil", "beschaeftigungsverbot"
        ):
            for employee_id in (await self.db.execute(
                select(MutterschutzProfil.employee_id).where(
                    MutterschutzProfil.tenant_id == tenant_id,
                    MutterschutzProfil.employee_id.in_(ids),
                    MutterschutzProfil.status == MutterschutzStatus.AKTIV.value,
                )
            )).scalars().all():
                _eintrag(employee_id)["mutterschutz_aktiv"] = True

            for employee_id in (await self.db.execute(
                select(Beschaeftigungsverbot.employee_id)
                .where(
                    Beschaeftigungsverbot.tenant_id == tenant_id,
                    Beschaeftigungsverbot.employee_id.in_(ids),
                    Beschaeftigungsverbot.von_datum <= bis,
                    Beschaeftigungsverbot.bis_datum >= von,
                )
                .distinct()
            )).scalars().all():
                _eintrag(employee_id)["beschaeftigungsverbot"] = True

        return {
            employee_id: SchutzStatus(
                minderjaehrig=bool(werte["minderjaehrig"]),
                jarbschg_verstoesse=int(werte["jarbschg_verstoesse"]),
                jarbschg_kritisch=int(werte["jarbschg_kritisch"]),
                mutterschutz_aktiv=bool(werte["mutterschutz_aktiv"]),
                beschaeftigungsverbot=bool(werte["beschaeftigungsverbot"]),
            )
            for employee_id, werte in daten.items()
        }
