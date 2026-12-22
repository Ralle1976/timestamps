"""Base.metadata is the schema contract and has to equal the Alembic chain.

The MuSchG models have no revision. They used to be imported in
app/models/__init__.py, so `alembic check` reported four tables to create and
create_all built them on test databases only.
"""
import app.models  # noqa: F401 - registers every migrated table
import app.services.muschg_service  # noqa: F401 - imports the unmigrated models
import app.services.schutz_status_service  # noqa: F401
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import configure_mappers
from sqlalchemy.schema import CreateTable

from app.db.database import Base
from app.db.unmigrated import UnmigratedBase
from app.models.mitarbeiter import Mitarbeiter
from app.models.tenant import Tenant

MUSCHG_TABELLEN = {"mutterschutz_profil", "beschaeftigungsverbot", "stillzeit", "gefaehrdungsbeurteilung"}


def test_unmigrierte_tabellen_fehlen_in_base_metadata():
    assert set(UnmigratedBase.metadata.tables) == MUSCHG_TABELLEN
    assert set(Base.metadata.tables).isdisjoint(MUSCHG_TABELLEN)


def test_base_hat_keine_beziehung_zu_den_unmigrierten_modellen():
    configure_mappers()
    for modell in (Tenant, Mitarbeiter):
        ziele = {rel.mapper.class_.__name__ for rel in modell.__mapper__.relationships}
        assert not ziele & {"MutterschutzProfil", "Beschaeftigungsverbot", "Stillzeit", "Gefaehrdungsbeurteilung"}


def test_ddl_der_unmigrierten_modelle_kompiliert():
    # A ForeignKey by string name would not resolve across the two MetaData objects.
    dialect = postgresql.dialect()
    for tabelle in UnmigratedBase.metadata.sorted_tables:
        str(CreateTable(tabelle).compile(dialect=dialect))
