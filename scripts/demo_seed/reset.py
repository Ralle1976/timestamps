"""Demo-Reset: Tabellen, die vor der Mandanten-Loeschung geleert werden.

Ohne das scheitert das Loeschen des Demo-Mandants (RESTRICT auf tenants,
Append-Only-Trigger, CHECK-Constraints). Der stuendliche Cron setzt den
Mandanten aber neu auf (docker-compose.demo.yml).
"""
from typing import Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.tables import fehlende_tabellen

# alle mit tenant_id; warum sie vor der Mandanten-Loeschung geleert werden,
# steht am Aufruf in seed_demo.py
RESET_TABELLEN = (
    "beschaeftigungsverbot",
    "gefaehrdungsbeurteilung",
    "maschinen_zeiteintraege",
    "einsaetze",
    "ressourcen",
    "stundenzettel_pos",
    "schicht_zuordnungen",
    "schicht_gruppen",
)


async def vorhandene_reset_tabellen(db: AsyncSession) -> Sequence[str]:
    """RESET_TABELLEN in ihrer Reihenfolge, soweit sie im Schema public existieren.

    beschaeftigungsverbot und gefaehrdungsbeurteilung sind Modelltabellen ohne
    Migration: sie gibt es nur dort, wo create_all lief. Der Reset darf auf
    einer DB, die nur die Migrationskette aufgebaut hat, nicht scheitern.
    """
    fehlt = await fehlende_tabellen(db, RESET_TABELLEN)
    return [tabelle for tabelle in RESET_TABELLEN if tabelle not in fehlt]
