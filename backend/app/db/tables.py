"""Which of the given tables exist in the schema public.

Model tables without a migration (MuSchG, on UnmigratedBase) are built by
neither the Alembic chain nor create_all on Base, so they are missing wherever
nothing else created them. Code that clones or empties tables from a list asks
here first instead of failing on UndefinedTable.
"""
from typing import Sequence

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


async def fehlende_tabellen(db: AsyncSession, namen: Sequence[str]) -> set[str]:
    """The names in ``namen`` that have no table in the schema public."""
    rows = (
        await db.execute(
            text(
                "SELECT name FROM unnest(CAST(:namen AS text[])) AS t(name) "
                "WHERE to_regclass('public.' || name) IS NULL"
            ),
            {"namen": list(namen)},
        )
    ).all()
    return {row[0] for row in rows}
