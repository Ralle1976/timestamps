"""WebAuthn / Passkeys (Smartphone Biometrie als 2FA- & Login-Alternative)

Revision ID: o1a2b3c4d5e6
Revises: n1a2b3c4d5e6 (MS 15)
Create Date: 2026-12-09

Ergänzt ``user_passkeys`` zur Speicherung oeffentlicher WebAuthn-Schluessel
(DSGVO Art. 9 konform: keine Biometriedaten auf dem Server). Additive,
idempotente Migration aus dem ORM.
"""
from typing import Sequence, Union

from alembic import op
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateIndex, CreateTable

from app.models.passkey import UserPasskey

revision: str = "o1a2b3c4d5e6"
down_revision: Union[str, None] = "n1a2b3c4d5e6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_DIALECT = postgresql.dialect()
_TABLES = (UserPasskey.__table__,)


def _erzeuge_tabelle(tbl) -> None:
    op.execute(
        str(CreateTable(tbl, if_not_exists=True).compile(dialect=_DIALECT))
    )
    for index in tbl.indexes:
        op.execute(
            str(CreateIndex(index, if_not_exists=True).compile(dialect=_DIALECT))
        )


def upgrade() -> None:
    _erzeuge_tabelle(_TABLES[0])


def downgrade() -> None:
    for tbl in _TABLES:
        for index in reversed(list(tbl.indexes)):
            op.execute(f"DROP INDEX IF EXISTS {index.name}")
        op.execute(f"DROP TABLE IF EXISTS {tbl.name}")
